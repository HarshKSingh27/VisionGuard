"""Data preparation pipeline for NEU-DET steel surface defect detection (Pascal VOC -> YOLO)."""

from __future__ import annotations

import argparse
import math
import random
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patches
from PIL import Image

try:
    from ml.utils import (
        CLASS_NAMES,
        PROJECT_ROOT,
        format_metrics_table,
        get_logger,
        resolve_path,
        setup_seed,
    )
except ImportError:
    from utils import (
        CLASS_NAMES,
        PROJECT_ROOT,
        format_metrics_table,
        get_logger,
        resolve_path,
        setup_seed,
    )

logger = get_logger("visionguard.data_prep")

SUPPORTED_IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
)

CLASS_TO_ID: dict[str, int] = {name: idx for idx, name in enumerate(CLASS_NAMES)}
CLASS_ALIASES: dict[str, str] = {
    "rolled_in_scale": "rolled-in_scale",
    "rolled in scale": "rolled-in_scale",
    "pitted surface": "pitted_surface",
}

VIS_COLORS: tuple[str, ...] = (
    "#e6194b",
    "#3cb44b",
    "#ffe119",
    "#4363d8",
    "#f58231",
    "#911eb4",
)


@dataclass(frozen=True)
class YoloBBox:
    """Normalized YOLO bounding box representation."""

    class_id: int
    x_center: float
    y_center: float
    width: float
    height: float

    def to_yolo_line(self) -> str:
        """Format bounding box as a single YOLO annotation line."""
        return (
            f"{self.class_id} "
            f"{self.x_center:.6f} "
            f"{self.y_center:.6f} "
            f"{self.width:.6f} "
            f"{self.height:.6f}"
        )


@dataclass(frozen=True)
class AnnotatedSample:
    """Validated image paired with its converted YOLO bounding boxes."""

    image_path: Path
    annotation_path: Path
    width: int
    height: int
    boxes: tuple[YoloBBox, ...]

    @property
    def class_ids(self) -> list[int]:
        """Return list of class IDs present in this image."""
        return [box.class_id for box in self.boxes]


def normalize_class_name(raw_name: str) -> str:
    """Normalize raw XML class label text to canonical NEU-DET class name."""
    cleaned = raw_name.strip().lower()
    return CLASS_ALIASES.get(cleaned, cleaned)


def validate_bbox(
    xmin: float,
    ymin: float,
    xmax: float,
    ymax: float,
    img_width: int,
    img_height: int,
) -> tuple[bool, str | None]:
    """Validate Pascal VOC bounding box coordinates against image bounds.

    Args:
        xmin: Left pixel coordinate.
        ymin: Top pixel coordinate.
        xmax: Right pixel coordinate.
        ymax: Bottom pixel coordinate.
        img_width: Image width in pixels.
        img_height: Image height in pixels.

    Returns:
        Tuple of ``(is_valid, reason_if_invalid)``.
    """
    if img_width <= 0 or img_height <= 0:
        return False, f"non-positive image size ({img_width}x{img_height})"

    coords = (xmin, ymin, xmax, ymax)
    if not all(math.isfinite(val) for val in coords):
        return False, f"non-finite bbox coordinates {coords}"

    if xmax <= xmin or ymax <= ymin:
        return False, f"non-positive box dimensions ({xmin}, {ymin}, {xmax}, {ymax})"

    if xmin < 0 or ymin < 0 or xmax > img_width or ymax > img_height:
        return (
            False,
            f"out-of-bounds bbox ({xmin}, {ymin}, {xmax}, {ymax}) for image {img_width}x{img_height}",
        )

    return True, None


def voc_to_yolo_bbox(
    class_id: int,
    xmin: float,
    ymin: float,
    xmax: float,
    ymax: float,
    img_width: int,
    img_height: int,
) -> YoloBBox:
    """Convert validated Pascal VOC box coordinates to normalized YOLO format."""
    x_center = ((xmin + xmax) / 2.0) / img_width
    y_center = ((ymin + ymax) / 2.0) / img_height
    width = (xmax - xmin) / img_width
    height = (ymax - ymin) / img_height

    if not (
        0.0 <= x_center <= 1.0
        and 0.0 <= y_center <= 1.0
        and 0.0 < width <= 1.0
        and 0.0 < height <= 1.0
    ):
        raise ValueError(
            f"Normalized YOLO box out of range: ({x_center}, {y_center}, {width}, {height})"
        )

    return YoloBBox(
        class_id=class_id,
        x_center=x_center,
        y_center=y_center,
        width=width,
        height=height,
    )


