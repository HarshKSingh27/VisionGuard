"""Shared utilities for the VisionGuard ML pipeline."""

from __future__ import annotations

import csv
import logging
import os
import random
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

try:
    import yaml
except ImportError:  # pragma: no cover - handled gracefully in load_config
    yaml = None  # type: ignore[assignment]

ML_DIR: Path = Path(__file__).resolve().parent
PROJECT_ROOT: Path = ML_DIR.parent

CLASS_NAMES: tuple[str, ...] = (
    "crazing",
    "inclusion",
    "patches",
    "pitted_surface",
    "rolled-in_scale",
    "scratches",
)

# Distinct BGR colors for OpenCV visualization (one per NEU-DET class)
CLASS_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "crazing": (56, 56, 255),          # Red
    "inclusion": (255, 144, 30),       # Dodger Blue
    "patches": (0, 200, 83),           # Emerald Green
    "pitted_surface": (0, 215, 255),   # Gold / Amber
    "rolled-in_scale": (220, 80, 200), # Violet
    "scratches": (255, 200, 0),        # Cyan
}


def get_logger(name: str = "visionguard", level: int = logging.INFO) -> logging.Logger:
    """Create or retrieve a configured console logger.

    Args:
        name: Logger name.
        level: Logging level (e.g. ``logging.INFO``).

    Returns:
        Configured ``logging.Logger`` instance.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


def resolve_path(path: str | Path, base_dir: Path | None = None) -> Path:
    """Resolve a path relative to the current working directory or project root.

    Args:
        path: Input file or directory path.
        base_dir: Fallback base directory when ``path`` is relative and does not
            exist relative to the current working directory. Defaults to
            ``PROJECT_ROOT``.

    Returns:
        Resolved ``Path`` object.
    """
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    fallback_root = base_dir if base_dir is not None else PROJECT_ROOT
    return (fallback_root / candidate).resolve()


def load_config(path: str | Path) -> dict[str, Any]:
    """Load and validate a YAML configuration file.

    Args:
        path: Path to the YAML file.

    Returns:
        Parsed configuration dictionary.

    Raises:
        FileNotFoundError: If the configuration file does not exist.
        ValueError: If the YAML root object is not a mapping.
        yaml.YAMLError: If the YAML syntax is invalid.
    """
    if yaml is None:
        raise ImportError(
            "PyYAML is required to load configuration files. Install it with: pip install pyyaml"
        )

    config_path = Path(path)
    if not config_path.exists():
        alt_path = resolve_path(config_path, base_dir=ML_DIR)
        if alt_path.exists():
            config_path = alt_path
        else:
            root_alt = resolve_path(config_path, base_dir=PROJECT_ROOT)
            if root_alt.exists():
                config_path = root_alt
            else:
                raise FileNotFoundError(f"Configuration file not found: {path}")

    with config_path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)

    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(
            f"Expected YAML mapping at root of {config_path}, got {type(data).__name__}"
        )
    return data


def setup_seed(seed: int = 42) -> None:
    """Configure random seeds across Python, NumPy, and PyTorch for reproducibility.

    Args:
        seed: Non-negative integer seed value.
    """
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)

    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed(seed)
            torch.cuda.manual_seed_all(seed)
        if hasattr(torch.backends, "cudnn"):
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
    except ImportError:
        pass


def get_device(preferred: str | None = None) -> str:
    """Detect and return the compute device string (``'cuda'`` or ``'cpu'``).

    Args:
        preferred: Optional explicit device override (e.g. ``'cpu'``, ``'cuda'``,
            ``'cuda:0'``, or ``'auto'``). When ``None`` or ``'auto'``, CUDA
            availability is checked automatically.

    Returns:
        Device identifier string suitable for PyTorch / Ultralytics.
    """
    if preferred is not None and preferred.strip().lower() not in ("", "auto"):
        cleaned = preferred.strip()
        if cleaned.lower().startswith("cuda"):
            try:
                import torch

                if not torch.cuda.is_available():
                    get_logger(__name__).warning(
                        "CUDA requested ('%s') but no GPU is available; falling back to 'cpu'.",
                        cleaned,
                    )
                    return "cpu"
            except ImportError:
                return "cpu"
        return cleaned

    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _read_results_csv(csv_path: Path) -> tuple[list[float], dict[str, list[float]]]:
    """Parse an Ultralytics ``results.csv`` file into epoch list and metric columns."""
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"CSV file has no header row: {csv_path}")

        fieldnames = [name.strip() for name in reader.fieldnames]
        series: dict[str, list[float]] = {name: [] for name in fieldnames}

        for row in reader:
            cleaned_row = {
                (k.strip() if k is not None else ""): (v.strip() if v is not None else "")
                for k, v in row.items()
            }
            for col in fieldnames:
                raw_val = cleaned_row.get(col, "")
                try:
                    series[col].append(float(raw_val))
                except (ValueError, TypeError):
                    series[col].append(float("nan"))

    epochs = series.get("epoch", [])
    if not epochs:
        first_col = next(iter(series.values()), [])
        epochs = list(range(1, len(first_col) + 1))

    if not epochs:
        raise ValueError(f"CSV file contains no data rows: {csv_path}")

    return epochs, series


def plot_training_curves(results_csv: str | Path, output_dir: str | Path) -> Path:
    """Plot training/validation losses and detection metrics from Ultralytics ``results.csv``.

    Args:
        results_csv: Path to Ultralytics ``results.csv``.
        output_dir: Directory where ``training_curves.png`` will be saved.

    Returns:
        Path to the saved PNG plot.

    Raises:
        FileNotFoundError: If ``results_csv`` does not exist.
        ValueError: If ``results_csv`` cannot be parsed or is empty.
    """
    csv_path = Path(results_csv)
    if not csv_path.exists():
        raise FileNotFoundError(f"Training results CSV not found: {csv_path}")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / "training_curves.png"

    epochs, series = _read_results_csv(csv_path)

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    fig.suptitle("VisionGuard YOLOv8 Training Curves", fontsize=14, fontweight="bold")

    panel_specs = [
        (axes[0, 0], "Box Loss", [("train/box_loss", "Train"), ("val/box_loss", "Val")], "Loss"),
        (axes[0, 1], "Class Loss", [("train/cls_loss", "Train"), ("val/cls_loss", "Val")], "Loss"),
        (axes[0, 2], "DFL Loss", [("train/dfl_loss", "Train"), ("val/dfl_loss", "Val")], "Loss"),
        (
            axes[1, 0],
            "Precision & Recall",
            [("metrics/precision(B)", "Precision"), ("metrics/recall(B)", "Recall")],
            "Score",
        ),
        (
            axes[1, 1],
            "mAP Metrics",
            [("metrics/mAP50(B)", "mAP@0.50"), ("metrics/mAP50-95(B)", "mAP@0.50:0.95")],
            "mAP",
        ),
        (axes[1, 2], "Learning Rate", [("lr/pg0", "lr/pg0"), ("lr/pg1", "lr/pg1")], "LR"),
    ]

    for ax, title, columns, ylabel in panel_specs:
        plotted = False
        for col_name, label in columns:
            if col_name in series and len(series[col_name]) == len(epochs):
                ax.plot(epochs, series[col_name], label=label, linewidth=1.8)
                plotted = True
        ax.set_title(title)
        ax.set_xlabel("Epoch")
        ax.set_ylabel(ylabel)
        ax.grid(True, linestyle="--", alpha=0.4)
        if plotted:
            ax.legend(loc="best", fontsize=8)
        else:
            ax.text(
                0.5,
                0.5,
                "No data available",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=9,
                color="gray",
            )

    plt.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _format_cell(value: Any) -> str:
    """Format a metric cell value for readable tabular output."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if np.isnan(value):
            return "NaN"
        return f"{value:.4f}"
    return str(value)


