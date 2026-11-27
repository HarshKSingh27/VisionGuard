"""Comprehensive evaluation script for VisionGuard YOLOv8 defect detection."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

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
    from ml.validate import extract_validation_metrics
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
    from validate import extract_validation_metrics

logger = get_logger("visionguard.evaluate")

SUPPORTED_IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for comprehensive evaluation."""
    parser = argparse.ArgumentParser(
        description="Evaluate a trained YOLOv8 model with per-class F1, mAP, confusion matrix, and latency."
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
        default="test",
        help="Dataset split to evaluate (default: test).",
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
        help="IoU threshold (default: from training_config.yaml or 0.45).",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=None,
        help="Image size in pixels (default: from training_config.yaml or 640).",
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
        help="Optional training configuration YAML.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ML_DIR / "runs" / "evaluation",
        help="Directory for JSON report and plots (default: ml/runs/evaluation).",
    )
    return parser.parse_args(argv)


def compute_f1(precision: float, recall: float) -> float:
    """Compute F1 score with zero-division protection."""
    denom = precision + recall
    return (2.0 * precision * recall / denom) if denom > 0.0 else 0.0


def enrich_with_f1(metrics: dict[str, Any]) -> dict[str, Any]:
    """Add per-class and overall F1 scores to extracted validation metrics."""
    per_class_enriched: dict[str, dict[str, float]] = {}
    f1_values: list[float] = []

    for cls_name, cls_metrics in metrics["per_class"].items():
        p = float(cls_metrics["Precision"])
        r = float(cls_metrics["Recall"])
        f1 = compute_f1(p, r)
        f1_values.append(f1)
        per_class_enriched[cls_name] = {
            "Precision": p,
            "Recall": r,
            "F1": f1,
            "mAP@0.50": float(cls_metrics["mAP@0.50"]),
            "mAP@0.50:0.95": float(cls_metrics["mAP@0.50:0.95"]),
        }

    overall_p = float(metrics["overall"]["Precision"])
    overall_r = float(metrics["overall"]["Recall"])
    overall_enriched = {
        "Precision": overall_p,
        "Recall": overall_r,
        "F1": compute_f1(overall_p, overall_r),
        "Macro F1": float(np.mean(f1_values)) if f1_values else 0.0,
        "mAP@0.50": float(metrics["overall"]["mAP@0.50"]),
        "mAP@0.50:0.95": float(metrics["overall"]["mAP@0.50:0.95"]),
    }
    return {"overall": overall_enriched, "per_class": per_class_enriched}


