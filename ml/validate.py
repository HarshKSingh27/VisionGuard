"""Validation script for VisionGuard YOLOv8 steel defect detection models."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from ml.utils import (
        CLASS_NAMES,
        ML_DIR,
        PROJECT_ROOT,
        format_metrics_table,
        get_device,
        get_logger,
        load_config,
        resolve_path,
    )
except ImportError:
    from utils import (
        CLASS_NAMES,
        ML_DIR,
        PROJECT_ROOT,
        format_metrics_table,
        get_device,
        get_logger,
        load_config,
        resolve_path,
    )

logger = get_logger("visionguard.validate")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for model validation."""
    parser = argparse.ArgumentParser(
        description="Validate a trained YOLOv8 model on NEU-DET val or test split."
    )
    parser.add_argument(
        "--weights",
        type=Path,
        required=True,
        help="Path to trained YOLOv8 model weights (.pt).",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=PROJECT_ROOT / "datasets" / "processed" / "dataset.yaml",
        help="Path to dataset.yaml (default: datasets/processed/dataset.yaml).",
    )
    parser.add_argument(
        "--split",
        type=str,
        choices=("val", "test"),
        default="val",
        help="Dataset split to validate on: 'val' or 'test' (default: val).",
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
        help="Evaluation image size (default: from training_config.yaml or 640).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Validation batch size (default: from training_config.yaml or 16).",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Compute device e.g. 'cuda' or 'cpu' (default: auto).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=ML_DIR / "configs" / "training_config.yaml",
        help="Optional config YAML for default thresholds.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ML_DIR / "runs" / "val",
        help="Directory to save validation results (default: ml/runs/val).",
    )
    return parser.parse_args(argv)


def extract_validation_metrics(val_results: Any) -> dict[str, Any]:
    """Extract overall and per-class metrics from Ultralytics ``DetMetrics``."""
    box = getattr(val_results, "box", None)
    names_map = getattr(val_results, "names", None) or {
        idx: name for idx, name in enumerate(CLASS_NAMES)
    }

    overall = {
        "Precision": float(getattr(box, "mp", 0.0) or 0.0),
        "Recall": float(getattr(box, "mr", 0.0) or 0.0),
        "mAP@0.50": float(getattr(box, "map50", 0.0) or 0.0),
        "mAP@0.50:0.95": float(getattr(box, "map", 0.0) or 0.0),
    }

    per_class: dict[str, dict[str, float]] = {}
    p_arr = list(getattr(box, "p", []))
    r_arr = list(getattr(box, "r", []))
    ap50_arr = list(getattr(box, "ap50", []))
    ap_arr = list(getattr(box, "ap", []))
    ap_cls_idx = list(getattr(box, "ap_class_index", []))

    idx_to_pos = {int(cid): pos for pos, cid in enumerate(ap_cls_idx)}
    for class_id, class_name in sorted(names_map.items()):
        pos = idx_to_pos.get(int(class_id))
        if pos is not None and pos < len(ap50_arr):
            precision = float(p_arr[pos]) if pos < len(p_arr) else 0.0
            recall = float(r_arr[pos]) if pos < len(r_arr) else 0.0
            map50 = float(ap50_arr[pos])
            map50_95 = float(ap_arr[pos]) if pos < len(ap_arr) else 0.0
        else:
            precision = 0.0
            recall = 0.0
            map50 = 0.0
            map50_95 = 0.0

        per_class[str(class_name)] = {
            "Precision": precision,
            "Recall": recall,
            "mAP@0.50": map50,
            "mAP@0.50:0.95": map50_95,
        }

    return {"overall": overall, "per_class": per_class}


def main(argv: list[str] | None = None) -> int:
    """Run YOLOv8 validation and save metrics summary."""
    args = parse_args(argv)

    eval_cfg: dict[str, Any] = {}
    train_cfg: dict[str, Any] = {}
    if args.config is not None:
        try:
            cfg = load_config(args.config)
            eval_cfg = cfg.get("evaluation", {})
            train_cfg = cfg.get("training", {})
        except FileNotFoundError:
            logger.debug("Optional config not found at %s; using CLI/default values.", args.config)
        except ValueError as exc:
            logger.warning("Invalid config %s (%s); using CLI/default values.", args.config, exc)

    weights_path = resolve_path(args.weights)
    if not weights_path.exists():
        logger.error("Model weights not found: %s", weights_path)
        return 1

    data_yaml = resolve_path(args.data)
    if not data_yaml.exists():
        logger.error("Dataset YAML not found: %s", data_yaml)
        return 1

    conf = args.conf if args.conf is not None else float(eval_cfg.get("conf", 0.25))
    iou = args.iou if args.iou is not None else float(eval_cfg.get("iou", 0.45))
    imgsz = args.imgsz if args.imgsz is not None else int(train_cfg.get("imgsz", 640))
    batch = args.batch_size if args.batch_size is not None else int(train_cfg.get("batch", 16))
    device = get_device(args.device if args.device is not None else train_cfg.get("device"))

    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = (Path.cwd() / output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        from ultralytics import YOLO
    except ImportError:
        logger.error(
            "The 'ultralytics' package is required for validation. Install with: pip install ultralytics"
        )
        return 1

    try:
        logger.info(
            "Running validation | weights=%s | split=%s | conf=%.2f | iou=%.2f | device=%s",
            weights_path,
            args.split,
            conf,
            iou,
            device,
        )
        model = YOLO(str(weights_path))
        val_results = model.val(
            data=str(data_yaml),
            split=args.split,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            batch=batch,
            device=device,
            project=str(output_dir.parent),
            name=output_dir.name,
            exist_ok=True,
            plots=True,
        )

        metrics = extract_validation_metrics(val_results)
        print("\n" + format_metrics_table(metrics, title=f"Validation Results ({args.split})"))

        report = {
            "weights": str(weights_path),
            "data": str(data_yaml),
            "split": args.split,
            "conf": conf,
            "iou": iou,
            "imgsz": imgsz,
            "device": device,
            **metrics,
        }
        report_path = output_dir / f"validation_{args.split}.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.info("Validation results saved to: %s", report_path)
        return 0

    except Exception as exc:
        logger.exception("Validation failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
