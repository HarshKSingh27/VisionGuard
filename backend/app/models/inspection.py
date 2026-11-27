import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database.session import Base


def _utcnow() -> datetime:
    """Return naive UTC timestamp for consistent SQLite and Postgres storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Inspection(Base):
    """Surface defect inspection run associated with an uploaded image."""

    __tablename__ = "inspections"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        index=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_image_path = Column(String(500), nullable=False)
    annotated_image_path = Column(String(500), nullable=True)
    total_defects = Column(Integer, default=0, nullable=False)
    inspection_status = Column(
        String(20), default="pending", nullable=False, index=True
    )
    confidence_threshold = Column(Float, default=0.25, nullable=False)
    model_version = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="inspections")
    detections = relationship(
        "Detection",
        back_populates="inspection",
        cascade="all, delete-orphan",
    )
