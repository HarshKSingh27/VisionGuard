# NEU-DET Dataset Documentation

## 1. Overview

VisionGuard uses the **NEU-DET (Northeastern University Surface Defect Database)** dataset, a widely adopted public benchmark for detecting surface defects on hot-rolled steel strips.

- **Total Images:** 1,800 grayscale images
- **Classes:** 6 defect categories (exactly **300 images per class**, balanced distribution)
- **Original Image Dimensions:** 200 × 200 pixels
- **Original Format:** `.jpg` images paired with Pascal VOC `.xml` bounding-box annotations
- **Total Annotated Defect Instances:** Over 4,000 bounding boxes across the 1,800 images (many images contain multiple defects or overlapping defect regions)

---

## 2. Source, Citation & Usage Terms

### Source

- **Original Creators:** State Key Laboratory of Synthetical Automation for Process Industries, Northeastern University (NEU), Shenyang, China.
- **Common Distribution Mirrors:** Available through Northeastern University's faculty page and curated mirrors on **Kaggle** (`kaustubhdikshit/neu-surface-defect-database`) and **Roboflow Universe**.

### Academic Citations

If you publish work or benchmarks derived from this dataset, cite the original authors:

```bibtex
@article{song2013noise,
  title={A noise robust method based on completed local binary patterns for hot-rolled steel strip surface defects},
  author={Song, Kechen and Yan, Yunhui},
  journal={Applied Surface Science},
  volume={285},
  pages={858--864},
  year={2013},
  publisher={Elsevier}
}

@article{he2020end,
  title={An end-to-end steel surface defect detection approach via fusing multiple hierarchical features},
  author={He, Yu and Song, Kechen and Meng, Qinggang and Yan, Yunhui},
  journal={IEEE Transactions on Instrumentation and Measurement},
  volume={69},
  number={4},
  pages={1493--1504},
  year={2020},
  publisher={IEEE}
}
```

### Dataset License & Usage Note

NEU-DET is distributed by Northeastern University for **non-commercial academic research and educational purposes**. VisionGuard uses it solely as a training and portfolio benchmark; no raw dataset images are redistributed inside this repository (`datasets/raw/` is excluded via `.gitignore`).

---

## 3. Defect Classes (6 Categories)

| Class ID | Class Name | Code | Images | Visual & Physical Characteristics | Detection Challenges |
| :---: | :--- | :---: | :---: | :--- | :--- |
| `0` | **`crazing`** | `Cr` | 300 | Fine, crack-like network of interconnected hairline fissures across the steel surface caused by thermal or rolling stress. | Low local contrast; thin edges easily blend into metallic grain noise. |
| `1` | **`inclusion`** | `In` | 300 | Non-metallic foreign particles (oxides, sulfides, slag) embedded into the strip surface, appearing as elongated dark spots or streaks. | High intra-class shape variance (tiny dots vs long vertical streaks); overlaps visually with scratches. |
| `2` | **`patches`** | `Pa` | 300 | Large, irregular, mottled regions with uneven brightness or rough patchy texture across broad areas of the strip. | Diffuse boundaries make exact bounding-box tightness ambiguous across annotators. |
| `3` | **`pitted_surface`** | `PS` | 300 | Clusters of small, dark, crater-like pits or cavities scattered densely or localized over portions of the surface. | Dense clusters can resemble crazing or patches depending on scale and lighting. |
| `4` | **`rolled-in_scale`** | `RS` | 300 | Oxide scale pressed into the steel surface during hot rolling, creating flaky, scaly, fish-scale or speckled dark textures. | Often faint and distributed across wide regions with subtle contrast changes. |
| `5` | **`scratches`** | `Sc` | 300 | Sharp, linear mechanical abrasions (vertical, horizontal, or diagonal bright/dark lines) from roller contact or handling. | Very high aspect ratios (long and thin), which challenge coarse feature-map anchors. |

---

## 4. Annotation Format & Conversion

### 4.1 Original Pascal VOC XML Format

