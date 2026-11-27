from datetime import datetime, timezone
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.services.ml_service import MLService

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BEST_WEIGHTS = PROJECT_ROOT / "ml" / "runs" / "best.pt"
SAMPLE_CRAZING = PROJECT_ROOT / "datasets" / "crazing_135.jpg"


@pytest.fixture(scope="module")
def e2e_ml_service(tmp_path_factory: pytest.TempPathFactory) -> MLService:
    if not BEST_WEIGHTS.is_file():
        pytest.skip(f"Trained weights not found at {BEST_WEIGHTS}")
    os.environ.setdefault("YOLO_CONFIG_DIR", str(tmp_path_factory.mktemp("yolo_cfg")))
    ann_dir = tmp_path_factory.mktemp("annotated")
    return MLService(weights_path=str(BEST_WEIGHTS), annotated_dir=str(ann_dir))


def test_full_e2e_inspection_dashboard_history_report_and_rbac(
    client: TestClient,
    auth_headers: dict[str, str],
    e2e_ml_service: MLService,
) -> None:
    if not SAMPLE_CRAZING.is_file():
        pytest.skip(f"Sample image not found at {SAMPLE_CRAZING}")

    orig_service = getattr(app.state, "ml_service", None)
    app.state.ml_service = e2e_ml_service
    try:
        # 1. Upload real NEU-DET steel surface image
        with SAMPLE_CRAZING.open("rb") as f:
            create_resp = client.post(
                "/api/inspections",
                headers=auth_headers,
                data={"confidence_threshold": "0.25"},
                files={"file": ("crazing_135.jpg", f, "image/jpeg")},
            )
        assert create_resp.status_code == 201, create_resp.text
        created = create_resp.json()
        inspection_id = created["inspection_id"]
        assert created["total_defects"] >= 1
        assert created["status"] == "defective"
        assert any(d["class_name"] == "crazing" for d in created["detections"])

        # 2. History filtering with per_page, defect_class, status, and date range
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        hist_resp = client.get(
            f"/api/inspections?page=1&per_page=10&status=defective&defect_class=crazing&date_from={today}&date_to={today}",
            headers=auth_headers,
        )
        assert hist_resp.status_code == 200
        hist_data = hist_resp.json()
        assert hist_data["total"] >= 1
        assert any(i["inspection_id"] == inspection_id for i in hist_data["inspections"])

        # 3. Dashboard metrics reflect persisted DB records
        summary = client.get("/api/dashboard/summary", headers=auth_headers).json()
        assert summary["total_inspections"] >= 1
        assert summary["defective_count"] >= 1
        assert summary["total_defects"] >= created["total_defects"]

        dist = client.get("/api/dashboard/defect-distribution", headers=auth_headers).json()
        assert any(row["class_name"] == "crazing" and row["count"] >= 1 for row in dist)

        trends = client.get("/api/dashboard/inspection-trends", headers=auth_headers).json()
        assert len(trends) >= 1

        recent = client.get("/api/dashboard/recent?limit=5", headers=auth_headers).json()
        assert any(item["inspection_id"] == inspection_id for item in recent)

        conf = client.get("/api/dashboard/confidence-summary", headers=auth_headers).json()
        assert 0.25 <= conf["average_confidence"] <= 1.0

        # 4. PDF Report generation
        pdf_resp = client.get(f"/api/reports/{inspection_id}/report", headers=auth_headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF-")

        # 5. Cross-user access control (User B cannot access/delete/report User A's inspection)
        user_b_resp = client.post(
            "/api/auth/register",
            json={
                "name": "Other Inspector",
                "email": "other.inspector@visionguard.ai",
                "password": "StrongPassword123!",
            },
        )
        assert user_b_resp.status_code == 201
        user_b_headers = {"Authorization": f"Bearer {user_b_resp.json()['access_token']}"}

        assert client.get(f"/api/inspections/{inspection_id}", headers=user_b_headers).status_code == 403
        assert client.get(f"/api/reports/{inspection_id}/report", headers=user_b_headers).status_code == 403
        assert client.delete(f"/api/inspections/{inspection_id}", headers=user_b_headers).status_code == 403

        # 6. Delete inspection cleanly
        del_resp = client.delete(f"/api/inspections/{inspection_id}", headers=auth_headers)
        assert del_resp.status_code == 200
        assert client.get(f"/api/inspections/{inspection_id}", headers=auth_headers).status_code == 404
    finally:
        app.state.ml_service = orig_service
