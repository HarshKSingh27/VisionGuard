import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.models.model_metadata import ModelMetadata
from app.services.ml_service import MLService

router = APIRouter(prefix="/api/model", tags=["Model"])


def _parse_evaluation_metadata(raw_value: str | None) -> Any:
    """Attempt to decode stored evaluation metadata JSON; fallback to raw string."""
    if not raw_value:
        return None
    try:
        return json.loads(raw_value)
    except (ValueError, TypeError):
        return raw_value


@router.get("/status")
def get_model_status(request: Request) -> dict[str, Any]:
    """Return runtime status and configuration of the active detection model."""
    ml_service: MLService | None = getattr(request.app.state, "ml_service", None)
    if ml_service is not None:
        return ml_service.get_model_info()

    return {
        "is_loaded": False,
        "model_name": "YOLOv8n",
        "model_version": None,
        "weights_file": Path(settings.MODEL_WEIGHTS_PATH).name,
        "class_names": list(MLService.CLASS_NAMES),
        "default_confidence_threshold": settings.MODEL_CONFIDENCE_THRESHOLD,
        "default_iou_threshold": settings.MODEL_IOU_THRESHOLD,
        "load_error": "MLService has not been initialized",
    }


@router.get("/metadata")
def get_model_metadata(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return persisted model metadata records alongside active model status."""
    records = (
        db.query(ModelMetadata)
        .order_by(ModelMetadata.created_at.desc())
        .all()
    )
    ml_service: MLService | None = getattr(request.app.state, "ml_service", None)
    active_model = (
        ml_service.get_model_info()
        if ml_service is not None
        else {
            "is_loaded": False,
            "weights_path": settings.MODEL_WEIGHTS_PATH,
            "class_names": list(MLService.CLASS_NAMES),
        }
    )

    serialized_records = [
        {
            "id": record.id,
            "model_name": record.model_name,
            "model_version": record.model_version,
            "weights_reference": record.weights_reference,
            "dataset_name": record.dataset_name,
            "evaluation_metadata": _parse_evaluation_metadata(
                record.evaluation_metadata
            ),
            "created_at": record.created_at.isoformat()
            if record.created_at
            else None,
        }
        for record in records
    ]

    return {
        "active_model": active_model,
        "models": serialized_records,
    }
