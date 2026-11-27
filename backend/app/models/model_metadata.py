from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from app.database.session import Base


def _utcnow() -> datetime:
    """Return naive UTC timestamp for consistent SQLite and Postgres storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ModelMetadata(Base):
    """Persisted metadata and evaluation metrics for trained YOLO defect models."""

    __tablename__ = "model_metadata"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    model_name = Column(String(100), nullable=False)
    model_version = Column(String(50), nullable=False, index=True)
    weights_reference = Column(String(500), nullable=False)
    dataset_name = Column(String(100), nullable=False)
    evaluation_metadata = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
