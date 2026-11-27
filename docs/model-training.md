# Model Selection & Training Guide

## 1. Model Selection Rationale

VisionGuard uses **YOLOv8n (Nano)** from the Ultralytics YOLOv8 family as its primary surface defect detector.

### Candidate Comparison

| Architecture | Paradigm | Params | Speed (CPU/GPU) | Localization Quality | Suitability for VisionGuard |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **YOLOv8n (Chosen)** | Single-stage, anchor-free | ~3.2M | Very Fast | High (decoupled head + DFL) | Ideal balance of accuracy, low memory footprint, and CPU/free-tier deployability |
| **YOLOv8s / YOLOv8m** | Single-stage, anchor-free | ~11.2M / ~25.9M | Moderate | Slightly higher on complex scenes | Slower CPU inference and larger container/memory footprint |
| **Faster R-CNN (ResNet50)** | Two-stage (RPN + RoI) | ~41M | Slow | High | Excessive inference latency and RAM overhead for lightweight web APIs |
| **ResNet / EfficientNet** | Image classification only | ~11M–25M | Fast | None (no bounding boxes) | Cannot localize multiple defects or measure defect area/counts per image |

### Why YOLOv8n Fits NEU-DET

- **Anchor-Free Decoupled Head:** Eliminates brittle hand-tuned anchor ratios—crucial for NEU-DET where defects span extreme aspect ratios (long thin `scratches` vs square `patches`).
- **Distribution Focal Loss (DFL) + CIoU:** Produces sharper bounding-box regression on blurry defect boundaries such as `rolled-in_scale`.
- **Deployment Efficiency:** A ~6 MB `.pt` checkpoint loads rapidly into FastAPI memory and fits comfortably inside standard cloud RAM limits (512 MB–2 GB).

---

## 2. Transfer Learning Strategy

Training an object detector from random initialization on only 1,260 training images (70% of 1,800) risks severe overfitting and unstable gradients. Instead, VisionGuard applies **transfer learning** from **COCO-pretrained `yolov8n.pt` weights**:

- **Early Backbone Layers:** Already encode universal low-level visual primitives—edges, gradients, corners, and fine surface textures—that transfer directly from natural RGB images to grayscale steel surfaces.
- **Fine-Tuning Approach:** Because steel surface textures differ significantly from COCO natural scenes (people, vehicles, animals), VisionGuard performs **full-network fine-tuning** with a cosine learning rate schedule and warmup rather than freezing the entire backbone.
- **Classification Head Replacement:** Ultralytics automatically replaces the 80-class COCO classification branch with a fresh 6-class NEU-DET head (`crazing`, `inclusion`, `patches`, `pitted_surface`, `rolled-in_scale`, `scratches`).

---

## 3. Training Procedure

### Step 1: Prepare Processed Dataset

Convert raw Pascal VOC `.xml` annotations into YOLO `.txt` files and split into `train` / `val` / `test` under `datasets/processed/`.

### Step 2: Create `ml/configs/neu_det.yaml`

```yaml
path: ../datasets/processed
train: images/train
val: images/val
test: images/test

nc: 6
names:
  0: crazing
  1: inclusion
  2: patches
  3: pitted_surface
  4: rolled-in_scale
  5: scratches
```

### Step 3: Launch Training

#### CLI Command

```bash
yolo detect train \
  data=ml/configs/neu_det.yaml \
  model=yolov8n.pt \
  epochs=100 \
  imgsz=640 \
  batch=16 \
  patience=20 \
  optimizer=AdamW \
  lr0=0.001 \
  lrf=0.01 \
  weight_decay=0.0005 \
  hsv_h=0.0 \
  hsv_s=0.0 \
  hsv_v=0.3 \
  fliplr=0.5 \
  flipud=0.5 \
  close_mosaic=10 \
  seed=42 \
  project=runs/detect \
  name=visionguard_yolov8n
```

#### Python API Alternative (`ml/scripts/train.py`)

```python
from ultralytics import YOLO

model = YOLO("yolov8n.pt")
results = model.train(
    data="ml/configs/neu_det.yaml",
    epochs=100,
    imgsz=640,
    batch=16,
    patience=20,
    optimizer="AdamW",
    lr0=0.001,
    lrf=0.01,
    hsv_h=0.0,
    hsv_s=0.0,
    hsv_v=0.3,
    fliplr=0.5,
    flipud=0.5,
    close_mosaic=10,
    seed=42,
)
```

### Step 4: Evaluate on Hold-Out Test Set & Save Weights

```bash
yolo detect val \
  model=runs/detect/visionguard_yolov8n/weights/best.pt \
  data=ml/configs/neu_det.yaml \
  split=test

# Copy the best checkpoint for FastAPI serving
cp runs/detect/visionguard_yolov8n/weights/best.pt ml/weights/best.pt
```

---

## 4. Hyperparameter Reference