Each raw image (e.g., `crazing_1.jpg`) has a matching XML file (`crazing_1.xml`) with absolute pixel coordinates `(xmin, ymin, xmax, ymax)`:

```xml
<annotation>
    <folder>IMAGES</folder>
    <filename>crazing_1.jpg</filename>
    <size>
        <width>200</width>
        <height>200</height>
        <depth>1</depth>
    </size>
    <object>
        <name>crazing</name>
        <bndbox>
            <xmin>2</xmin>
            <ymin>2</ymin>
            <xmax>198</xmax>
            <ymax>196</ymax>
        </bndbox>
    </object>
</annotation>
```

### 4.2 Target YOLO TXT Format

Ultralytics YOLOv8 expects one `.txt` label file per image containing one line per bounding box, normalized to `[0.0, 1.0]` relative to image width $W$ and height $H$:

```text
<class_id> <x_center> <y_center> <width> <height>
```

Example converted output for the XML box above ($W=200, H=200$):

```text
0 0.500000 0.495000 0.980000 0.970000
```

#### Conversion Formulas

$$
x_{\text{center}} = \frac{x_{\min} + x_{\max}}{2 \cdot W}, \quad
y_{\text{center}} = \frac{y_{\min} + y_{\max}}{2 \cdot H}
$$

$$
w_{\text{norm}} = \frac{x_{\max} - x_{\min}}{W}, \quad
h_{\text{norm}} = \frac{y_{\max} - y_{\min}}{H}
$$

All coordinates are clipped to `[0.0, 1.0]` to guard against noisy boundary annotations.

---

## 5. Preprocessing & Dataset Split

### 5.1 Directory Organization (`datasets/processed/`)

```text
datasets/processed/
├── images/
│   ├── train/    # 1,260 images (210 per class)
│   ├── val/      #   360 images ( 60 per class)
│   └── test/     #   180 images ( 30 per class)
└── labels/
    ├── train/    # 1,260 .txt files
    ├── val/      #   360 .txt files
    └── test/     #   180 .txt files
```

### 5.2 Stratified Split Strategy

Because NEU-DET has exactly 300 images per class, VisionGuard uses a **stratified 70% / 20% / 10% split** with a fixed random seed (`seed=42`):

| Split | Ratio | Images per Class | Total Images | Purpose |
| :--- | :---: | :---: | :---: | :--- |
| **Train** | 70% | 210 | 1,260 | Weight updates via backpropagation |
| **Validation** | 20% | 60 | 360 | Early stopping, checkpoint selection (`best.pt`), hyperparameter tuning |
| **Test** | 10% | 30 | 180 | Unbiased final evaluation of Precision, Recall, mAP50, and mAP50-95 |

### 5.3 Image Preprocessing & Augmentation Guidelines

- **Color Channel Handling:** NEU-DET images are single-channel grayscale stored as JPGs. OpenCV/PyTorch loads them cleanly into 3-channel RGB (`(H, W, 3)` by channel replication) as expected by COCO-pretrained YOLOv8 backbones.
- **Resizing / Letterboxing:** While native images are `200 × 200`, training at `imgsz=640` (with YOLOv8's aspect-preserving letterbox padding) enhances detection of fine hairline `crazing` and narrow `scratches` across multi-scale FPN feature maps.
- **Safe Augmentations:**
  - Horizontal & vertical flips (`fliplr=0.5`, `flipud=0.5`) — valid because steel surface defects have no fixed "up/down" orientation.
  - Mild brightness/value jitter (`hsv_v=0.3`) and small scale/translation shifts (`scale=0.3`, `translate=0.1`) — simulate factory lighting and camera distance variation.
  - Mosaic augmentation (`mosaic=1.0`, disabled during final 10 epochs with `close_mosaic=10`) — improves small/multi-defect robustness.
- **Augmentations to Restrict:** Avoid aggressive hue/saturation shifts (`hsv_h=0.0`, `hsv_s=0.0`) because steel strip imagery is grayscale, and keep shear/perspective distortion minimal so thin linear `scratches` are not distorted beyond recognition.
