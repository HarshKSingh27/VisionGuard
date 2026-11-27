from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env file."""

    APP_NAME: str = "VisionGuard"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Set SECRET_KEY via environment/.env in production; fallback is strictly for local dev
    SECRET_KEY: str = "dev-secret-key-change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./visionguard.db"
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    UPLOAD_DIR: str = "storage/uploads"
    ANNOTATED_DIR: str = "storage/annotated"
    MODEL_WEIGHTS_PATH: str = str((PROJECT_ROOT / "ml" / "runs" / "best.pt").resolve())
    MODEL_CONFIDENCE_THRESHOLD: float = 0.25
    MODEL_IOU_THRESHOLD: float = 0.45
    MAX_FILE_SIZE: int = 10485760
    ALLOWED_EXTENSIONS: set[str] = {"jpg", "jpeg", "png", "webp"}

    @field_validator("MODEL_WEIGHTS_PATH")
    @classmethod
    def resolve_model_weights_path(cls, value: str) -> str:
        """Resolve relative model weights paths against PROJECT_ROOT (or BACKEND_DIR in containers)."""
        candidate = Path(value)
        if candidate.is_absolute():
            return str(candidate.resolve())

        project_candidate = (PROJECT_ROOT / candidate).resolve()
        if project_candidate.is_file():
            return str(project_candidate)

        backend_candidate = (BACKEND_DIR / candidate).resolve()
        if backend_candidate.is_file():
            return str(backend_candidate)

        return str(project_candidate)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