| Parameter | Value | Rationale |
| :--- | :--- | :--- |
| `model` | `yolov8n.pt` | Lightweight COCO-pretrained starting checkpoint |
| `epochs` | `100` | Sufficient convergence horizon with early stopping protection |
| `patience` | `20` | Stops training automatically if validation fitness plateaus for 20 epochs |
| `imgsz` | `640` | Upsamples 200×200 inputs so FPN preserves small/thin `crazing` and `scratches` |
| `batch` | `16` | Balanced gradient stability vs GPU VRAM (~3–4 GB on T4) |
| `optimizer` | `AdamW` | Reliable convergence on smaller fine-tuning datasets (~1.2k images) |
| `lr0` / `lrf` | `0.001` / `0.01` | Conservative initial LR decaying smoothly via cosine annealing |
| `hsv_h` / `hsv_s` | `0.0` / `0.0` | Disables hue/saturation jitter since NEU-DET strips are grayscale |
| `fliplr` / `flipud` | `0.5` / `0.5` | Exploits rotational/mirror symmetry of steel strip surfaces |
| `close_mosaic` | `10` | Disables mosaic in final 10 epochs so boxes align on clean full-frame scale |
| `seed` | `42` | Reproducible split shuffling and data loader order |

---

## 5. Hardware Requirements

| Environment | Minimum Spec | Recommended Spec | Estimated Training Time (100 Epochs) |
| :--- | :--- | :--- | :--- |
| **Cloud GPU (Colab / Kaggle)** | NVIDIA T4 (16 GB VRAM) | T4 / L4 / A100 GPU | ~10 – 20 minutes |
| **Local Workstation GPU** | NVIDIA GTX 1650 (4 GB VRAM, `batch=8`) | RTX 3060+ (8–12 GB VRAM) | ~10 – 25 minutes |
| **CPU Only** | 8+ vCPU, 16 GB RAM | *Not recommended for training* | ~4 – 8+ hours (inference on CPU is ~40–150 ms/img) |

---

## 6. Google Colab Training Instructions

If you do not have a local CUDA GPU, train on Google Colab's free T4 GPU:

1. **Open Google Colab** and set **Runtime -> Change runtime type -> T4 GPU**.
2. **Verify GPU availability:**
   ```python
   !nvidia-smi
   ```
3. **Install Ultralytics:**
   ```python
   %pip install -q ultralytics roboflow kaggle
   ```
4. **Mount Google Drive** (to persist checkpoints if the Colab session disconnects):
   ```python
   from google.colab import drive
   drive.mount('/content/drive')
   ```
5. **Upload or download NEU-DET**, run your XML-to-YOLO conversion and split script, and verify `neu_det.yaml` paths point to `/content/datasets/processed`.
6. **Run training**, saving outputs directly to Drive (`project=/content/drive/MyDrive/visionguard_runs`):
   ```python
   from ultralytics import YOLO
   model = YOLO("yolov8n.pt")
   model.train(
       data="/content/neu_det.yaml",
       epochs=100,
       imgsz=640,
       batch=16,
       patience=20,
       optimizer="AdamW",
       lr0=0.001,
       project="/content/drive/MyDrive/visionguard_runs",
       name="yolov8n_neu_det",
   )
   ```
7. **Inspect training curves** (`results.png`, `confusion_matrix.png`, `PR_curve.png`, `val_batch0_pred.jpg`) in Drive.
8. **Download `best.pt`** from `visionguard_runs/yolov8n_neu_det/weights/best.pt` and place it in `ml/weights/best.pt`.

---

## 7. Expected Metrics (Tracking Status)

> **Status: Pending** — Training has not yet been executed in this repository. Actual metrics from the hold-out test split (`180` images) will be recorded below once training completes.

### Evaluation Metrics Table

| Metric | Scope | Status | Notes |
| :--- | :--- | :---: | :--- |
| **mAP@50** | All 6 classes (Test Split) | `Pending` | Primary object detection accuracy metric at IoU = 0.50 |
| **mAP@50-95** | All 6 classes (Test Split) | `Pending` | Strict localization metric averaged over IoU `0.50:0.95:0.05` |
| **Precision (Macro)** | All 6 classes | `Pending` | Ratio of true defect detections to all predicted boxes |
| **Recall (Macro)** | All 6 classes | `Pending` | Ratio of true defects caught to all ground-truth defects |
| **F1 Score** | All 6 classes | `Pending` | Harmonic mean of Precision and Recall at optimal confidence |
| **Inference Latency (CPU)** | Per 640×640 frame | `Pending` | Measured in milliseconds inside FastAPI service |

### Per-Class Tracking Breakdown

| Class | Precision | Recall | mAP@50 | mAP@50-95 | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `crazing` | — | — | — | — | `Pending` |
| `inclusion` | — | — | — | — | `Pending` |
| `patches` | — | — | — | — | `Pending` |
| `pitted_surface` | — | — | — | — | `Pending` |
| `rolled-in_scale` | — | — | — | — | `Pending` |
| `scratches` | — | — | — | — | `Pending` |
