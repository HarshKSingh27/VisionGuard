"""YOLOv8 training script for VisionGuard steel surface defect detection."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

try:
    from ml.utils import (
        ML_DIR,
        PROJECT_ROOT,
        format_metrics_table,
        get_device,
        get_logger,
        load_config,
        plot_training_curves,
        resolve_path,
        setup_seed,
    )
except ImportError:
    from utils import (
        ML_DIR,
        PROJECT_ROOT,
        format_metrics_table,
        get_device,
        get_logger,
        load_config,
        plot_training_curves,
        resolve_path,
        setup_seed,
    )

logger = get_logger("visionguard.train")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for YOLOv8 training."""
    parser = argparse.ArgumentParser(
        description="Train YOLOv8 on the NEU-DET steel surface defect dataset."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=ML_DIR / "configs" / "training_config.yaml",
        help="Path to YAML training configuration (default: ml/configs/training_config.yaml).",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=None,
        help="Optional override path to dataset.yaml.",
    )
    parser.add_argument(
        "--weights",
        type=str,
        default=None,
        help="Model weights path or checkpoint (overrides config model.weights).",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=None,
        help="Number of training epochs (overrides config training.epochs).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Batch size (overrides config training.batch).",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=None,
        help="Input image size in pixels (overrides config training.imgsz).",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Compute device e.g. 'cuda', '0', or 'cpu' (overrides config training.device).",
    )
    parser.add_argument(
        "--lr",
        type=float,
        default=None,
        help="Initial learning rate lr0 (overrides config training.lr).",
    )
    parser.add_argument(
        "--patience",
        type=int,
        default=None,
        help="Early stopping patience in epochs (overrides config training.patience).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed (overrides config training.seed).",
    )
    parser.add_argument(
        "--resume",
        nargs="?",
        const="__AUTO__",
        default=None,
        help="Resume training from last checkpoint, or pass explicit path to .pt checkpoint.",
    )
    parser.add_argument(
        "--name",
        type=str,
        default=None,
        help="Experiment run name inside ml/runs/ (overrides config training.name).",
    )
    return parser.parse_args(argv)


def _extract_final_metrics(results: Any, save_dir: Path) -> dict[str, Any]:
    """Extract summary training metrics from Ultralytics train return value."""
    metrics: dict[str, Any] = {}
    results_dict = getattr(results, "results_dict", None)
    if isinstance(results_dict, dict):
        key_map = {
            "metrics/precision(B)": "Precision",
            "metrics/recall(B)": "Recall",
            "metrics/mAP50(B)": "mAP@0.50",
            "metrics/mAP50-95(B)": "mAP@0.50:0.95",
            "fitness": "Fitness",
        }
        for raw_key, display_key in key_map.items():
            if raw_key in results_dict:
                metrics[display_key] = float(results_dict[raw_key])

    best_pt = save_dir / "weights" / "best.pt"
    last_pt = save_dir / "weights" / "last.pt"
    if best_pt.exists():
        metrics["Best Weights"] = str(best_pt)
    if last_pt.exists():
        metrics["Last Weights"] = str(last_pt)
    metrics["Run Directory"] = str(save_dir)
    return metrics


def build_train_kwargs(
    config: dict[str, Any],
    args: argparse.Namespace,
    data_yaml: Path,
    device: str,
    resume_flag: bool,
) -> dict[str, Any]:
    """Assemble keyword arguments for ``YOLO.train()`` from YAML config and CLI overrides."""
    train_cfg = config.get("training", {})

    project_raw = train_cfg.get("project", "ml/runs")
    project_path = Path(project_raw)
    if not project_path.is_absolute():
        project_path = (PROJECT_ROOT / project_path).resolve()

    lr0 = args.lr if args.lr is not None else float(train_cfg.get("lr", train_cfg.get("lr0", 0.01)))
    epochs = args.epochs if args.epochs is not None else int(train_cfg.get("epochs", 100))
    batch = args.batch_size if args.batch_size is not None else int(train_cfg.get("batch", 16))
    imgsz = args.imgsz if args.imgsz is not None else int(train_cfg.get("imgsz", 640))
    patience = args.patience if args.patience is not None else int(train_cfg.get("patience", 20))
    seed = args.seed if args.seed is not None else int(train_cfg.get("seed", 42))
    run_name = args.name if args.name is not None else str(train_cfg.get("name", "train"))

    kwargs: dict[str, Any] = {
        "data": str(data_yaml),
        "epochs": epochs,
        "batch": batch,
        "imgsz": imgsz,
        "lr0": lr0,
        "lrf": float(train_cfg.get("lrf", 0.01)),
        "patience": patience,
        "seed": seed,
        "optimizer": str(train_cfg.get("optimizer", "SGD")),
        "momentum": float(train_cfg.get("momentum", 0.937)),
        "weight_decay": float(train_cfg.get("weight_decay", 0.0005)),
        "warmup_epochs": float(train_cfg.get("warmup_epochs", 3.0)),
        "workers": int(train_cfg.get("workers", 8)),
        "device": device,
        "project": str(project_path),
        "name": run_name,
        "exist_ok": bool(train_cfg.get("exist_ok", False)),
        "save": bool(train_cfg.get("save", True)),
        "plots": bool(train_cfg.get("plots", True)),
        "amp": bool(train_cfg.get("amp", True)),
        "resume": resume_flag,
        # Augmentation parameters
        "hsv_h": float(train_cfg.get("hsv_h", 0.015)),
        "hsv_s": float(train_cfg.get("hsv_s", 0.4)),
        "hsv_v": float(train_cfg.get("hsv_v", 0.4)),
        "degrees": float(train_cfg.get("degrees", 0.0)),
        "translate": float(train_cfg.get("translate", 0.1)),
        "scale": float(train_cfg.get("scale", 0.5)),
        "fliplr": float(train_cfg.get("fliplr", 0.5)),
        "flipud": float(train_cfg.get("flipud", 0.5)),
        "mosaic": float(train_cfg.get("mosaic", 1.0)),
    }
    return kwargs


