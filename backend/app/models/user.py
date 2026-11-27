from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import relationship

from app.database.session import Base


def _utcnow() -> datetime:
    """Return naive UTC timestamp for consistent SQLite and Postgres storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    """Registered system user who owns inspection records."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    inspections = relationship(
        "Inspection",
        back_populates="user",
        cascade="all, delete-orphan",
    )