def resolve_split_images(data_yaml: Path, split: str) -> list[Path]:
    """Collect image file paths for the requested dataset split from ``dataset.yaml``."""
    data_cfg = load_config(data_yaml)
    if split not in data_cfg:
        raise ValueError(f"Split '{split}' is not defined in {data_yaml}")

    base_raw = data_cfg.get("path")
    if base_raw:
        base_path = Path(base_raw)
        if not base_path.is_absolute():
            base_path = (data_yaml.parent / base_path).resolve()
    else:
        base_path = data_yaml.parent

    split_entry = Path(data_cfg[split])
    target = split_entry if split_entry.is_absolute() else (base_path / split_entry).resolve()

    if target.is_file() and target.suffix.lower() == ".txt":
        lines = [line.strip() for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
        return [
            (Path(p) if Path(p).is_absolute() else (base_path / p).resolve())
            for p in lines
        ]

    if target.is_dir():
        return sorted(
            p
            for p in target.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
        )

    raise FileNotFoundError(f"Split path does not exist for '{split}': {target}")


def measure_inference_latency(
    model: Any,
    image_paths: list[Path],
    conf: float,
    iou: float,
    imgsz: int,
    device: str,
) -> dict[str, Any]:
    """Measure per-image inference latency across a list of images."""
    if not image_paths:
        return {
            "num_images": 0,
            "total_time_sec": 0.0,
            "avg_inference_ms": 0.0,
            "min_inference_ms": 0.0,
            "max_inference_ms": 0.0,
            "fps": 0.0,
        }

    # Warm-up pass to avoid skewing timings with initial CUDA/graph setup
    model.predict(
        source=str(image_paths[0]),
        conf=conf,
        iou=iou,
        imgsz=imgsz,
        device=device,
        verbose=False,
    )

    latencies_ms: list[float] = []
    for img_path in image_paths:
        start = time.perf_counter()
        model.predict(
            source=str(img_path),
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            device=device,
            verbose=False,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        latencies_ms.append(elapsed_ms)

    total_sec = sum(latencies_ms) / 1000.0
    avg_ms = float(np.mean(latencies_ms))
    return {
        "num_images": len(image_paths),
        "total_time_sec": total_sec,
        "avg_inference_ms": avg_ms,
        "min_inference_ms": float(np.min(latencies_ms)),
        "max_inference_ms": float(np.max(latencies_ms)),
        "fps": (1000.0 / avg_ms) if avg_ms > 0.0 else 0.0,
    }


def plot_confusion_matrix(
    matrix: np.ndarray,
    labels: list[str],
    output_path: Path,
) -> Path:
    """Plot and save a confusion matrix heatmap with matplotlib."""
    mat = np.asarray(matrix, dtype=np.float64)
    col_sums = mat.sum(axis=0, keepdims=True)
    norm_mat = np.divide(mat, col_sums, out=np.zeros_like(mat), where=col_sums > 0)

    n = len(labels)
    fig, ax = plt.subplots(figsize=(max(8, n + 1.5), max(7, n + 0.5)))
    im = ax.imshow(norm_mat, interpolation="nearest", cmap="Blues", vmin=0.0, vmax=1.0)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Column-Normalized Proportion")

    ax.set(
        xticks=np.arange(n),
        yticks=np.arange(n),
        xticklabels=labels,
        yticklabels=labels,
        ylabel="Predicted Class",
        xlabel="Ground Truth Class",
        title="VisionGuard Defect Detection Confusion Matrix",
    )
    plt.setp(ax.get_xticklabels(), rotation=35, ha="right", rotation_mode="anchor")

    for i in range(n):
        for j in range(n):
            count = int(round(mat[i, j]))
            pct = norm_mat[i, j] * 100.0
            text_color = "white" if norm_mat[i, j] > 0.5 else "black"
            ax.text(
                j,
                i,
                f"{count}\n({pct:.0f}%)",
                ha="center",
                va="center",
                color=text_color,
                fontsize=8,
            )

    plt.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def plot_per_class_metrics(per_class: dict[str, dict[str, float]], output_path: Path) -> Path:
    """Plot a grouped bar chart of Precision, Recall, F1, and mAP@0.50 per class."""
    classes = list(per_class.keys())
    metric_keys = ("Precision", "Recall", "F1", "mAP@0.50")
    x = np.arange(len(classes))
    bar_width = 0.19

    fig, ax = plt.subplots(figsize=(12, 6))
    for offset_idx, key in enumerate(metric_keys):
        values = [per_class[c][key] for c in classes]
        ax.bar(x + (offset_idx - 1.5) * bar_width, values, bar_width, label=key)

    ax.set_xticks(x)
    ax.set_xticklabels(classes, rotation=20, ha="right")
    ax.set_ylim(0.0, 1.08)
    ax.set_ylabel("Score")
    ax.set_title("Per-Class Evaluation Metrics (NEU-DET)")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="upper right")

    plt.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def main(argv: list[str] | None = None) -> int:
    """Run comprehensive evaluation and save JSON report and plots."""
    args = parse_args(argv)

    eval_cfg: dict[str, Any] = {}
    train_cfg: dict[str, Any] = {}
    if args.config is not None:
        try:
            cfg = load_config(args.config)
            eval_cfg = cfg.get("evaluation", {})
            train_cfg = cfg.get("training", {})
        except FileNotFoundError:
            logger.debug("Optional config not found at %s; using CLI defaults.", args.config)
        except ValueError as exc:
            logger.warning("Invalid config %s (%s); using CLI defaults.", args.config, exc)

    weights_path = resolve_path(args.weights)
    if not weights_path.exists():
        logger.error("Model weights not found: %s", weights_path)
        return 1

    data_yaml = resolve_path(args.data)
    if not data_yaml.exists():
        logger.error("Dataset YAML not found: %s", data_yaml)
        return 1

    # Use standard Ultralytics mAP PR-curve defaults (conf=0.001, iou=0.6) unless explicitly overridden
    conf = args.conf if args.conf is not None else 0.001
    iou = args.iou if args.iou is not None else 0.6
    pred_conf = float(eval_cfg.get("conf", 0.25))
    imgsz = args.imgsz if args.imgsz is not None else int(train_cfg.get("imgsz", 640))
    device = get_device(args.device if args.device is not None else train_cfg.get("device"))

    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = (Path.cwd() / output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        from ultralytics import YOLO
    except ImportError:
        logger.error(
            "The 'ultralytics' package is required for evaluation. Install with: pip install ultralytics"
        )
        return 1

    try:
        logger.info(
            "Loading model %s for evaluation on '%s' split (device=%s)...",
            weights_path,
            args.split,
            device,
        )
        model = YOLO(str(weights_path))

        val_results = model.val(
            data=str(data_yaml),
            split=args.split,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            device=device,
            project=str(output_dir),
            name="val_artifacts",
            exist_ok=True,
            plots=True,
            verbose=False,
        )

        raw_metrics = extract_validation_metrics(val_results)
        metrics = enrich_with_f1(raw_metrics)

        names_map = getattr(val_results, "names", None) or {
            idx: name for idx, name in enumerate(CLASS_NAMES)
        }
        class_labels = [str(names_map[i]) for i in sorted(names_map)]

        cm_obj = getattr(val_results, "confusion_matrix", None)
        cm_matrix = getattr(cm_obj, "matrix", None)
        if cm_matrix is None:
            cm_size = len(class_labels) + 1
            cm_array = np.zeros((cm_size, cm_size), dtype=np.float64)
        else:
            cm_array = np.asarray(cm_matrix, dtype=np.float64)

        cm_labels = (
            [*class_labels, "background"]
            if cm_array.shape[0] == len(class_labels) + 1
            else class_labels[: cm_array.shape[0]]
        )

        cm_plot_path = plot_confusion_matrix(
            cm_array, cm_labels, output_dir / "confusion_matrix.png"
        )
        per_class_plot_path = plot_per_class_metrics(
            metrics["per_class"], output_dir / "per_class_metrics.png"
        )

        split_images = resolve_split_images(data_yaml, args.split)
        logger.info("Benchmarking inference latency across %d '%s' images...", len(split_images), args.split)
        timing = measure_inference_latency(
            model=model,
            image_paths=split_images,
            conf=pred_conf,
            iou=0.45,
            imgsz=imgsz,
            device=device,
        )

        print("\n" + format_metrics_table(metrics, title=f"Evaluation Report ({args.split})"))
        print(
            "\n"
            + format_metrics_table(
                {
                    "Test Images": timing["num_images"],
                    "Avg Inference (ms)": timing["avg_inference_ms"],
                    "Min Inference (ms)": timing["min_inference_ms"],
                    "Max Inference (ms)": timing["max_inference_ms"],
                    "Throughput (FPS)": timing["fps"],
                },
                title="Inference Latency Summary",
            )
        )

        report = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "weights": str(weights_path),
            "data": str(data_yaml),
            "split": args.split,
            "thresholds": {"conf": conf, "iou": iou, "imgsz": imgsz},
            "device": device,
            "overall": metrics["overall"],
            "per_class": metrics["per_class"],
            "timing": timing,
            "confusion_matrix": {
                "labels": cm_labels,
                "matrix": cm_array.tolist(),
            },
            "plots": {
                "confusion_matrix": str(cm_plot_path),
                "per_class_metrics": str(per_class_plot_path),
            },
        }
        report_path = output_dir / "evaluation_report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

        logger.info("Saved evaluation report JSON to: %s", report_path)
        logger.info("Saved confusion matrix plot to: %s", cm_plot_path)
        logger.info("Saved per-class metrics plot to: %s", per_class_plot_path)
        return 0

    except Exception as exc:
        logger.exception("Evaluation failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
