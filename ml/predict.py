"""Inference and visualization script for VisionGuard steel surface defect detection."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

try:
    from ml.utils import (
        CLASS_COLORS_BGR,
        ML_DIR,
        format_metrics_table,
        get_device,
        get_logger,
        load_config,
        resolve_path,
    )
except ImportError:
    from utils import (
        CLASS_COLORS_BGR,
        ML_DIR,
        format_metrics_table,
        get_device,
        get_logger,
        load_config,
        resolve_path,
    )

logger = get_logger("visionguard.predict")

SUPPORTED_IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
    ".webp",
)

FALLBACK_PALETTE_BGR: tuple[tuple[int, int, int], ...] = (
    (56, 56, 255),
    (255, 144, 30),
    (0, 200, 83),
    (0, 215, 255),
    (220, 80, 200),
    (255, 200, 0),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for inference."""
    parser = argparse.ArgumentParser(
        description="Run YOLOv8 defect detection on a single image or directory of images."
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Path to input image file or directory of images.",
    )
    parser.add_argument(
        "--weights",
        type=Path,
        required=True,
        help="Path to trained YOLOv8 weights (.pt).",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=None,
        help="Confidence threshold (default: from training_config.yaml or 0.25).",
    )
    parser.add_argument(
        "--iou",
        type=float,
        default=None,
        help="NMS IoU threshold (default: from training_config.yaml or 0.45).",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=None,
        help="Inference image size in pixels (default: from training_config.yaml or 640).",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Compute device e.g. 'cuda' or 'cpu' (default: auto).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ML_DIR / "runs" / "predict",
        help="Output directory for annotated images (default: ml/runs/predict).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=ML_DIR / "configs" / "training_config.yaml",
        help="Optional configuration YAML for default thresholds.",
    )
    return parser.parse_args(argv)


def collect_source_images(source_path: Path) -> list[Path]:
    """Gather image files from a single image path or a directory."""
    if not source_path.exists():
        raise FileNotFoundError(f"Inference source path does not exist: {source_path}")

    if source_path.is_file():
        if source_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
            raise ValueError(f"Unsupported image extension: {source_path.suffix}")
        return [source_path]

    if source_path.is_dir():
        images = sorted(
            p
            for p in source_path.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
        )
        if not images:
            raise FileNotFoundError(f"No supported images found in directory: {source_path}")
        return images

    raise ValueError(f"Invalid source path: {source_path}")


def get_class_color(class_id: int, class_name: str) -> tuple[int, int, int]:
    """Return a consistent BGR color for a defect class."""
    if class_name in CLASS_COLORS_BGR:
        return CLASS_COLORS_BGR[class_name]
    return FALLBACK_PALETTE_BGR[class_id % len(FALLBACK_PALETTE_BGR)]


