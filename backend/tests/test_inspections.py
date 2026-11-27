from io import BytesIO

from fastapi.testclient import TestClient


def test_create_inspection_unauthenticated(client: TestClient) -> None:
    response = client.post(
        "/api/inspections/",
        files={"file": ("sample.jpg", BytesIO(b"fake-image-bytes"), "image/jpeg")},
    )
    assert response.status_code == 401
    assert response.json()["error_code"] == "AUTHENTICATION_ERROR"


def test_list_inspections_empty(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.get("/api/inspections/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data == {
        "inspections": [],
        "total": 0,
        "page": 1,
        "per_page": 20,
    }


def test_upload_invalid_file_type(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/inspections/",
        headers=auth_headers,
        files={"file": ("notes.txt", BytesIO(b"plain text content"), "text/plain")},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


def test_list_inspections_no_trailing_slash_no_307_redirect(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.get(
        "/api/inspections?page=1&limit=10",
        headers=auth_headers,
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert response.json()["inspections"] == []


def test_create_inspection_no_trailing_slash_no_307_redirect(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    unauth_resp = client.post(
        "/api/inspections",
        files={"file": ("sample.jpg", BytesIO(b"fake-image-bytes"), "image/jpeg")},
        follow_redirects=False,
    )
    assert unauth_resp.status_code == 401

    invalid_resp = client.post(
        "/api/inspections",
        headers=auth_headers,
        files={"file": ("notes.txt", BytesIO(b"plain text content"), "text/plain")},
        follow_redirects=False,
    )
    assert invalid_resp.status_code == 400


def test_protected_dashboard_and_invalid_token(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    for path in (
        "/api/dashboard/summary",
        "/api/dashboard/defect-distribution",
        "/api/dashboard/inspection-trends",
        "/api/model/status",
    ):
        ok_resp = client.get(path, headers=auth_headers)
        assert ok_resp.status_code == 200

    bad_resp = client.get(
        "/api/inspections?page=1&limit=10",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        follow_redirects=False,
    )
    assert bad_resp.status_code == 401
