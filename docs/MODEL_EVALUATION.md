# VisionGuard — Model Evaluation Report

**Model:** Ultralytics YOLOv8n (`ml/runs/best.pt`, `6.51 MB`)  
**Dataset:** NEU-DET Steel Surface Defect Database (`1,800` images, `6` classes; `1,260` train / `270` val / `270` test)

---

## 1. Validation Metrics (During Training, `conf=0.001`)

Recorded in [results.csv](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/ml/runs/evaluation/train/results.csv):
- **Total Epochs:** `100`
- **Best Validation Epoch:** `99`
- **Best Validation mAP@50:** `76.98%` (`0.7698`)
- **Best Validation mAP@50–95:** `45.85%` (`0.4585`)

---

## 2. Held-Out Test Set Metrics (`270` Images)

Recorded in [evaluation_report.json](file:///c:/Users/harsh/OneDrive/Desktop/VisionGaurd/ml/runs/evaluation/evaluation/evaluation_report.json) (evaluated at `conf=0.25`, `iou=0.45`):

| Metric | Value |
|---|---:|
| **Precision** | 72.76% |
| **Recall** | 70.23% |
| **F1 Score** | 71.47% |
| **mAP@50** | 63.09% |
| **mAP@50–95** | 36.17% |
| **Avg Inference Latency (T4 GPU)** | 9.7 ms/image |

### Per-Class Held-Out Test Breakdown

| Defect Class | Precision | Recall | F1 Score | mAP@50 | mAP@50–95 |
|---|---:|---:|---:|---:|---:|
| `crazing` | 58.33% | 41.18% | 48.28% | 31.88% | 14.30% |
| `inclusion` | 72.56% | 77.78% | 75.08% | 71.37% | 38.58% |
| `patches` | 80.92% | 85.48% | 83.14% | 83.08% | 55.56% |
| `pitted_surface` | 84.62% | 72.13% | 77.88% | 66.59% | 37.67% |
| `rolled-in_scale` | 50.54% | 52.81% | 51.65% | 34.93% | 13.86% |
| `scratches` | 89.61% | 92.00% | 90.79% | 90.67% | 57.03% |

---

## 3. Evaluation Artifacts

All generated plots and reports are preserved in `ml/runs/evaluation/`:
- Confusion matrix & normalized confusion matrix (`confusion_matrix.png`, `confusion_matrix_normalized.png`)
- Precision-Recall, F1, Precision, and Recall curves (`BoxPR_curve.png`, `BoxF1_curve.png`, `BoxP_curve.png`, `BoxR_curve.png`)
- Training loss & metric curves (`results.png`, `results.csv`)
- Ground-truth vs. prediction sample batches (`val_batch0_labels.jpg`, `val_batch0_pred.jpg`, etc.)

---

## 4. Known Limitations

1. **Evaluation Threshold Effect:** Held-out test mAP@50 (`63.09%`) was measured with `conf=0.25, iou=0.45`, which truncates lower-confidence predictions (`0.001–0.25`) compared to training validation (`conf=0.001`, `76.98%`). `ml/evaluate.py` has been updated to use standard `conf=0.001, iou=0.6` for future runs.
2. **Hard Texture Classes:** `crazing` (fine hairline cracks) and `rolled-in_scale` (diffuse scale patches) have lower recall and mAP@50 than `scratches`, `patches`, and `inclusion`.
3. **Human Verification Required:** VisionGuard is a portfolio and decision-support system, not a certified industrial safety or QA instrument.
