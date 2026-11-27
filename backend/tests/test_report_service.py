from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from pypdf import PdfReader

from app.services.report_service import generate_pdf_report


def _make_inspection(
    tmp_path: Path,
    detections_spec: list[tuple[str, float, float, float, float, float]],
    image_size: tuple[int, int] = (640, 640),
) -> SimpleNamespace:
    img_path = tmp_path / "sample_annotated.jpg"
    Image.new("RGB", image_size, color=(120, 130, 140)).save(img_path, format="JPEG")

    detections = [
        SimpleNamespace(
            class_name=cls_name,
            confidence=conf,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
        )
        for cls_name, conf, x1, y1, x2, y2 in detections_spec
    ]

    return SimpleNamespace(
        id="test-report-id-001",
        inspection_status="defective" if detections else "clean",
        total_defects=len(detections),
        confidence_threshold=0.25,
        model_version="yolov8-neu-det-v1",
        created_at=datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc),
        original_image_path=str(tmp_path / "inclusion_41.jpg"),
        annotated_image_path=str(img_path),
        detections=detections,
    )


def test_pdf_report_zero_detections_single_page(tmp_path: Path) -> None:
    inspection = _make_inspection(tmp_path, [])
    pdf_buf = generate_pdf_report(inspection)
    reader = PdfReader(BytesIO(pdf_buf.getvalue()))

    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    assert "No surface defects exceeded" in text
    assert "CLEAN" in text


def test_pdf_report_one_detection_single_page(tmp_path: Path) -> None:
    inspection = _make_inspection(
        tmp_path,
        [("crazing", 0.6602, 59.39, 115.2, 185.43, 192.45)],
    )
    pdf_buf = generate_pdf_report(inspection)
    reader = PdfReader(BytesIO(pdf_buf.getvalue()))

    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    assert "crazing" in text
    assert "66.0%" in text


def test_pdf_report_five_detections_stays_on_single_page(tmp_path: Path) -> None:
    five_dets = [
        ("inclusion", 0.720, 20.0, 30.0, 150.0, 110.0),
        ("inclusion", 0.565, 40.0, 25.0, 160.0, 100.0),
        ("inclusion", 0.549, 10.0, 50.0, 140.0, 130.0),
        ("inclusion", 0.541, 30.0, 40.0, 170.0, 120.0),
        ("inclusion", 0.445, 50.0, 20.0, 180.0, 95.0),
    ]
    inspection = _make_inspection(tmp_path, five_dets, image_size=(640, 640))
    pdf_buf = generate_pdf_report(inspection)
    reader = PdfReader(BytesIO(pdf_buf.getvalue()))

    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    for pct in ("72.0%", "56.5%", "54.9%", "54.1%", "44.5%"):
        assert pct in text
    assert "Disclaimer:" in text


def test_pdf_report_many_detections_repeats_header_across_pages(tmp_path: Path) -> None:
    many_dets = [
        ("inclusion", max(0.25, 0.95 - i * 0.015), 10.0 + i, 20.0, 80.0 + i, 90.0)
        for i in range(35)
    ]
    inspection = _make_inspection(tmp_path, many_dets)
    pdf_buf = generate_pdf_report(inspection)
    reader = PdfReader(BytesIO(pdf_buf.getvalue()))

    assert len(reader.pages) >= 2
    page1_text = reader.pages[0].extract_text()
    page2_text = reader.pages[1].extract_text()
    assert "Defect Class" in page1_text
    assert "Defect Class" in page2_text
    assert "Bounding Box" in page2_text
