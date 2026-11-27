from io import BytesIO
import os
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from app.core.exceptions import ModelNotLoadedError
from app.main import app
from app.services.ml_service import MLService

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BEST_WEIGHTS = PROJECT_ROOT / "ml" / "runs" / "best.pt"
SAMPLE_CRAZING = PROJECT_ROOT / "datasets" / "crazing_135.jpg"


@pytest.fixture(scope="module")
def loaded_ml_service(tmp_path_factory: pytest.TempPathFactory) -> MLService:
    """Load the actual trained YOLOv8 model once for ML integration tests."""
    if not BEST_WEIGHTS.is_file():
        pytest.skip(f"Trained weights not found at {BEST_WEIGHTS}")
    os.environ.setdefault("YOLO_CONFIG_DIR", str(tmp_path_factory.mktemp("yolo_cfg")))
    ann_dir = tmp_path_factory.mktemp("annotated")
    return MLService(weights_path=str(BEST_WEIGHTS), annotated_dir=str(ann_dir))


def test_model_loading_and_metadata(
    client: TestClient, loaded_ml_service: MLService
) -> None:
    assert loaded_ml_service.is_loaded is True
    info = loaded_ml_service.get_model_info()
    assert info["class_names"] == [
        "crazing",
        "inclusion",
        "patches",
        "pitted_surface",
        "rolled-in_scale",
        "scratches",
    ]

    orig_service = getattr(app.state, "ml_service", None)
    app.state.ml_service = loaded_ml_service
    try:
        status_resp = client.get("/api/model/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["is_loaded"] is True

        meta_resp = client.get("/api/model/metadata")
        assert meta_resp.status_code == 200
        assert meta_resp.json()["active_model"]["is_loaded"] is True
    finally:
        app.state.ml_service = orig_service


def test_real_defect_detection_bbox_bounds_and_timing(
    loaded_ml_service: MLService,
) -> None:
    if not SAMPLE_CRAZING.is_file():
        pytest.skip(f"Sample image not found at {SAMPLE_CRAZING}")

    result = loaded_ml_service.predict(
        str(SAMPLE_CRAZING),
        confidence_threshold=0.25,
        iou_threshold=0.45,
    )
    assert len(result["detections"]) >= 1
    assert Path(result["annotated_image_path"]).is_file()

    w, h = result["image_width"], result["image_height"]
    for det in result["detections"]:
        assert det["class_name"] in MLService.CLASS_NAMES
        assert 0.25 <= det["confidence"] <= 1.0
        assert 0.0 <= det["x1"] < det["x2"] <= float(w)
        assert 0.0 <= det["y1"] < det["y2"] <= float(h)

    timing = result["timing"]
    for key in ("preprocess_ms", "inference_ms", "postprocess_ms", "total_ms"):
        assert timing[key] >= 0.0


def test_confidence_threshold_behavior(loaded_ml_service: MLService) -> None:
    if not SAMPLE_CRAZING.is_file():
        pytest.skip(f"Sample image not found at {SAMPLE_CRAZING}")

    low_conf = loaded_ml_service.predict(str(SAMPLE_CRAZING), confidence_threshold=0.10)
    high_conf = loaded_ml_service.predict(str(SAMPLE_CRAZING), confidence_threshold=0.95)
    assert len(low_conf["detections"]) >= len(high_conf["detections"])


def test_clean_image_and_db_persistence(
    client: TestClient,
    auth_headers: dict[str, str],
    loaded_ml_service: MLService,
    tmp_path: Path,
) -> None:
    clean_buf = BytesIO()
    Image.new("RGB", (200, 200), color=(128, 128, 128)).save(clean_buf, format="JPEG")
    clean_buf.seek(0)

    orig_service = getattr(app.state, "ml_service", None)
    app.state.ml_service = loaded_ml_service
    try:
        resp = client.post(
            "/api/inspections",
            headers=auth_headers,
            data={"confidence_threshold": "0.50"},
            files={"file": ("clean_steel.jpg", clean_buf, "image/jpeg")},
        )
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["total_defects"] == 0
        assert body["status"] == "clean"
        assert body["annotated_image_url"]

        fetched = client.get(f"/api/inspections/{body['inspection_id']}", headers=auth_headers)
        assert fetched.status_code == 200
        assert fetched.json()["inspection_id"] == body["inspection_id"]

        # Clean up created inspection
        del_resp = client.delete(f"/api/inspections/{body['inspection_id']}", headers=auth_headers)
        assert del_resp.status_code == 200
    finally:
        app.state.ml_service = orig_service


def test_corrupted_image_rejected(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    resp = client.post(
        "/api/inspections",
        headers=auth_headers,
        files={"file": ("corrupt.jpg", BytesIO(b"not-valid-jpeg-bytes"), "image/jpeg")},
    )
    assert resp.status_code in (400, 422)


def test_model_unavailable_raises_error() -> None:
    unloaded = MLService(weights_path="does_not_exist_12345.pt")
    assert unloaded.is_loaded is False
    with pytest.raises(ModelNotLoadedError):
        unloaded.predict("any.jpg")


def test_nms_suppresses_high_iou_duplicates(loaded_ml_service: MLService) -> None:
    if not SAMPLE_CRAZING.is_file():
        pytest.skip(f"Sample image not found at {SAMPLE_CRAZING}")

    result = loaded_ml_service.predict(
        str(SAMPLE_CRAZING),
        confidence_threshold=0.25,
        iou_threshold=0.45,
    )
    dets = result["detections"]
    for i in range(len(dets)):
        for j in range(i + 1, len(dets)):
            a, b = dets[i], dets[j]
            inter_x = max(0.0, min(a["x2"], b["x2"]) - max(a["x1"], b["x1"]))
            inter_y = max(0.0, min(a["y2"], b["y2"]) - max(a["y1"], b["y1"]))
            inter = inter_x * inter_y
            area_a = (a["x2"] - a["x1"]) * (a["y2"] - a["y1"])
            area_b = (b["x2"] - b["x1"]) * (b["y2"] - b["y1"])
            union = area_a + area_b - inter
            iou = inter / union if union > 0 else 0.0
            assert iou <= 0.45 + 1e-4


def test_annotation_labels_avoid_overlap_and_clipping(
    loaded_ml_service: MLService,
) -> None:
    import numpy as np

    canvas = np.full((200, 200, 3), 180, dtype=np.uint8)
    simulated_dets = [
        {"class_name": "inclusion", "confidence": 0.7200, "x1": 20.0, "y1": 30.0, "x2": 150.0, "y2": 110.0},
        {"class_name": "inclusion", "confidence": 0.5650, "x1": 40.0, "y1": 25.0, "x2": 160.0, "y2": 100.0},
        {"class_name": "inclusion", "confidence": 0.5490, "x1": 10.0, "y1": 50.0, "x2": 140.0, "y2": 130.0},
        {"class_name": "inclusion", "confidence": 0.5410, "x1": 30.0, "y1": 40.0, "x2": 170.0, "y2": 120.0},
        {"class_name": "inclusion", "confidence": 0.4450, "x1": 150.0, "y1": 20.0, "x2": 198.0, "y2": 95.0},
    ]
    for det in simulated_dets:
        loaded_ml_service._draw_detection(
            canvas, det["class_name"], det["confidence"], det["x1"], det["y1"], det["x2"], det["y2"]
        )
    placed = loaded_ml_service._draw_labels(canvas, simulated_dets)
    assert len(placed) == len(simulated_dets)

    for lx1, lt, lr, lb in placed:
        assert 0 <= lx1 < lr <= 199
        assert 0 <= lt < lb <= 199

    for i in range(len(placed)):
        for j in range(i + 1, len(placed)):
            r1, r2 = placed[i], placed[j]
            ox = max(0, min(r1[2], r2[2]) - max(r1[0], r2[0]))
            oy = max(0, min(r1[3], r2[3]) - max(r1[1], r2[1]))
            assert ox == 0 or oy == 0, f"Labels {i} and {j} overlap: {r1} vs {r2}"
