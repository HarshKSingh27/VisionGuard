# VisionGuard ML Pipeline

End-to-end YOLOv8 training, validation, evaluation, and inference pipeline for automated **steel surface defect detection** on the **NEU-DET** dataset.

---

## Directory Structure

```text
ml/
├── __init__.py
├── configs/
│   └── training_config.yaml   # Model, dataset, training, eval, and inference hyperparameters
├── notebooks/
│   └── training_colab.ipynb   # Google Colab GPU training & evaluation notebook
├── data_preparation.py        # Pascal VOC XML -> YOLO converter with stratified 70/15/15 split
├── train.py                   # YOLOv8 training entrypoint with CLI overrides
├── validate.py                # Split validation (mAP50, mAP50-95, precision, recall)
├── evaluate.py                # Comprehensive evaluation (F1, confusion matrix, FPS/latency, JSON)
├── predict.py                 # Inference + OpenCV bounding-box visualization
├── utils.py                   # Shared YAML, seeding, device detection, plotting, and formatting
└── README.md
```

---

## Prerequisites

Python 3.10+ is recommended. Install core ML dependencies:

```bash
pip install ultralytics torch torchvision opencv-python pyyaml matplotlib numpy pillow scikit-learn
```

For GPU acceleration, install the CUDA-enabled PyTorch build matching your system driver from [pytorch.org](https://pytorch.org/get-started/locally/).

---

## 1. Dataset Preparation

Download the NEU-DET dataset (see [datasets/README.md](../datasets/README.md)) so that `IMAGES/` and `ANNOTATIONS/` reside inside a raw folder (for example `datasets/raw/NEU-DET`).

Convert Pascal VOC XML annotations to normalized YOLO labels and split into stratified `train` (70%), `val` (15%), and `test` (15%) sets:

```bash
python ml/data_preparation.py \
  --source datasets/raw/NEU-DET \
  --output datasets/processed \
  --seed 42 \
  --visualize
```

### Outputs
- `datasets/processed/images/{train,val,test}/`
- `datasets/processed/labels/{train,val,test}/`
- `datasets/processed/dataset.yaml`
- `datasets/processed/sample_annotations.png` (when `--visualize` is passed)

Corrupt images, malformed XML files, missing image/annotation pairs, and out-of-bounds or non-positive bounding boxes are skipped with warnings.

---

## 2. Training

### Local Training

Default parameters are loaded from `ml/configs/training_config.yaml` (`yolov8n.pt`, 100 epochs, batch size 16, `imgsz` 640, `lr` 0.01, `patience` 20, `seed` 42):

```bash
python ml/train.py --config ml/configs/training_config.yaml
```

Override hyperparameters from the CLI as needed:

```bash
python ml/train.py \
  --config ml/configs/training_config.yaml \
  --epochs 120 \
  --batch-size 32 \
  --imgsz 640 \
  --lr 0.01 \
  --device 0 \
  --weights yolov8n.pt
```

Resume an interrupted run:

```bash
python ml/train.py --resume ml/runs/train/weights/last.pt
```

Training artifacts, checkpoints (`best.pt`, `last.pt`), and `training_curves.png` are saved under `ml/runs/`.

### Google Colab Training

Open [`ml/notebooks/training_colab.ipynb`](notebooks/training_colab.ipynb) in Google Colab and select a GPU runtime (`Runtime -> Change runtime type -> T4 GPU`). The notebook guides you through:
1. Installing `ultralytics` and dependencies
2. Mounting Google Drive for persistent dataset/checkpoint storage
3. Cloning the repository and running `ml/data_preparation.py`
4. Training YOLOv8 on GPU
5. Evaluating on the test set and downloading `best.pt`

---

## 3. Validation

Run validation on either `val` or `test` split:

```bash
python ml/validate.py \
  --weights ml/runs/train/weights/best.pt \
  --data datasets/processed/dataset.yaml \
  --split val \
  --conf 0.25 \
  --iou 0.45
```

Prints overall and per-class Precision, Recall, `mAP@0.50`, and `mAP@0.50:0.95`, and saves `ml/runs/val/validation_val.json`.

---

## 4. Comprehensive Evaluation

Evaluate the final model on the held-out `test` set to generate per-class F1 scores, confusion matrix plot, per-class bar chart, inference latency/FPS benchmark, and JSON report:

```bash
python ml/evaluate.py \
  --weights ml/runs/train/weights/best.pt \
  --data datasets/processed/dataset.yaml \
  --split test \
  --conf 0.25 \
  --iou 0.45 \
  --output ml/runs/evaluation
```

### Generated Artifacts
- `ml/runs/evaluation/evaluation_report.json`
- `ml/runs/evaluation/confusion_matrix.png`
- `ml/runs/evaluation/per_class_metrics.png`

---

## 5. Inference

Run defect detection on a single image or a directory of images:

```bash
python ml/predict.py \
  --source datasets/processed/images/test \
  --weights ml/runs/train/weights/best.pt \
  --conf 0.25 \
  --iou 0.45 \
  --output ml/runs/predict
```

Annotated images with class-colored bounding boxes and confidence labels are saved to `ml/runs/predict/`, and a formatted detection table is printed to stdout.

---

## Troubleshooting

| Issue | Possible Cause | Resolution |
| --- | --- | --- |
| `CUDA out of memory` during training | Batch size or image size too large for GPU VRAM | Reduce `--batch-size` (e.g. `8` or `4`) or `--imgsz` (`416`) |
| `DataLoader worker` errors on Windows | Multiprocessing shared memory limits on Windows | Set `workers: 0` or `2` in `ml/configs/training_config.yaml` |
| `Dataset YAML not found` | Data preparation has not been run yet | Run `python ml/data_preparation.py --source ...` first or pass `--data` |
| `No valid image/annotation samples found` | Incorrect `--source` path missing `IMAGES/` and `ANNOTATIONS/` | Point `--source` directly to the folder containing `IMAGES/` and `ANNOTATIONS/` |
| Low recall on subtle defects (`crazing`, `rolled-in_scale`) | Confidence threshold too high or insufficient epochs | Lower `--conf` (e.g. `0.15`) during evaluation/inference or train longer with `--patience 30` |
| Colab runtime disconnects mid-training | Free-tier session timeout | Save runs to Drive and resume via `python ml/train.py --resume <path/to/last.pt>` |
