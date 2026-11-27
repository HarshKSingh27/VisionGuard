from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator


def _to_storage_url(file_path: str | None) -> str | None:
    """Convert a local filesystem path under storage/ into a public /storage/ URL."""
    if not file_path:
        return None
    normalized = file_path.replace("\\", "/")
    if normalized.startswith(("http://", "https://", "/storage/")):
        return normalized
    marker = "storage/"
    if marker in normalized:
        return "/" + normalized[normalized.index(marker) :]
    return "/" + normalized.lstrip("/")


class BoundingBox(BaseModel):
    """Axis-aligned pixel bounding box coordinates."""

    x1: float
    y1: float
    x2: float
    y2: float

    model_config = ConfigDict(from_attributes=True)


class DetectionResponse(BaseModel):
    """Detected defect item with class label, confidence score, and bounding box."""

    class_name: str
    confidence: float
    bounding_box: BoundingBox

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def _coerce_from_orm(cls, data: Any) -> Any:
        if not isinstance(data, dict) and hasattr(data, "x1"):
            return {
                "class_name": data.class_name,
                "confidence": data.confidence,
                "bounding_box": {
                    "x1": data.x1,
                    "y1": data.y1,
                    "x2": data.x2,
                    "y2": data.y2,
                },
            }
        return data


class InspectionResponse(BaseModel):
    """Detailed inspection result including image URLs and defect detections."""

    inspection_id: str
    status: str
    image_url: str
    annotated_image_url: str | None = None
    total_defects: int
    detections: list[DetectionResponse]
    model_version: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def _coerce_from_orm(cls, data: Any) -> Any:
        if not isinstance(data, dict) and hasattr(data, "id"):
            return {
                "inspection_id": data.id,
                "status": data.inspection_status,
                "image_url": _to_storage_url(data.original_image_path) or "",
                "annotated_image_url": _to_storage_url(data.annotated_image_path),
                "total_defects": data.total_defects,
                "detections": list(data.detections or []),
                "model_version": data.model_version,
                "created_at": data.created_at,
            }
        return data


class InspectionListResponse(BaseModel):
    """Paginated list of user inspections."""

    inspections: list[InspectionResponse]
    total: int
    page: int
    per_page: int
