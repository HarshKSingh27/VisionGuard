import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import aiofiles
from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import (
    AuthorizationError,
    FileProcessingError,
    ModelNotLoadedError,
    NotFoundError,
    ValidationError,
)
from app.models.detection import Detection
from app.models.inspection import Inspection
from app.schemas.dashboard import (
    ConfidenceSummary,
    DashboardSummary,
    DefectDistribution,
    InspectionTrend,
)
from app.services.ml_service import MLService

logger = logging.getLogger(__name__)


def _parse_iso_datetime(value: str, end_of_day: bool = False) -> datetime:
    """Parse an ISO-8601 date or datetime string into naive UTC datetime."""
    cleaned = value.strip()
    is_date_only = len(cleaned) == 10 and "T" not in cleaned and " " not in cleaned
    try:
        parsed = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(
            f"Invalid date format '{value}'. Expected ISO format YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS"
        ) from exc

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)

    if is_date_only and end_of_day:
        parsed = parsed.replace(hour=23, minute=59, second=59, microsecond=999999)
    return parsed


def _remove_file_if_exists(file_path: str | None) -> None:
    """Safely remove a file on disk if it exists."""
    if not file_path:
        return
    try:
        path = Path(file_path)
        if path.is_file():
            path.unlink()
    except OSError:
        logger.warning("Failed to delete inspection file at %s", file_path)


async def create_inspection(
    db: Session,
    user_id: int,
    file: UploadFile,
    confidence_threshold: float,
    ml_service: MLService | None,
) -> Inspection:
    """Validate uploaded image, run defect detection, and persist inspection results."""
    if not (0.0 < confidence_threshold <= 1.0):
        raise ValidationError(
            "confidence_threshold must be greater than 0.0 and at most 1.0"
        )

    filename = file.filename or ""
    ext = Path(filename).suffix.lstrip(".").lower()
    allowed = {item.lower() for item in settings.ALLOWED_EXTENSIONS}
    if not ext or ext not in allowed:
        raise ValidationError(
            f"Unsupported file type '.{ext or 'unknown'}'. Allowed extensions: {', '.join(sorted(allowed))}"
        )

    content = await file.read()
    if not content:
        raise ValidationError("Uploaded file is empty")
    if len(content) > settings.MAX_FILE_SIZE:
        max_mb = settings.MAX_FILE_SIZE / (1024 * 1024)
        raise ValidationError(
            f"File exceeds maximum allowed size of {max_mb:.1f} MB"
        )

    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, ValueError, ImportError) as exc:
        raise FileProcessingError(
            "Uploaded file is corrupted or not a valid image"
        ) from exc

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.ANNOTATED_DIR, exist_ok=True)

    inspection_id = str(uuid.uuid4())
    upload_path = Path(settings.UPLOAD_DIR) / f"{inspection_id}.{ext}"

    async with aiofiles.open(upload_path, "wb") as out_file:
        await out_file.write(content)

    annotated_path: str | None = None
    try:
        if ml_service is None or not ml_service.is_loaded:
            raise ModelNotLoadedError(
                "Detection model is not loaded and cannot run inference"
            )

        prediction = ml_service.predict(
            image_path=str(upload_path),
            confidence_threshold=confidence_threshold,
            iou_threshold=settings.MODEL_IOU_THRESHOLD,
        )
        annotated_path = prediction.get("annotated_image_path")
        raw_detections = prediction.get("detections", [])

        inspection = Inspection(
            id=inspection_id,
            user_id=user_id,
            original_image_path=upload_path.as_posix(),
            annotated_image_path=annotated_path,
            total_defects=len(raw_detections),
            inspection_status="defective" if raw_detections else "clean",
            confidence_threshold=confidence_threshold,
            model_version=prediction.get("model_version") or ml_service.model_version,
        )
        for det in raw_detections:
            inspection.detections.append(
                Detection(
                    class_name=det["class_name"],
                    confidence=det["confidence"],
                    x1=det["x1"],
                    y1=det["y1"],
                    x2=det["x2"],
                    y2=det["y2"],
                )
            )

        db.add(inspection)
        db.commit()
        db.refresh(inspection)
        return inspection
    except Exception:
        db.rollback()
        _remove_file_if_exists(str(upload_path))
        _remove_file_if_exists(annotated_path)
        raise


def get_inspection(
    db: Session, inspection_id: str, user_id: int
) -> Inspection:
    """Fetch a single user-owned inspection with its detections."""
    inspection = (
        db.query(Inspection)
        .options(joinedload(Inspection.detections))
        .filter(Inspection.id == inspection_id)
        .first()
    )
    if inspection is None:
        raise NotFoundError(f"Inspection '{inspection_id}' was not found")
    if inspection.user_id != user_id:
        raise AuthorizationError(
            "You do not have permission to access this inspection"
        )
    return inspection