def main(argv: list[str] | None = None) -> int:
    """Execute YOLOv8 training pipeline."""
    args = parse_args(argv)

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("Failed to load training configuration: %s", exc)
        return 1

    model_cfg = config.get("model", {})
    dataset_cfg = config.get("dataset", {})
    train_cfg = config.get("training", {})

    seed = args.seed if args.seed is not None else int(train_cfg.get("seed", 42))
    setup_seed(seed)

    raw_data = args.data if args.data is not None else dataset_cfg.get("data_yaml", "datasets/processed/dataset.yaml")
    data_yaml = resolve_path(raw_data)
    if not data_yaml.exists():
        logger.error(
            "Dataset YAML not found at %s. Run ml/data_preparation.py first or pass --data.",
            data_yaml,
        )
        return 1

    device = get_device(args.device if args.device is not None else train_cfg.get("device"))

    resume_flag = False
    if args.resume is not None:
        resume_flag = True
        if args.resume != "__AUTO__":
            weights_source = args.resume
        elif args.weights is not None:
            weights_source = args.weights
        else:
            run_name = args.name if args.name is not None else str(train_cfg.get("name", "train"))
            project_raw = train_cfg.get("project", "ml/runs")
            project_path = Path(project_raw)
            if not project_path.is_absolute():
                project_path = (PROJECT_ROOT / project_path).resolve()
            candidate_last = project_path / run_name / "weights" / "last.pt"
            if candidate_last.exists():
                weights_source = str(candidate_last)
                logger.info("Auto-detected checkpoint for resume: %s", candidate_last)
            else:
                weights_source = str(model_cfg.get("weights", "yolov8n.pt"))
    else:
        weights_source = args.weights or str(model_cfg.get("weights", "yolov8n.pt"))

    # Resolve local weights path if not a bare Ultralytics hub identifier (e.g. yolov8n.pt)
    if Path(weights_source).parent != Path(".") or Path(weights_source).exists():
        resolved_w = resolve_path(weights_source)
        if not resolved_w.exists():
            logger.error("Specified weights file not found: %s", resolved_w)
            return 1
        weights_source = str(resolved_w)

    train_kwargs = build_train_kwargs(config, args, data_yaml, device, resume_flag)

    try:
        from ultralytics import YOLO
    except ImportError:
        logger.error(
            "The 'ultralytics' package is required for training. Install with: pip install ultralytics"
        )
        return 1

    logger.info("Loading YOLOv8 model: %s", weights_source)
    logger.info(
        "Starting training | device=%s | epochs=%s | batch=%s | imgsz=%s | lr0=%s",
        device,
        train_kwargs["epochs"],
        train_kwargs["batch"],
        train_kwargs["imgsz"],
        train_kwargs["lr0"],
    )

    try:
        model = YOLO(weights_source)
        results = model.train(**train_kwargs)

        trainer = getattr(model, "trainer", None)
        save_dir = Path(getattr(results, "save_dir", None) or getattr(trainer, "save_dir", Path(train_kwargs["project"]) / train_kwargs["name"]))

        results_csv = save_dir / "results.csv"
        if results_csv.exists():
            try:
                curve_path = plot_training_curves(results_csv, save_dir)
                logger.info("Saved training curves plot to: %s", curve_path)
            except Exception as plot_exc:
                logger.warning("Could not generate training curves plot: %s", plot_exc)

        final_metrics = _extract_final_metrics(results, save_dir)
        print("\n" + format_metrics_table(final_metrics, title="Training Summary"))
        return 0

    except KeyboardInterrupt:
        logger.warning("Training interrupted by user.")
        return 130
    except Exception as exc:
        logger.exception("Training failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
