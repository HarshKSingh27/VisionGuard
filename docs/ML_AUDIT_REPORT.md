# VisionGuard — ML Model & Pipeline Audit Report

**Audit Date:** 2026-11-26  
**Audited Artifacts:** `ml/runs/best.pt`, `ml/runs/evaluation/train/args.yaml`, `ml/runs/evaluation/train/results.csv`, `ml/runs/evaluation/evaluation/evaluation_report.json`, `ml/training_colab.ipynb`, `ml/data_preparation.py`, `ml/train.py`, `ml/evaluate.py`, `backend/app/services/ml_service.py`, `frontend/src/pages/HistoryPage.jsx`.

---

## 1. Existing Architecture & Baseline Configuration

- **Model:** Ultralytics `yolov8n` (`yolov8n.pt` pretrained COCO weights, `6.51 MB` checkpoint at `ml/runs/best.pt`).
- **Dataset:** NEU-DET (1,800 grayscale hot-rolled steel surface images, `200 × 200` px native resolution, Pascal VOC XML annotations, 6 defect classes):
  - `0: crazing`, `1: inclusion`, `2: patches`, `3: pitted_surface`, `4: rolled-in_scale`, `5: scratches`
- **Split:** 70% Train (`1,260`) / 15% Val (`270`) / 15% Test (`270`), stratified by dominant class per image (`seed=42`).
- **Training Hyperparameters (`args.yaml`):**
  - `epochs=100`, `batch=16`, `imgsz=640`, `optimizer=SGD`, `lr0=0.01`, `lrf=0.01`, `cos_lr=False`, `patience=20`, `amp=True`, `seed=42`.
  - Augmentations active during training: `mosaic=1.0`, `close_mosaic=10`, `scale=0.5`, `translate=0.1`, `fliplr=0.5`, `flipud=0.5`, `hsv_h=0.015`, `hsv_s=0.4`, `hsv_v=0.4`, `erasing=0.4` (Ultralytics default), `mixup=0.0`.
- **Backend Inference (`backend/app/services/ml_service.py`):**
  - Loads `ml/runs/best.pt` on startup (`model_loaded: True`, `model_version: "yolov8-neu-det-v1"`).
  - Class mapping in `MLService.CLASS_NAMES` matches `best.pt` `model.names` 1:1.

---

## 2. Observed Baseline Metrics

### Training & Validation (`ml/runs/evaluation/train/results.csv`)
- **Epochs completed:** 100/100 (early stopping `patience=20` did not trigger; best validation mAP@50 occurred at **Epoch 99**).
- **Best Val mAP@50 (Epoch 99):** `0.7698` (`76.98%`)
- **Best Val mAP@50–95 (Epoch 99):** `0.4585` (`45.85%`)
- **Final Epoch (100) Losses:** `train/box_loss=1.1804` vs `val/box_loss=1.4041`; `train/cls_loss=0.9723` vs `val/cls_loss=1.0527`.

### Held-Out Test Set (`ml/runs/evaluation/evaluation/evaluation_report.json`)
Evaluated on `270` test images (`conf=0.25`, `iou=0.45`, T4 GPU latency `9.7 ms/image`):

| Class | Precision | Recall | F1 Score | mAP@50 | mAP@50–95 |
|---|---:|---:|---:|---:|---:|
| **crazing** | 58.33% | 41.18% | 48.28% | **31.88%** | 14.30% |
| **inclusion** | 72.56% | 77.78% | 75.08% | 71.37% | 38.58% |
| **patches** | 80.92% | 85.48% | 83.14% | 83.08% | 55.56% |
| **pitted_surface** | 84.62% | 72.13% | 77.88% | 66.59% | 37.67% |
| **rolled-in_scale** | 50.54% | 52.81% | 51.65% | **34.93%** | 13.86% |
| **scratches** | 89.61% | 92.00% | 90.79% | 90.67% | 57.03% |
| **Overall** | **72.76%** | **70.23%** | **71.47%** | **63.09%** | **36.17%** |

### Local Smoke Inference Verification (`datasets/crazing_*.jpg` at `conf=0.25, iou=0.45`)
- `crazing_111.jpg`: 1 detection (`crazing` @ `0.2703`)
- `crazing_13.jpg`: 2 detections (`crazing` @ `0.3557`, `0.2634`)
- `crazing_135.jpg`: 2 detections (`crazing` @ `0.6602`, `0.2715`)
- `crazing_138.jpg`: **0 detections** (false negative — missed defect)
- `crazing_139.jpg`: 2 detections (`crazing` @ `0.4435`, `0.4215`)

---

## 3. Root Causes of the Validation vs. Test Generalization Gap (`76.98%` vs. `63.09%`)

1. **Evaluation Confidence/IoU Mismatch (Major Methodological Factor):**
   - Ultralytics computes validation `mAP@50` during training (`results.csv`) at **`conf=0.001`** and **`iou=0.6`/`0.7`**, integrating the full Precision–Recall curve.
   - `ml/training_colab.ipynb` (Section 6) and `ml/evaluate.py` called `model.val(split="test", conf=0.25, iou=0.45)`. Passing `conf=0.25` **truncates the PR curve at 0.25**, discarding all true positives with `0.001 <= conf < 0.25`. Because `crazing` and `rolled-in_scale` frequently score in the `0.10–0.27` range (as confirmed on `crazing_111.jpg` and `crazing_138.jpg`), truncating at `conf=0.25` artificially depresses test mAP@50 and creates an apples-to-oranges comparison against validation mAP@50.
