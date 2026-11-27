import logging
import os
import time
from pathlib import Path
from typing import Any

try:
    import cv2
except ImportError:  # pragma: no cover - verified in runtime image
    cv2 = None  # type: ignore[assignment]

from app.core.config import settings
from app.core.exceptions import FileProcessingError, ModelNotLoadedError

logger = logging.getLogger(__name__)


class MLService:
    """Service managing YOLO model lifecycle, inference, and bounding-box rendering."""

    CLASS_NAMES: list[str] = [
        "crazing",
        "inclusion",
        "patches",
        "pitted_surface",
        "rolled-in_scale",
        "scratches",
    ]

    CLASS_COLORS: dict[str, tuple[int, int, int]] = {
        "crazing": (246, 130, 59),         # Blue (BGR)
        "inclusion": (68, 68, 239),        # Red (BGR)
        "patches": (11, 158, 245),         # Amber (BGR)
        "pitted_surface": (129, 185, 16),  # Emerald (BGR)
        "rolled-in_scale": (247, 85, 168), # Purple (BGR)
        "scratches": (153, 72, 236),       # Pink (BGR)
    }
    DEFAULT_COLOR: tuple[int, int, int] = (235, 206, 135)

    def __init__(
        self,
        weights_path: str | None = None,
        annotated_dir: str | None = None,
    ) -> None:
        self.weights_path = str(weights_path or settings.MODEL_WEIGHTS_PATH)
        self.annotated_dir = str(annotated_dir or settings.ANNOTATED_DIR)
        self.model: Any = None
        self.is_loaded: bool = False
        self.model_version: str = "yolov8-neu-det-v1"
        self.load_error: str | None = None
        self._load_model()

    def _load_model(self) -> None:
        """Load YOLO weights if present; otherwise degrade gracefully."""
        weights_file = Path(self.weights_path).resolve()
        logger.info("Resolving YOLO model weights at: %s", weights_file)
        if not weights_file.is_file():
            self.is_loaded = False
            self.load_error = (
                f"Model weights file not found at resolved path '{weights_file}' "
                f"(configured: '{self.weights_path}')"
            )
            logger.warning(self.load_error)
            return

        try:
            from ultralytics import YOLO

            self.model = YOLO(str(weights_file))
            self.weights_path = str(weights_file)
            self.is_loaded = True
            self.load_error = None
            logger.info(
                "Successfully loaded YOLO model from %s (classes=%s)",
                weights_file,
                getattr(self.model, "names", self.CLASS_NAMES),
            )
        except Exception as exc:
            self.model = None
            self.is_loaded = False
            self.load_error = f"Failed to load model weights from '{weights_file}': {exc}"
            logger.exception("Error loading YOLO model from %s", weights_file)

    def _resolve_class_name(self, class_idx: int) -> str:
        """Resolve integer class index to a human-readable defect class name."""
        model_names = getattr(self.model, "names", None)
        if isinstance(model_names, dict) and class_idx in model_names:
            return str(model_names[class_idx])
        if isinstance(model_names, list) and 0 <= class_idx < len(model_names):
            return str(model_names[class_idx])
        if 0 <= class_idx < len(self.CLASS_NAMES):
            return self.CLASS_NAMES[class_idx]
        return f"class_{class_idx}"

    def _draw_detection(
        self,
        image: Any,
        class_name: str,
        confidence: float,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
    ) -> None:
        """Draw a colored bounding box onto the BGR image in place (no label)."""
        height, width = image.shape[:2]
        ix1 = max(0, min(width - 1, int(round(x1))))
        iy1 = max(0, min(height - 1, int(round(y1))))
        ix2 = max(0, min(width - 1, int(round(x2))))
        iy2 = max(0, min(height - 1, int(round(y2))))

        color = self.CLASS_COLORS.get(class_name, self.DEFAULT_COLOR)
        thickness = max(2, round(min(height, width) * 0.004))
        cv2.rectangle(image, (ix1, iy1), (ix2, iy2), color, thickness)

    def _draw_labels(
        self,
        image: Any,
        detections: list[dict[str, Any]],
    ) -> list[tuple[int, int, int, int]]:
        """Draw collision-avoidant, unclipped labels for all detections on the image."""
        height, width = image.shape[:2]
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = max(0.45, min(0.85, min(height, width) / 800.0))
        thickness = max(2, round(min(height, width) * 0.004))
        text_thickness = max(1, thickness - 1)
        pad_y = 6
        pad_x = 4
        gap = 2  # minimum vertical gap between label banners

        placed: list[tuple[int, int, int, int]] = []  # (lx1, ly1, lx2, ly2)

        for det in detections:
            class_name = det["class_name"]
            confidence = det["confidence"]
            color = self.CLASS_COLORS.get(class_name, self.DEFAULT_COLOR)

            label = f"{class_name} {confidence:.2f}"
            (text_w, text_h), baseline = cv2.getTextSize(
                label, font, font_scale, text_thickness
            )

            ix1 = max(0, min(width - 1, int(round(det["x1"]))))
            iy1 = max(0, min(height - 1, int(round(det["y1"]))))

            label_h = min(height - 1, text_h + baseline + pad_y)
            label_w = min(width - 1, text_w + pad_x * 2)

            # Preferred position: above the box top edge, shifted left if near right edge
            lx1 = max(0, min(ix1, width - 1 - label_w))
            lr = min(width - 1, lx1 + label_w)

            lt = iy1 - label_h
            lb = iy1
            if lt < 0:
                lt = iy1
                lb = min(height - 1, iy1 + label_h)

            # Collision avoidance: shift label down if it overlaps any placed label
            for _ in range(len(placed) + 1):
                collides = False
                for px1, py1, px2, py2 in placed:
                    ox = max(0, min(lr, px2) - max(lx1, px1))
                    oy = max(0, min(lb, py2) - max(lt, py1))
                    if ox > 0 and oy > 0:
                        next_lt = py2 + gap
                        next_lb = next_lt + label_h
                        if next_lb < height:
                            lt = next_lt
                            lb = next_lb
                        else:
                            # Fallback: place above the conflicting label if space exists
                            alt_lt = max(0, py1 - gap - label_h)
                            lt = alt_lt
                            lb = min(height - 1, alt_lt + label_h)
                            break
                        collides = True
                        break
                if not collides:
                    break

            placed.append((lx1, lt, lr, lb))

            cv2.rectangle(image, (lx1, lt), (lr, lb), color, cv2.FILLED)
            text_y = max(text_h + 2, lb - baseline - 2)
            cv2.putText(
                image,
                label,
                (lx1 + pad_x, text_y),
                font,
                font_scale,
                (255, 255, 255),
                text_thickness,
                cv2.LINE_AA,
            )

        return placed

    def predict(
        self,
        image_path: str,
        confidence_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        max_det: int = 100,
        agnostic_nms: bool = True,
    ) -> dict[str, Any]:
        """Run defect detection on an image and save an annotated output image."""
        if not self.is_loaded or self.model is None:
            raise ModelNotLoadedError(
                self.load_error or "ML model weights are not loaded"
            )
        if cv2 is None:
            raise FileProcessingError(
                "OpenCV is not available in this runtime environment",
                status_code=500,
            )

        t_total_start = time.perf_counter()
        t_pre_start = time.perf_counter()

        source_path = Path(image_path)
        image = cv2.imread(str(source_path))
        if image is None:
            raise FileProcessingError(f"Unable to read image file '{image_path}'")

        height, width = image.shape[:2]
        preprocess_ms = (time.perf_counter() - t_pre_start) * 1000.0

        t_inf_start = time.perf_counter()
        results = self.model.predict(
            source=image,
            conf=confidence_threshold,
            iou=iou_threshold,
            max_det=max_det,
            agnostic_nms=agnostic_nms,
            verbose=False,
        )
        inference_ms = (time.perf_counter() - t_inf_start) * 1000.0

        t_post_start = time.perf_counter()
        detections: list[dict[str, Any]] = []
        annotated_image = image.copy()

        if results and getattr(results[0], "boxes", None) is not None:
            boxes = results[0].boxes
            for box in boxes:
                coords = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                cls_idx = int(box.cls[0])
                class_name = self._resolve_class_name(cls_idx)
                x1 = round(max(0.0, min(float(width), float(coords[0]))), 2)
                y1 = round(max(0.0, min(float(height), float(coords[1]))), 2)
                x2 = round(max(0.0, min(float(width), float(coords[2]))), 2)
                y2 = round(max(0.0, min(float(height), float(coords[3]))), 2)
                if x2 <= x1 or y2 <= y1:
                    continue
                detections.append(
                    {
                        "class_name": class_name,
                        "confidence": round(conf, 4),
                        "x1": x1,
                        "y1": y1,
                        "x2": x2,
                        "y2": y2,
                    }
                )
                self._draw_detection(
                    annotated_image, class_name, conf, x1, y1, x2, y2
                )

            if detections:
                self._draw_labels(annotated_image, detections)

        os.makedirs(self.annotated_dir, exist_ok=True)
        annotated_path = Path(self.annotated_dir) / f"{source_path.stem}_annotated.jpg"
        saved = cv2.imwrite(str(annotated_path), annotated_image)
        if not saved:
            raise FileProcessingError("Failed to write annotated output image")

        postprocess_ms = (time.perf_counter() - t_post_start) * 1000.0
        total_ms = (time.perf_counter() - t_total_start) * 1000.0

        return {
            "detections": detections,
            "annotated_image_path": annotated_path.as_posix(),
            "model_version": self.model_version,
            "image_width": width,
            "image_height": height,
            "timing": {
                "preprocess_ms": round(preprocess_ms, 2),
                "inference_ms": round(inference_ms, 2),
                "postprocess_ms": round(postprocess_ms, 2),
                "total_ms": round(total_ms, 2),
            },
        }

    def get_model_info(self) -> dict[str, Any]:
        """Return current model availability, configuration, and supported classes."""
        return {
            "is_loaded": self.is_loaded,
            "model_name": "YOLOv8n",
            "model_version": self.model_version,
            "weights_file": Path(self.weights_path).name,
            "class_names": list(self.CLASS_NAMES),
            "default_confidence_threshold": settings.MODEL_CONFIDENCE_THRESHOLD,
            "default_iou_threshold": settings.MODEL_IOU_THRESHOLD,
            "load_error": self.load_error,
        }
