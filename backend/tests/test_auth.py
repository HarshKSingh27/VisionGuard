from fastapi.testclient import TestClient


def test_register_success(
    client: TestClient, test_user_payload: dict[str, str]
) -> None:
    response = client.post("/api/auth/register", json=test_user_payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0
    assert data["token_type"] == "bearer"


def test_register_duplicate_email(
    client: TestClient, test_user_payload: dict[str, str]
) -> None:
    first = client.post("/api/auth/register", json=test_user_payload)
    assert first.status_code == 201

    duplicate = client.post("/api/auth/register", json=test_user_payload)
    assert duplicate.status_code == 409
    data = duplicate.json()
    assert data["error_code"] == "VALIDATION_ERROR"


def test_login_success(
    client: TestClient, test_user_payload: dict[str, str]
) -> None:
    reg_response = client.post("/api/auth/register", json=test_user_payload)
    assert reg_response.status_code == 201

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": test_user_payload["email"],
            "password": test_user_payload["password"],
        },
    )
    assert login_response.status_code == 200
    data = login_response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(
    client: TestClient, test_user_payload: dict[str, str]
) -> None:
    reg_response = client.post("/api/auth/register", json=test_user_payload)
    assert reg_response.status_code == 201

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": test_user_payload["email"],
            "password": "WrongPassword999!",
        },
    )
    assert login_response.status_code == 401
    assert login_response.json()["error_code"] == "AUTHENTICATION_ERROR"


def test_get_me_authenticated(
    client: TestClient,
    test_user_payload: dict[str, str],
    auth_headers: dict[str, str],
) -> None:
    response = client.get("/api/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == test_user_payload["name"]
    assert data["email"] == test_user_payload["email"].lower()
    assert "id" in data
    assert "created_at" in data
    assert "password_hash" not in data


def test_get_me_unauthenticated(client: TestClient) -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == "AUTHENTICATION_ERROR"