def discover_image_and_annotation_dirs(source_dir: Path) -> list[tuple[Path, Path]]:
    """Locate image and annotation directories inside a NEU-DET source directory.

    Supports both canonical layout (``IMAGES/`` and ``ANNOTATIONS/``) and
    pre-organized subdirectories (e.g. ``train/images`` & ``train/annotations``).

    Args:
        source_dir: Root directory of raw NEU-DET dataset.

    Returns:
        List of ``(images_dir, annotations_dir)`` pairs.

    Raises:
        FileNotFoundError: If the source directory or expected subfolders cannot be found.
    """
    if not source_dir.exists() or not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    direct_candidates = [
        (source_dir / "IMAGES", source_dir / "ANNOTATIONS"),
        (source_dir / "images", source_dir / "annotations"),
    ]
    for img_dir, ann_dir in direct_candidates:
        if img_dir.is_dir() and ann_dir.is_dir():
            return [(img_dir, ann_dir)]

    nested_pairs: list[tuple[Path, Path]] = []
    for sub in sorted(source_dir.iterdir()):
        if not sub.is_dir():
            continue
        for img_name, ann_name in (("IMAGES", "ANNOTATIONS"), ("images", "annotations")):
            img_dir = sub / img_name
            ann_dir = sub / ann_name
            if img_dir.is_dir() and ann_dir.is_dir():
                nested_pairs.append((img_dir, ann_dir))
                break

    if nested_pairs:
        logger.info(
            "Found %d nested image/annotation folder pairs under %s.",
            len(nested_pairs),
            source_dir,
        )
        return nested_pairs

    raise FileNotFoundError(
        f"Expected 'IMAGES/' and 'ANNOTATIONS/' subdirectories inside {source_dir}"
    )


def _read_image_size(image_path: Path) -> tuple[int, int] | None:
    """Verify image integrity and return ``(width, height)`` or ``None`` if corrupt."""
    try:
        if image_path.stat().st_size == 0:
            logger.warning("Skipping empty image file: %s", image_path)
            return None
        with Image.open(image_path) as img:
            img.load()
            width, height = img.size
        if width <= 0 or height <= 0:
            logger.warning(
                "Skipping image with invalid dimensions (%dx%d): %s",
                width,
                height,
                image_path,
            )
            return None
        return width, height
    except Exception as exc:
        logger.warning("Skipping corrupt or unreadable image %s: %s", image_path, exc)
        return None