def draw_detections(
    cv2_mod: Any,
    image: Any,
    detections: list[dict[str, Any]],
) -> Any:
    """Draw colored bounding boxes and labels onto an OpenCV BGR image."""
    annotated = image.copy()
    height, width = annotated.shape[:2]
    max_dim = max(height, width)
    thickness = max(1, round(max_dim / 250))
    font_scale = max(0.35, min(0.85, max_dim / 500.0))
    font = cv2_mod.FONT_HERSHEY_SIMPLEX

    for det in detections:
        x1, y1, x2, y2 = (
            int(round(det["x1"])),
            int(round(det["y1"])),
            int(round(det["x2"])),
            int(round(det["y2"])),
        )
        color = get_class_color(int(det["class_id"]), str(det["class_name"]))
        label = f"{det['class_name']} {det['confidence']:.2f}"

        cv2_mod.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

        (text_w, text_h), baseline = cv2_mod.getTextSize(label, font, font_scale, max(1, thickness - 1))
        pad = 3
        label_y1 = max(0, y1 - text_h - 2 * pad)
        label_y2 = max(text_h + 2 * pad, y1)
        label_x2 = min(width, x1 + text_w + 2 * pad)

        cv2_mod.rectangle(
            annotated,
            (x1, label_y1),
            (label_x2, label_y2),
            color,
            cv2_mod.FILLED,
        )
        text_y = max(text_h + pad, label_y2 - baseline - pad // 2)
        cv2_mod.putText(
            annotated,
            label,
            (x1 + pad, text_y),
            font,
            font_scale,
            (255, 255, 255),
            max(1, thickness - 1),
            cv2_mod.LINE_AA,
        )

    return annotated


def main(argv: list[str] | None = None) -> int:
    """Execute YOLOv8 defect detection and save annotated images."""
    args = parse_args(argv)

    inf_cfg: dict[str, Any] = {}
    train_cfg: dict[str, Any] = {}
    if args.config is not None:
        try:
            cfg = load_config(args.config)
            inf_cfg = cfg.get("inference", {})
            train_cfg = cfg.get("training", {})
        except FileNotFoundError:
            logger.debug("Optional config not found at %s; using CLI defaults.", args.config)
        except ValueError as exc:
            logger.warning("Invalid config %s (%s); using CLI defaults.", args.config, exc)

    weights_path = resolve_path(args.weights)
    if not weights_path.exists():
        logger.error("Model weights not found: %s", weights_path)
        return 1

    source_path = resolve_path(args.source)
    try:
        image_paths = collect_source_images(source_path)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("%s", exc)
        return 1

    conf = args.conf if args.conf is not None else float(inf_cfg.get("conf", 0.25))
    iou = args.iou if args.iou is not None else float(inf_cfg.get("iou", 0.45))
    imgsz = args.imgsz if args.imgsz is not None else int(train_cfg.get("imgsz", 640))
    device = get_device(args.device if args.device is not None else train_cfg.get("device"))

    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = (Path.cwd() / output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        import cv2
    except ImportError:
        logger.error(
            "OpenCV ('opencv-python') is required for predict.py. Install with: pip install opencv-python"
        )
        return 1

    try:
        from ultralytics import YOLO
    except ImportError:
        logger.error(
            "The 'ultralytics' package is required for inference. Install with: pip install ultralytics"
        )
        return 1

    try:
        logger.info(
            "Loading model %s | images=%d | conf=%.2f | iou=%.2f | device=%s",
            weights_path,
            len(image_paths),
            conf,
            iou,
            device,
        )
        model = YOLO(str(weights_path))
        detection_rows: list[dict[str, Any]] = []

        for img_path in image_paths:
            image = cv2.imread(str(img_path))
            if image is None:
                logger.warning("Failed to read image with OpenCV; skipping: %s", img_path)
                continue

            results = model.predict(
                source=image,
                conf=conf,
                iou=iou,
                imgsz=imgsz,
                device=device,
                verbose=False,
            )

            result = results[0]
            names_map = getattr(result, "names", None) or getattr(model, "names", {})
            boxes = getattr(result, "boxes", None)

            image_detections: list[dict[str, Any]] = []
            if boxes is not None and len(boxes) > 0:
                xyxy_list = boxes.xyxy.cpu().tolist()
                conf_list = boxes.conf.cpu().tolist()
                cls_list = boxes.cls.cpu().tolist()

                for xyxy, score, cls_raw in zip(xyxy_list, conf_list, cls_list):
                    cls_id = int(cls_raw)
                    cls_name = str(names_map.get(cls_id, f"class_{cls_id}"))
                    x1, y1, x2, y2 = xyxy
                    det = {
                        "class_id": cls_id,
                        "class_name": cls_name,
                        "confidence": float(score),
                        "x1": float(x1),
                        "y1": float(y1),
                        "x2": float(x2),
                        "y2": float(y2),
                    }
                    image_detections.append(det)
                    detection_rows.append(
                        {
                            "Image": img_path.name,
                            "Class": cls_name,
                            "Confidence": float(score),
                            "BBox (x1, y1, x2, y2)": f"({x1:.1f}, {y1:.1f}, {x2:.1f}, {y2:.1f})",
                        }
                    )
            else:
                detection_rows.append(
                    {
                        "Image": img_path.name,
                        "Class": "none",
                        "Confidence": 0.0,
                        "BBox (x1, y1, x2, y2)": "-",
                    }
                )

            annotated = draw_detections(cv2, image, image_detections)
            out_img_path = output_dir / img_path.name
            cv2.imwrite(str(out_img_path), annotated)

        print("\n" + format_metrics_table(detection_rows, title="Detection Results"))
        total_defects = sum(1 for row in detection_rows if row["Class"] != "none")
        logger.info(
            "Inference complete: %d defect(s) detected across %d image(s). Saved outputs to %s",
            total_defects,
            len(image_paths),
            output_dir,
        )
        return 0

    except Exception as exc:
        logger.exception("Prediction failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