2. **Destructive Default Augmentation (`erasing: 0.4`):**
   - `args.yaml` shows Ultralytics' default `erasing=0.4` was active. Random Erasing blacks out up to 40% of image regions, which on `200×200` grayscale steel images can obliterate fine `crazing` cracks and diffuse `rolled-in_scale` textures while leaving ground-truth boxes intact (noisy labels).
3. **Color-Space Augmentations on Grayscale Data (`hsv_h=0.015`, `hsv_s=0.4`):**
   - NEU-DET images are single-channel grayscale (`R=G=B`). Hue/saturation jitter has no meaningful effect, whereas contrast/brightness (`hsv_v`) and subtle blur/noise are what vary on steel strips.
4. **Aggressive `scale=0.5` + `mosaic=1.0` on Low-Resolution (`200×200`) Inputs:**
   - Upscaling `200×200` to `640×640` and then applying `mosaic=1.0` + `scale=0.5` downsamples small defect regions, blurring hairline `crazing` and `rolled-in_scale` features.
5. **Under-Parameterized Backbone (`yolov8n`) & Unconverged Schedule:**
   - `yolov8n` (`3.0M` params) lacks multi-scale texture capacity for low-contrast `crazing` and `rolled-in_scale` compared to `yolov8s` (`11.2M` params).
   - `cos_lr=False` with `epochs=100` was still improving at Epoch 99.
6. **Dataset Split & Duplicate Risk:**
   - `ml/data_preparation.py` and `ml/training_colab.ipynb` stratify by a single dominant class per image and check filename stems, but do **not** run perceptual-hash (`dhash`) duplicate/near-duplicate detection across splits or inspect suspiciously tiny/oversized bounding boxes.

---

## 4. Backend & Frontend Audit Findings

1. **`backend/app/services/ml_service.py`:**
   - **Double image I/O:** `cv2.imread(str(source_path))` loads the image, then `self.model.predict(source=str(source_path), ...)` reads it from disk a second time. Passing the in-memory `image` avoids redundant disk I/O.
   - **Missing timing breakdown:** `predict()` does not measure or return `preprocess_ms`, `inference_ms`, `postprocess_ms`, or `total_ms`.
   - **Unclamped output coordinates:** `_draw_detection` clamps coordinates to image bounds, while returned `detections` emit raw `xyxy` floats. Clamping returned coordinates to `[0, width]` and `[0, height]` guarantees valid bounds.
   - **Configurable `max_det` & `agnostic_nms`:** `max_det` and `agnostic_nms` are not explicitly passed to `model.predict()`.
2. **`frontend/src/pages/HistoryPage.jsx`:**
   - `DEFECT_CLASSES` dropdown uses generic placeholder names (`scratch`, `dent`, `crack`, `corrosion`, etc.) instead of the 6 NEU-DET classes (`crazing`, `inclusion`, `patches`, `pitted_surface`, `rolled-in_scale`, `scratches`).

---

## 5. Recommended Controlled Optimization Plan

1. **Data Quality & Leakage Verification (Notebook + Prep):**
   - Add perceptual-hash (`dhash`) near-duplicate detection across `train`/`val`/`test` splits.
   - Audit bounding box area ratios, aspect ratios, multi-class images, and visualize suspicious boxes alongside per-class ground-truth samples.
   - Ensure `val` and `test` mAP@50 are **always** computed with standard `conf=0.001, iou=0.6` (apples-to-apples), while keeping `conf` calibration separate on `val` (`0.10` to `0.50`).
2. **Controlled Training Experiments on Colab T4 GPU (using `val` split only for selection):**
   - **Baseline (`Exp 0`):** Existing `yolov8n` (`ml/runs/best.pt`) re-evaluated cleanly on `val` at `conf=0.001` for fair baseline comparison.
   - **Experiment 1 (`yolov8n` + Clean Industrial Augmentations):** `erasing=0.0`, `hsv_h=0.0`, `hsv_s=0.0`, `hsv_v=0.3`, `mosaic=0.5`, `close_mosaic=20`, `scale=0.3`, `cos_lr=True`, `epochs=120`.
   - **Experiment 2 (`yolov8s` + Clean Industrial Augmentations):** `yolov8s.pt`, `imgsz=640`, `batch=16`, `erasing=0.0`, `hsv_h=0.0`, `hsv_s=0.0`, `hsv_v=0.3`, `mosaic=0.5`, `close_mosaic=20`, `scale=0.3`, `cos_lr=True`, `epochs=120`, `patience=25`.
   - **Experiment 3 (`yolov8s` + Higher Resolution `imgsz=800` or Tuned `AdamW`):** `yolov8s.pt`, `imgsz=800` (if T4 VRAM allows with `batch=8` or `16`), `optimizer=AdamW`, `lr0=0.001`, `weight_decay=0.0005`, `cos_lr=True`, `erasing=0.0`.
3. **Confidence Threshold Calibration (on `val` split):**
   - Sweep `conf` across `[0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50]` on the best `val` model to pick the optimal F1/Precision-Recall operating point.
4. **Single Final Evaluation on Held-Out `test` Set:**
   - Evaluate only the winning model once on `test`, and export `best_optimized.pt` + full plots & JSON comparison.