def list_inspections(
    db: Session,
    user_id: int,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
    defect_class: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
) -> tuple[list[Inspection], int]:
    """List paginated user-scoped inspections with optional filtering."""
    query = db.query(Inspection).filter(Inspection.user_id == user_id)

    if status:
        query = query.filter(Inspection.inspection_status == status.strip().lower())

    if defect_class:
        query = query.filter(
            Inspection.detections.any(
                Detection.class_name == defect_class.strip().lower()
            )
        )

    if date_from:
        parsed_from = _parse_iso_datetime(date_from, end_of_day=False)
        query = query.filter(Inspection.created_at >= parsed_from)

    if date_to:
        parsed_to = _parse_iso_datetime(date_to, end_of_day=True)
        query = query.filter(Inspection.created_at <= parsed_to)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Inspection.id.ilike(term),
                Inspection.inspection_status.ilike(term),
                Inspection.original_image_path.ilike(term),
                Inspection.model_version.ilike(term),
                Inspection.detections.any(Detection.class_name.ilike(term)),
            )
        )

    total = query.count()
    items = (
        query.options(joinedload(Inspection.detections))
        .order_by(Inspection.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return items, total


def delete_inspection(
    db: Session, inspection_id: str, user_id: int
) -> None:
    """Delete a user-owned inspection record and remove stored image files."""
    inspection = get_inspection(db, inspection_id, user_id)
    original_path = inspection.original_image_path
    annotated_path = inspection.annotated_image_path

    db.delete(inspection)
    db.commit()

    _remove_file_if_exists(original_path)
    _remove_file_if_exists(annotated_path)


def get_dashboard_summary(db: Session, user_id: int) -> DashboardSummary:
    """Compute aggregate KPI metrics for the user's inspections."""
    total_inspections = (
        db.query(func.count(Inspection.id))
        .filter(Inspection.user_id == user_id)
        .scalar()
        or 0
    )
    defective_count = (
        db.query(func.count(Inspection.id))
        .filter(
            Inspection.user_id == user_id,
            Inspection.inspection_status == "defective",
        )
        .scalar()
        or 0
    )
    clean_count = (
        db.query(func.count(Inspection.id))
        .filter(
            Inspection.user_id == user_id,
            Inspection.inspection_status == "clean",
        )
        .scalar()
        or 0
    )
    total_defects = (
        db.query(func.coalesce(func.sum(Inspection.total_defects), 0))
        .filter(Inspection.user_id == user_id)
        .scalar()
        or 0
    )

    return DashboardSummary(
        total_inspections=int(total_inspections),
        defective_count=int(defective_count),
        clean_count=int(clean_count),
        total_defects=int(total_defects),
    )


def get_defect_distribution(
    db: Session, user_id: int
) -> list[DefectDistribution]:
    """Return detection counts grouped by defect class for the user."""
    rows = (
        db.query(Detection.class_name, func.count(Detection.id).label("count"))
        .join(Inspection, Detection.inspection_id == Inspection.id)
        .filter(Inspection.user_id == user_id)
        .group_by(Detection.class_name)
        .order_by(func.count(Detection.id).desc())
        .all()
    )
    return [
        DefectDistribution(class_name=row.class_name, count=int(row.count))
        for row in rows
    ]


def get_inspection_trends(
    db: Session, user_id: int, days: int = 30
) -> list[InspectionTrend]:
    """Return daily inspection counts (total, defective, clean) over the lookback window."""
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    date_col = func.date(Inspection.created_at)
    defective_expr = func.coalesce(
        func.sum(case((Inspection.inspection_status == "defective", 1), else_=0)),
        0,
    )
    clean_expr = func.coalesce(
        func.sum(case((Inspection.inspection_status == "clean", 1), else_=0)),
        0,
    )
    rows = (
        db.query(
            date_col.label("day"),
            func.count(Inspection.id).label("total"),
            defective_expr.label("defective"),
            clean_expr.label("clean"),
        )
        .filter(
            Inspection.user_id == user_id,
            Inspection.created_at >= cutoff,
        )
        .group_by(date_col)
        .order_by(date_col.asc())
        .all()
    )
    return [
        InspectionTrend(
            date=str(row.day),
            count=int(row.total),
            total=int(row.total),
            defective=int(row.defective or 0),
            clean=int(row.clean or 0),
        )
        for row in rows
    ]


def get_recent_inspections(
    db: Session, user_id: int, limit: int = 10
) -> list[Inspection]:
    """Return the most recent inspections for the authenticated user."""
    return (
        db.query(Inspection)
        .options(joinedload(Inspection.detections))
        .filter(Inspection.user_id == user_id)
        .order_by(Inspection.created_at.desc())
        .limit(limit)
        .all()
    )


def get_confidence_summary(db: Session, user_id: int) -> ConfidenceSummary:
    """Compute average, minimum, and maximum confidence across user detections."""
    row = (
        db.query(
            func.avg(Detection.confidence),
            func.min(Detection.confidence),
            func.max(Detection.confidence),
        )
        .join(Inspection, Detection.inspection_id == Inspection.id)
        .filter(Inspection.user_id == user_id)
        .first()
    )
    if row is None or row[0] is None:
        return ConfidenceSummary(
            average_confidence=0.0,
            min_confidence=0.0,
            max_confidence=0.0,
        )
    return ConfidenceSummary(
        average_confidence=round(float(row[0]), 4),
        min_confidence=round(float(row[1]), 4),
        max_confidence=round(float(row[2]), 4),
    )