def parse_voc_xml(
    xml_path: Path,
    actual_width: int,
    actual_height: int,
) -> list[YoloBBox]:
    """Parse a Pascal VOC XML annotation file into validated YOLO bounding boxes.

    Args:
        xml_path: Path to the ``.xml`` file.
        actual_width: Verified pixel width of the paired image.
        actual_height: Verified pixel height of the paired image.

    Returns:
        List of valid ``YoloBBox`` instances (may be empty if file is corrupt or
        all boxes fail validation).
    """
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
    except (ET.ParseError, OSError) as exc:
        logger.warning("Skipping corrupt or unreadable XML %s: %s", xml_path, exc)
        return []

    img_width, img_height = actual_width, actual_height
    size_node = root.find("size")
    if size_node is not None:
        w_text = size_node.findtext("width")
        h_text = size_node.findtext("height")
        try:
            xml_w = int(float(w_text)) if w_text else 0
            xml_h = int(float(h_text)) if h_text else 0
            if xml_w > 0 and xml_h > 0 and (xml_w != actual_width or xml_h != actual_height):
                logger.warning(
                    "XML size (%dx%d) differs from image size (%dx%d) in %s; using image size.",
                    xml_w,
                    xml_h,
                    actual_width,
                    actual_height,
                    xml_path.name,
                )
        except ValueError:
            logger.warning("Invalid <size> tag in %s; using actual image size.", xml_path)

    boxes: list[YoloBBox] = []
    for obj_idx, obj in enumerate(root.findall("object")):
        raw_name = obj.findtext("name")
        if not raw_name:
            logger.warning("Missing <name> on object #%d in %s; skipping box.", obj_idx, xml_path)
            continue

        class_name = normalize_class_name(raw_name)
        if class_name not in CLASS_TO_ID:
            logger.warning(
                "Unknown class '%s' in %s; skipping box.", raw_name.strip(), xml_path
            )
            continue
        class_id = CLASS_TO_ID[class_name]

        bndbox = obj.find("bndbox")
        if bndbox is None:
            logger.warning("Missing <bndbox> on object #%d in %s; skipping box.", obj_idx, xml_path)
            continue

        try:
            xmin = float(bndbox.findtext("xmin", ""))
            ymin = float(bndbox.findtext("ymin", ""))
            xmax = float(bndbox.findtext("xmax", ""))
            ymax = float(bndbox.findtext("ymax", ""))
        except ValueError:
            logger.warning(
                "Non-numeric <bndbox> coordinates on object #%d in %s; skipping box.",
                obj_idx,
                xml_path,
            )
            continue

        is_valid, reason = validate_bbox(xmin, ymin, xmax, ymax, img_width, img_height)
        if not is_valid:
            logger.warning("Invalid bbox in %s (%s); skipping box.", xml_path.name, reason)
            continue

        try:
            boxes.append(voc_to_yolo_bbox(class_id, xmin, ymin, xmax, ymax, img_width, img_height))
        except ValueError as exc:
            logger.warning("Bbox normalization error in %s: %s", xml_path.name, exc)

    return boxes


def collect_samples(source_dir: Path) -> tuple[list[AnnotatedSample], dict[str, int]]:
    """Discover, pair, and validate all image/annotation pairs from ``source_dir``."""
    dir_pairs = discover_image_and_annotation_dirs(source_dir)
    samples: list[AnnotatedSample] = []
    issues: Counter[str] = Counter()

    for img_dir, ann_dir in dir_pairs:
        images_by_key: dict[str, Path] = {}
        for path in sorted(img_dir.rglob("*")):
            if path.is_file() and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS:
                rel_key = path.relative_to(img_dir).with_suffix("").as_posix()
                if rel_key in images_by_key:
                    logger.warning("Duplicate image key '%s': keeping %s", rel_key, images_by_key[rel_key])
                else:
                    images_by_key[rel_key] = path

        annotations_by_key: dict[str, Path] = {}
        for path in sorted(ann_dir.rglob("*.xml")):
            if path.is_file():
                rel_key = path.relative_to(ann_dir).with_suffix("").as_posix()
                annotations_by_key[rel_key] = path

        missing_xml = sorted(set(images_by_key) - set(annotations_by_key))
        missing_img = sorted(set(annotations_by_key) - set(images_by_key))

        for key in missing_xml:
            logger.warning("Missing annotation XML for image: %s", images_by_key[key])
            issues["missing_annotations"] += 1

        for key in missing_img:
            logger.warning("Missing image file for annotation: %s", annotations_by_key[key])
            issues["missing_images"] += 1

        matched_keys = sorted(set(images_by_key) & set(annotations_by_key))
        for key in matched_keys:
            img_path = images_by_key[key]
            xml_path = annotations_by_key[key]

            size = _read_image_size(img_path)
            if size is None:
                issues["corrupt_images"] += 1
                continue

            width, height = size
            boxes = parse_voc_xml(xml_path, width, height)
            if not boxes:
                logger.warning("No valid bounding boxes found in %s; skipping sample.", xml_path)
                issues["empty_or_invalid_annotations"] += 1
                continue

            samples.append(
                AnnotatedSample(
                    image_path=img_path,
                    annotation_path=xml_path,
                    width=width,
                    height=height,
                    boxes=tuple(boxes),
                )
            )

    return samples, dict(issues)