def _render_grid(headers: list[str], rows: list[list[str]], title: str | None = None) -> str:
    """Render an ASCII grid table from headers and string rows."""
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))

    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    header_line = "| " + " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)) + " |"

    lines: list[str] = []
    if title:
        lines.append(title)
    lines.append(sep)
    lines.append(header_line)
    lines.append(sep)
    for row in rows:
        lines.append(
            "| " + " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)) + " |"
        )
    lines.append(sep)
    return "\n".join(lines)


def format_metrics_table(
    metrics: dict[str, Any] | list[dict[str, Any]],
    title: str | None = None,
) -> str:
    """Format evaluation, validation, or detection metrics into an aligned ASCII table.

    Supports:
    - A list of row dictionaries (e.g., detection summaries or class rows).
    - A nested dictionary containing ``'overall'`` and/or ``'per_class'`` entries.
    - A dictionary mapping class names to metric dictionaries.
    - A flat dictionary mapping metric names to scalar values.

    Args:
        metrics: Metrics data structure to format.
        title: Optional heading displayed above the table.

    Returns:
        Formatted multi-line table string.
    """
    if not metrics:
        return f"{title}\n(no metrics)" if title else "(no metrics)"

    if isinstance(metrics, list):
        headers: list[str] = []
        for item in metrics:
            for key in item.keys():
                if str(key) not in headers:
                    headers.append(str(key))
        rows = [[_format_cell(item.get(h)) for h in headers] for item in metrics]
        return _render_grid(headers, rows, title=title)

    if "overall" in metrics or "per_class" in metrics:
        sections: list[str] = []
        if title:
            sections.append(title)
        overall = metrics.get("overall")
        if isinstance(overall, dict) and overall:
            sections.append(format_metrics_table(overall, title="Overall Metrics"))
        per_class = metrics.get("per_class")
        if isinstance(per_class, dict) and per_class:
            sections.append(format_metrics_table(per_class, title="Per-Class Metrics"))
        return "\n\n".join(sections)

    if all(isinstance(v, dict) for v in metrics.values()):
        metric_keys: list[str] = []
        for subdict in metrics.values():
            for key in subdict.keys():
                if str(key) not in metric_keys:
                    metric_keys.append(str(key))
        headers = ["Class", *metric_keys]
        rows = []
        for class_name, subdict in metrics.items():
            rows.append([str(class_name), *[_format_cell(subdict.get(k)) for k in metric_keys]])
        return _render_grid(headers, rows, title=title)

    headers = ["Metric", "Value"]
    rows = [[str(k), _format_cell(v)] for k, v in metrics.items()]
    return _render_grid(headers, rows, title=title)
