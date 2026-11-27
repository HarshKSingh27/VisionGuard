from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401 - ensures all ORM models register with Base
from app.api import auth, dashboard, inspections, model_routes, reports
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.services.ml_service import MLService

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _ensure_storage_directories() -> Path:
    """Create storage directories if missing and return the shared storage root."""
    upload_path = Path(settings.UPLOAD_DIR)
    annotated_path = Path(settings.ANNOTATED_DIR)
    os.makedirs(upload_path, exist_ok=True)
    os.makedirs(annotated_path, exist_ok=True)
    storage_root = Path("storage")
    os.makedirs(storage_root, exist_ok=True)
    return storage_root


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize storage directories and ML inference service (schema managed by Alembic)."""
    _ensure_storage_directories()
    app.state.ml_service = MLService(
        weights_path=settings.MODEL_WEIGHTS_PATH,
        annotated_dir=settings.ANNOTATED_DIR,
    )
    logger.info(
        "%s v%s started (model_loaded=%s, model_path=%s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        app.state.ml_service.is_loaded,
        app.state.ml_service.weights_path,
    )
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(inspections.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(model_routes.router)

storage_dir = _ensure_storage_directories()
app.mount(
    "/storage",
    StaticFiles(directory=str(storage_dir), check_dir=False),
    name="storage",
)


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, Any]:
    """Return service health status and model readiness."""
    ml_service: MLService | None = getattr(app.state, "ml_service", None)
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "model_loaded": bool(ml_service and ml_service.is_loaded),
    }