def _assign_stratify_labels(samples: list[AnnotatedSample]) -> list[int]:
    """Assign each sample a single stratification class (rarest class present in image)."""
    global_counts: Counter[int] = Counter()
    for sample in samples:
        global_counts.update(sample.class_ids)

    labels: list[int] = []
    for sample in samples:
        # Pick the rarest class in the sample to keep minority classes balanced across splits
        primary_class = min(
            sample.class_ids,
            key=lambda cid: (global_counts[cid], cid),
        )
        labels.append(primary_class)
    return labels


def stratified_split(
    samples: list[AnnotatedSample],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> dict[str, list[AnnotatedSample]]:
    """Split samples into stratified ``train``, ``val``, and ``test`` sets.

    Uses ``sklearn.model_selection.train_test_split`` when class counts permit,
    falling back to deterministic per-stratum proportional splitting for very
    small datasets.
    """
    if not math.isclose(train_ratio + val_ratio + test_ratio, 1.0, abs_tol=1e-5):
        raise ValueError(
            f"Split ratios must sum to 1.0, got {train_ratio + val_ratio + test_ratio:.4f}"
        )
    if len(samples) < 3:
        raise ValueError(f"Need at least 3 valid samples to create splits, found {len(samples)}")

    labels = _assign_stratify_labels(samples)
    min_class_count = min(Counter(labels).values())

    if min_class_count >= 4:
        try:
            from sklearn.model_selection import train_test_split

            train_samples, temp_samples, _, temp_labels = train_test_split(
                samples,
                labels,
                test_size=(val_ratio + test_ratio),
                stratify=labels,
                random_state=seed,
            )
            relative_test_size = test_ratio / (val_ratio + test_ratio)
            val_samples, test_samples = train_test_split(
                temp_samples,
                test_size=relative_test_size,
                stratify=temp_labels,
                random_state=seed,
            )
            return {
                "train": list(train_samples),
                "val": list(val_samples),
                "test": list(test_samples),
            }
        except ValueError as exc:
            logger.warning(
                "sklearn stratified split failed (%s); using deterministic per-class fallback.",
                exc,
            )

    rng = random.Random(seed)
    by_label: dict[int, list[AnnotatedSample]] = defaultdict(list)
    for sample, label in zip(samples, labels):
        by_label[label].append(sample)

    splits: dict[str, list[AnnotatedSample]] = {"train": [], "val": [], "test": []}
    for label in sorted(by_label):
        group = list(by_label[label])
        rng.shuffle(group)
        n = len(group)
        if n >= 3:
            n_val = max(1, round(n * val_ratio))
            n_test = max(1, round(n * test_ratio))
            n_train = n - n_val - n_test
            if n_train < 1:
                n_train = 1
                if n_val >= n_test and n_val > 1:
                    n_val -= 1
                elif n_test > 1:
                    n_test -= 1
            splits["train"].extend(group[:n_train])
            splits["val"].extend(group[n_train : n_train + n_val])
            splits["test"].extend(group[n_train + n_val :])
        else:
            for item in group:
                target = min(("train", "val", "test"), key=lambda s: len(splits[s]) / max(
                    {"train": train_ratio, "val": val_ratio, "test": test_ratio}[s], 1e-6
                ))
                splits[target].append(item)

    for split_list in splits.values():
        rng.shuffle(split_list)

    return splits


def write_processed_dataset(
    splits: dict[str, list[AnnotatedSample]],
    output_dir: Path,
) -> Path:
    """Copy images, write YOLO label files, and generate ``dataset.yaml``."""
    output_dir = output_dir.resolve()
    for split_name in ("train", "val", "test"):
        (output_dir / "images" / split_name).mkdir(parents=True, exist_ok=True)
        (output_dir / "labels" / split_name).mkdir(parents=True, exist_ok=True)

    used_names: dict[str, set[str]] = {"train": set(), "val": set(), "test": set()}

    for split_name, split_samples in splits.items():
        img_out_dir = output_dir / "images" / split_name
        lbl_out_dir = output_dir / "labels" / split_name

        for idx, sample in enumerate(split_samples):
            stem = sample.image_path.stem
            suffix = sample.image_path.suffix.lower()
            out_stem = stem if stem not in used_names[split_name] else f"{stem}_{idx}"
            used_names[split_name].add(out_stem)

            dst_img = img_out_dir / f"{out_stem}{suffix}"
            dst_lbl = lbl_out_dir / f"{out_stem}.txt"

            shutil.copy2(sample.image_path, dst_img)
            label_lines = [box.to_yolo_line() for box in sample.boxes]
            dst_lbl.write_text("\n".join(label_lines) + "\n", encoding="utf-8")

    dataset_yaml_path = output_dir / "dataset.yaml"
    dataset_config: dict[str, Any] = {
        "path": output_dir.as_posix(),
        "train": "images/train",
        "val": "images/val",
        "test": "images/test",
        "nc": len(CLASS_NAMES),
        "names": {idx: name for idx, name in enumerate(CLASS_NAMES)},
    }

    try:
        import yaml

        yaml_text = yaml.safe_dump(dataset_config, sort_keys=False, default_flow_style=False)
    except ImportError:
        lines = [
            f"path: {dataset_config['path']}",
            f"train: {dataset_config['train']}",
            f"val: {dataset_config['val']}",
            f"test: {dataset_config['test']}",
            f"nc: {dataset_config['nc']}",
            "names:",
        ]
        for idx, name in enumerate(CLASS_NAMES):
            lines.append(f"  {idx}: {name}")
        yaml_text = "\n".join(lines) + "\n"

    dataset_yaml_path.write_text(yaml_text, encoding="utf-8")
    return dataset_yaml_path


def compute_distribution_stats(
    splits: dict[str, list[AnnotatedSample]],
) -> dict[str, dict[str, Any]]:
    """Compute per-class and per-split bounding box and image counts."""
    split_box_counts: dict[str, Counter[int]] = {
        split_name: Counter() for split_name in ("train", "val", "test")
    }
    for split_name, split_samples in splits.items():
        for sample in split_samples:
            split_box_counts[split_name].update(sample.class_ids)

    total_boxes = sum(sum(c.values()) for c in split_box_counts.values())
    stats: dict[str, dict[str, Any]] = {}

    for class_id, class_name in enumerate(CLASS_NAMES):
        tr = split_box_counts["train"][class_id]
        va = split_box_counts["val"][class_id]
        te = split_box_counts["test"][class_id]
        tot = tr + va + te
        share_pct = (100.0 * tot / total_boxes) if total_boxes > 0 else 0.0
        stats[class_name] = {
            "Train Boxes": tr,
            "Val Boxes": va,
            "Test Boxes": te,
            "Total Boxes": tot,
            "Share (%)": f"{share_pct:.2f}%",
        }

    stats["TOTAL"] = {
        "Train Boxes": sum(split_box_counts["train"].values()),
        "Val Boxes": sum(split_box_counts["val"].values()),
        "Test Boxes": sum(split_box_counts["test"].values()),
        "Total Boxes": total_boxes,
        "Share (%)": "100.00%" if total_boxes > 0 else "0.00%",
    }
    return stats


def visualize_samples(
    splits: dict[str, list[AnnotatedSample]],
    output_dir: Path,
    max_samples: int = 6,
) -> Path | None:
    """Render and save a grid of sample images overlaid with ground-truth boxes."""
    all_samples = splits["train"] + splits["val"] + splits["test"]
    if not all_samples:
        logger.warning("No samples available for visualization.")
        return None

    selected: list[AnnotatedSample] = []
    seen_paths: set[Path] = set()

    # Pick one representative image per class first
    for target_cid in range(len(CLASS_NAMES)):
        for sample in all_samples:
            if target_cid in sample.class_ids and sample.image_path not in seen_paths:
                selected.append(sample)
                seen_paths.add(sample.image_path)
                break
        if len(selected) >= max_samples:
            break

    for sample in all_samples:
        if len(selected) >= max_samples:
            break
        if sample.image_path not in seen_paths:
            selected.append(sample)
            seen_paths.add(sample.image_path)

    n = len(selected)
    cols = min(3, n)
    rows = math.ceil(n / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(5 * cols, 4.5 * rows))
    if hasattr(axes, "flat"):
        axes_list = list(axes.flat)
    else:
        axes_list = [axes]

    for ax in axes_list[n:]:
        ax.axis("off")

    for ax, sample in zip(axes_list, selected):
        with Image.open(sample.image_path) as img:
            rgb = img.convert("RGB")
            ax.imshow(rgb)

        for box in sample.boxes:
            bw = box.width * sample.width
            bh = box.height * sample.height
            x1 = (box.x_center * sample.width) - (bw / 2.0)
            y1 = (box.y_center * sample.height) - (bh / 2.0)
            color = VIS_COLORS[box.class_id % len(VIS_COLORS)]
            class_label = CLASS_NAMES[box.class_id]

            rect = patches.Rectangle(
                (x1, y1),
                bw,
                bh,
                linewidth=2,
                edgecolor=color,
                facecolor="none",
            )
            ax.add_patch(rect)
            ax.text(
                x1,
                max(y1 - 4, 8),
                class_label,
                color="white",
                fontsize=8,
                fontweight="bold",
                bbox={"facecolor": color, "alpha": 0.85, "pad": 1.5, "edgecolor": "none"},
            )

        ax.set_title(sample.image_path.name, fontsize=10)
        ax.axis("off")

    fig.suptitle("NEU-DET Ground-Truth Sample Annotations", fontsize=13, fontweight="bold")
    plt.tight_layout(rect=(0, 0, 1, 0.95))
    vis_path = output_dir / "sample_annotations.png"
    fig.savefig(vis_path, dpi=150)
    plt.close(fig)
    return vis_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for data preparation."""
    parser = argparse.ArgumentParser(
        description="Prepare NEU-DET dataset (Pascal VOC XML -> YOLOv8 format) with stratified splits."
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Path to NEU-DET source directory containing IMAGES/ and ANNOTATIONS/.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "datasets" / "processed",
        help="Output directory for processed YOLO dataset (default: datasets/processed).",
    )
    parser.add_argument(
        "--visualize",
        action="store_true",
        help="Save a visualization grid of sample ground-truth annotations.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible stratified splitting (default: 42).",
    )
    parser.add_argument(
        "--train-ratio",
        type=float,
        default=0.70,
        help="Fraction of dataset assigned to training split (default: 0.70).",
    )
    parser.add_argument(
        "--val-ratio",
        type=float,
        default=0.15,
        help="Fraction of dataset assigned to validation split (default: 0.15).",
    )
    parser.add_argument(
        "--test-ratio",
        type=float,
        default=0.15,
        help="Fraction of dataset assigned to test split (default: 0.15).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the NEU-DET data preparation pipeline."""
    args = parse_args(argv)
    setup_seed(args.seed)

    source_dir = resolve_path(args.source)
    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = (Path.cwd() / output_dir).resolve()

    try:
        logger.info("Scanning NEU-DET dataset in: %s", source_dir)
        samples, issues = collect_samples(source_dir)
        if not samples:
            logger.error("No valid image/annotation samples found in %s.", source_dir)
            return 1

        logger.info("Collected %d valid annotated images.", len(samples))
        if issues:
            logger.warning("Skipped items summary: %s", issues)

        splits = stratified_split(
            samples,
            train_ratio=args.train_ratio,
            val_ratio=args.val_ratio,
            test_ratio=args.test_ratio,
            seed=args.seed,
        )

        dataset_yaml = write_processed_dataset(splits, output_dir)
        logger.info("Processed YOLO dataset written to: %s", output_dir)
        logger.info("Created dataset.yaml at: %s", dataset_yaml)

        split_summary = {
            "Train Images": len(splits["train"]),
            "Val Images": len(splits["val"]),
            "Test Images": len(splits["test"]),
            "Total Images": sum(len(v) for v in splits.values()),
        }
        print("\n" + format_metrics_table(split_summary, title="Dataset Split Summary"))

        dist_stats = compute_distribution_stats(splits)
        print("\n" + format_metrics_table(dist_stats, title="Class Distribution Statistics"))

        if args.visualize:
            vis_path = visualize_samples(splits, output_dir)
            if vis_path is not None:
                logger.info("Saved sample annotation visualization to: %s", vis_path)

        return 0

    except (FileNotFoundError, ValueError) as exc:
        logger.error("Data preparation failed: %s", exc)
        return 1
    except Exception as exc:
        logger.exception("Unexpected error during data preparation: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
