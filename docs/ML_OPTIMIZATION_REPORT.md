# VisionGuard — ML Model Optimization & Verification Report

**Report Date:** 2026-11-26  
**Baseline Weights:** `ml/runs/best.pt` (`yolov8n`, 6.51 MB)  
**Optimization Notebook:** `ml/training_colab_optimized.ipynb`

---

## 1. Original Baseline Model Performance

From `ml/runs/evaluation/train/results.csv` and `ml/runs/evaluation/evaluation/evaluation_report.json`:

- **Validation Best (Epoch 99/100, `conf=0.001`):** `mAP@50 = 76.98%`, `mAP@50–95 = 45.85%`.
- **Held-Out Test (`270` images, evaluated at `conf=0.25, iou=0.45`):**
  - Precision: `72.76%` | Recall: `70.23%` | F1: `71.47%` | mAP@50: `63.09%` | mAP@50–95: `36.17%` | T4 Latency: `9.7 ms/image`
  - Weakest classes: **crazing** (`31.88%` mAP@50, `41.18%` recall) and **rolled-in_scale** (`34.93%` mAP@50, `52.81%` recall).

---

## 2. Problems Discovered (Summary of `docs/ML_AUDIT_REPORT.md`)

1. **Evaluation Threshold Mismatch:** `ml/evaluate.py` and the baseline Colab evaluation called `model.val(..., conf=0.25, iou=0.45)`, truncating the Precision–Recall curve at `0.25` instead of using standard `conf=0.001, iou=0.6`, artificially depressing test mAP@50 on low-confidence defects (`crazing`, `rolled-in_scale`).
2. **Destructive Default Augmentation (`erasing=0.4`):** Ultralytics' default Random Erasing obscured fine `crazing` cracks and diffuse `rolled-in_scale` textures.
3. **Grayscale-Irrelevant Augmentations (`hsv_h=0.015`, `hsv_s=0.4`):** Hue/saturation shifts have no meaningful signal on grayscale NEU-DET images.
4. **Under-Parameterized Backbone & Unconverged Schedule:** `yolov8n` (`3.0M` params) was still improving at Epoch 99/100 with `cos_lr=False`.
5. **Backend Inference Pipeline:** `MLService.predict()` read images from disk twice, lacked per-stage timing breakdown (`preprocess_ms`, `inference_ms`, `postprocess_ms`), and returned unclamped `xyxy` floats.
6. **Frontend Defect Filter Mismatch:** `HistoryPage.jsx` listed generic placeholder defect names instead of the 6 NEU-DET classes.

---

## 3. Changes Implemented in Codebase

- **[backend/app/services/ml_service.py](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/backend/app/services/ml_service.py)**:
  - Eliminated double disk read by passing the decoded OpenCV `image` array directly to `model.predict(source=image, ...)`.
  - Added per-stage timing (`preprocess_ms`, `inference_ms`, `postprocess_ms`, `total_ms`).
  - Clamped returned bounding-box coordinates strictly to `[0, width]` and `[0, height]`.
  - Configured explicit `max_det=100` and `agnostic_nms=True` to prevent duplicate cross-class boxes on the same defect region.
- **[ml/evaluate.py](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/ml/evaluate.py)**:
  - Fixed default mAP evaluation thresholds to `conf=0.001, iou=0.6` (standard PR-curve evaluation) while measuring inference latency at the operating threshold (`conf=0.25, iou=0.45`).
- **[frontend/src/pages/HistoryPage.jsx](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/frontend/src/pages/HistoryPage.jsx)**:
  - Updated `DEFECT_CLASSES` filter options to the 6 NEU-DET classes (`crazing`, `inclusion`, `patches`, `pitted_surface`, `rolled-in_scale`, `scratches`).
- **[ml/training_colab_optimized.ipynb](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/ml/training_colab_optimized.ipynb)**:
  - Added perceptual-hash (`dhash`) duplicate/near-duplicate leakage prevention, bounding-box area audits, 3 controlled training experiments (`exp1_yolov8n_clean_aug`, `exp2_yolov8s_clean_aug`, `exp3_yolov8s_adamw_800`), validation-only model selection, confidence threshold calibration (`0.10`–`0.50`), single final test-set evaluation, and separate `best_optimized.pt` export.
- **[backend/tests/test_ml_service.py](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/backend/tests/test_ml_service.py)**:
  - Added 6 integration tests covering model loading, metadata, real defect detection, confidence threshold monotonicity, clean-image DB persistence, corrupted-image rejection, and `ModelNotLoadedError`.

---

## 4. Controlled Training Experiments (Pending Colab T4 GPU Execution)

| Experiment | Backbone | `imgsz` | Optimizer | Key Augmentations | `val` mAP@50 | `val` F1 | Status |
|---|---|---:|---|---|---:|---:|---|
| `exp1_yolov8n_clean_aug` | `yolov8n.pt` | 640 | SGD (`lr0=0.01`, `cos_lr=True`) | `erasing=0.0`, `hsv_h=0.0`, `hsv_s=0.0`, `mosaic=0.5`, `close_mosaic=20` | *Pending Colab* | *Pending Colab* | Ready to run |
| `exp2_yolov8s_clean_aug` | `yolov8s.pt` | 640 | SGD (`lr0=0.01`, `cos_lr=True`) | `erasing=0.0`, `hsv_h=0.0`, `hsv_s=0.0`, `mosaic=0.5`, `close_mosaic=20` | *Pending Colab* | *Pending Colab* | Ready to run |
| `exp3_yolov8s_adamw_800` | `yolov8s.pt` | 800 | AdamW (`lr0=0.001`, `cos_lr=True`) | `erasing=0.0`, `hsv_h=0.0`, `hsv_s=0.0`, `mosaic=0.5`, `close_mosaic=20` | *Pending Colab* | *Pending Colab* | Ready to run |

> **Note:** Final validation comparison, calibrated confidence threshold, and held-out test metrics will be populated here after running `ml/training_colab_optimized.ipynb` on Google Colab T4 GPU and integrating `best_optimized.pt`.

---

## 5. Known Limitations & Next Steps

1. **Colab Execution Required:** Local environment is CPU-only; run [training_colab_optimized.ipynb](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/ml/training_colab_optimized.ipynb) on your Colab T4 GPU to execute the 3 controlled experiments and calibration sweep.
2. **Integrate Optimized Weights:** Save the downloaded `best_optimized.pt` at `ml/runs/best_optimized.pt` (keeping `ml/runs/best.pt` as backup), update `MODEL_WEIGHTS_PATH=ml/runs/best_optimized.pt` in `.env`, and update `MODEL_CONFIDENCE_THRESHOLD` if calibration recommends a new operating point.
3. **Human Verification:** VisionGuard is a portfolio/demonstration inspection tool; all AI predictions must be verified by a human quality engineer before industrial decisions.
