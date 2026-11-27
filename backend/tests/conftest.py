from collections.abc import Generator
import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base, get_db
from app.main import app
from app.models import Detection, Inspection, ModelMetadata, User  # noqa: F401
from app.services.ml_service import MLService

SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create fresh in-memory database tables for each test."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated in-memory test DB."""

    def _override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    if not hasattr(app.state, "ml_service") or app.state.ml_service is None:
        app.state.ml_service = MLService(weights_path="nonexistent_test_weights.pt")

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def test_user_payload() -> dict[str, str]:
    """Default valid registration payload for a test user."""
    return {
        "name": "QA Inspector",
        "email": "inspector@visionguard.ai",
        "password": "StrongPassword123!",
    }


@pytest.fixture()
def auth_token(client: TestClient, test_user_payload: dict[str, str]) -> str:
    """Register a test user and return a valid JWT access token."""
    response = client.post("/api/auth/register", json=test_user_payload)
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@pytest.fixture()
def auth_headers(auth_token: str) -> dict[str, str]:
    """Return Authorization headers for authenticated test requests."""
    return {"Authorization": f"Bearer {auth_token}"}
