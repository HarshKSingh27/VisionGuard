# VisionGuard Comprehensive Learning Guide

This guide breaks down every foundational software engineering, computer vision, deep learning, and DevOps concept powering **VisionGuard**. Each section provides a clear conceptual explanation, key takeaways with formulas or code examples, and how it applies directly to VisionGuard.

---

## Table of Contents

1. [Python Core Concepts](#1-python-core-concepts)
2. [NumPy Fundamentals](#2-numpy-fundamentals)
3. [Image Processing & OpenCV Basics](#3-image-processing--opencv-basics)
4. [Neural Networks Fundamentals](#4-neural-networks-fundamentals)
5. [Convolutional Neural Networks (CNNs)](#5-convolutional-neural-networks-cnns)
6. [Object Detection Fundamentals](#6-object-detection-fundamentals)
7. [YOLO & YOLOv8 Architecture](#7-yolo--yolov8-architecture)
8. [Transfer Learning](#8-transfer-learning)
9. [Training Deep Learning Models](#9-training-deep-learning-models)
10. [Bounding Box Formats & Coordinate Systems](#10-bounding-box-formats--coordinate-systems)
11. [Intersection over Union (IoU)](#11-intersection-over-union-iou)
12. [Precision, Recall, and F1 Score](#12-precision-recall-and-f1-score)
13. [Mean Average Precision (mAP)](#13-mean-average-precision-map)
14. [FastAPI Backend Engineering](#14-fastapi-backend-engineering)
15. [React Frontend Architecture](#15-react-frontend-architecture)
16. [Relational Databases, ORMs & Migrations](#16-relational-databases-orms--migrations)
17. [Deployment, Containers & CI/CD](#17-deployment-containers--cicd)

---

## 1. Python Core Concepts

### Clear Explanation

Modern Python backend and ML engineering relies on expressive language features that promote clean structure, static readability, safe resource cleanup, and concurrent I/O execution.

### Key Concepts

- **Object-Oriented Programming (OOP):** Grouping state (attributes) and behavior (methods) into classes. Inheritance, encapsulation, and composition keep services modular.
  ```python
  class DefectDetector:
      def __init__(self, weights_path: str, conf: float = 0.25) -> None:
          self.weights_path = weights_path
          self.conf = conf

      def predict(self, image_path: str) -> list[dict]:
          ...
  ```
- **Type Hints:** Static annotations (`str`, `float`, `list[dict]`, `Optional[int]`) document function contracts, power IDE autocomplete, and drive runtime validation in **Pydantic** and **FastAPI**.
- **Decorators:** Higher-order functions wrapped with `@decorator` syntax that attach cross-cutting behavior (route registration, timing, caching, auth checks) without modifying function internals.
  ```python
  @app.get("/api/v1/health")
  def health_check():
      return {"status": "healthy"}
  ```
- **Context Managers (`with`):** Objects implementing `__enter__` and `__exit__` guarantee deterministic resource cleanup (closing files, database sessions, or network sockets even when exceptions occur).
  ```python
  with open(upload_path, "wb") as buffer:
      buffer.write(file_bytes)
  ```
- **`async` / `await`:** Cooperative multitasking via Python's `asyncio` event loop. While one coroutine awaits slow I/O (reading an uploaded file, waiting on a database query), the event loop handles other incoming HTTP requests instead of sitting idle.

### Relevance to VisionGuard

VisionGuard uses OOP for its `YOLOv8` inference wrapper and SQLAlchemy ORM models, type hints everywhere for Pydantic schema validation, `@router.post(...)` decorators for FastAPI endpoints, `with` context managers for safe file/DB session handling, and `async/await` for non-blocking HTTP file uploads.

---

## 2. NumPy Fundamentals

### Clear Explanation

**NumPy** (`ndarray`) provides contiguous, C-backed multidimensional arrays and vectorized C/SIMD mathematical operations—eliminating slow Python `for` loops over millions of pixels or tensor elements.

### Key Concepts

- **Arrays, Shapes & Dtypes:** Images and bounding boxes are represented as typed arrays, e.g., an RGB image of size 200×200 has shape `(200, 200, 3)` and dtype `uint8` (`0`–`255`), whereas normalized neural network inputs use `float32` (`0.0`–`1.0`).
- **Vectorized Operations:** Element-wise arithmetic runs across entire arrays at C speed:
  ```python
  normalized = image.astype(np.float32) / 255.0
  ```
- **Slicing & Indexing:** Extract image crops or coordinate slices without copying memory:
  ```python
  crop = image[y1:y2, x1:x2]       # Region of interest (ROI)
  bgr_to_rgb = image[:, :, ::-1]   # Reverse channel axis
  ```
- **Broadcasting:** Automatically aligns arrays with compatible trailing dimensions during arithmetic. For example, subtracting a per-channel mean array of shape `(3,)` from an image of shape `(200, 200, 3)` broadcasts across all 200×200 pixels automatically.

### Relevance to VisionGuard

Every image decoded by OpenCV enters VisionGuard as a NumPy `ndarray`. Bounding-box coordinates returned by PyTorch/YOLOv8 are extracted as NumPy arrays, scaled/clipped via vectorized operations, and used to compute defect areas and draw overlays.

---

## 3. Image Processing & OpenCV Basics

### Clear Explanation

Digital images are structured grids of light intensity values. **OpenCV (`cv2`)** is an open-source computer vision library used to decode, inspect, resize, transform, and draw annotations onto image matrices.

### Key Concepts

- **Pixels:** The smallest discrete element of an image. Each pixel stores intensity value(s), typically 8-bit unsigned integers (`0` = black, `255` = full intensity).
- **Channels:**
  - **Grayscale:** 1 channel (`(H, W)`). Each pixel is a single luminance intensity.
  - **RGB / BGR:** 3 channels (`(H, W, 3)`). Red, Green, Blue combined additively.
  - **RGBA:** 4 channels (adds Alpha transparency).
- **Color Spaces:**
  - **BGR vs RGB:** OpenCV's `cv2.imread()` loads images in **BGR** channel order by historical convention, while PyTorch, PIL, and web browsers expect **RGB**. Forgetting to convert `cv2.COLOR_BGR2RGB` degrades color-sensitive models!
  - **Grayscale & HSV:** Hue–Saturation–Value separates color (`H`, `S`) from brightness (`V`), which explains why VisionGuard disables `hsv_h`/`hsv_s` augmentation on grayscale steel images while keeping `hsv_v` (brightness).
- **OpenCV Basics:**
  - `cv2.imdecode(np.frombuffer(bytes, np.uint8), cv2.IMREAD_COLOR)`: Decodes uploaded raw bytes securely in memory without touching disk first.
  - `cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)`: Draws detection bounding boxes.
  - `cv2.putText(...)`: Renders class name + confidence label onto the annotated image.

### Relevance to VisionGuard

NEU-DET images are natively 200×200 grayscale steel strips. VisionGuard uses OpenCV to validate uploaded image bytes (rejecting corrupt files disguised as `.jpg`), measure `(width, height)`, draw color-coded bounding boxes and confidence badges, and save annotated JPEG/PNG artifacts to `storage/annotated/`.

---

## 4. Neural Networks Fundamentals

### Clear Explanation

Artificial Neural Networks approximate complex non-linear functions (like mapping raw image pixels to defect coordinates) by composing layers of weighted linear combinations and non-linear activation functions, learned iteratively from data.

### Key Concepts

- **Perceptron (Artificial Neuron):** Computes a weighted sum of inputs plus a bias, then applies an activation function:
  $$y = \sigma\left(\sum_{i=1}^{n} w_i x_i + b\right) = \sigma(\mathbf{w}^\top \mathbf{x} + b)$$
- **Activation Functions:** Introduce non-linearity so deep stacks of layers do not collapse into a single linear transformation:
  - **ReLU:** $\max(0, z)$ — simple, prevents vanishing gradients in positive region.
  - **SiLU / Swish (used in YOLOv8):** $z \cdot \sigma(z)$ — smooth, non-monotonic, empirically improves deep vision accuracy.
  - **Sigmoid:** $\sigma(z) = \frac{1}{1 + e^{-z}} \in (0, 1)$ — converts logits into independent class probabilities.
- **Loss Function & Backpropagation:** A loss function $\mathcal{L}(\hat{y}, y)$ measures prediction error. **Backpropagation** applies the multivariable chain rule backward from the output loss to compute partial gradients $\frac{\partial \mathcal{L}}{\partial w}$ for every weight in the network.
- **Gradient Descent:** Updates weights opposite the gradient direction to minimize loss:
  $$w_{t+1} = w_t - \eta \frac{\partial \mathcal{L}}{\partial w_t}$$
  where $\eta$ is the learning rate.

### Relevance to VisionGuard

YOLOv8n is a deep neural network with millions of learnable weights optimized via backpropagation and gradient descent so raw steel pixel intensities map to accurate bounding-box coordinates and 6-class defect probabilities.

---

## 5. Convolutional Neural Networks (CNNs)

### Clear Explanation

Standard fully connected networks flatten images into 1D vectors, destroying 2D spatial structure and exploding parameter counts. **CNNs** preserve 2D geometry using small sliding filters that exploit translation invariance and local spatial correlation.

### Key Concepts

- **Convolution:** A small learnable kernel (e.g., `3×3`) slides across the image/feature map, computing dot products at each location. Early kernels naturally learn edge, gradient, and texture detectors; deeper kernels combine them into complex shapes (like cracks or pitted clusters).
- **Feature Maps:** The 2D activation grid produced by applying one filter across an input. A convolutional layer with 64 filters outputs a tensor of depth 64 (`(C=64, H', W')`).
- **Stride & Padding:**
  - *Stride* controls step size (`stride=2` halves spatial resolution).
  - *Padding* adds border zeros (`padding=1` for `3×3`) to preserve spatial size.
- **Pooling (Max / Average):** Downsamples spatial dimensions (e.g., `2×2` max pooling cuts height and width in half), reducing compute and enlarging the receptive field.
- **Modern Backbone Concepts:** Residual skip connections (`ResNet`), Cross-Stage Partial blocks (`CSP` / `C2f` in YOLOv8), and Feature Pyramid Networks (`FPN` / `PAN`) fuse high-resolution spatial detail (for tiny `crazing` fissures) with deep semantic context (for large `patches`).

### Relevance to VisionGuard

YOLOv8n's backbone and neck are specialized CNNs. Multi-scale feature maps (`P3` at stride 8, `P4` at stride 16, `P5` at stride 32) enable VisionGuard to detect both tiny `inclusion` spots and long `scratches` spanning the full strip.

---

## 6. Object Detection Fundamentals

### Clear Explanation

While image classification outputs one label for the whole image ("there is a scratch somewhere"), **object detection** predicts *what* objects exist and *where* each one is located via tight bounding boxes—handling multiple defects of varying classes per image.

### Key Concepts

- **Two-Stage Detectors (e.g., Faster R-CNN):**
  1. Stage 1: A Region Proposal Network (RPN) proposes ~2,000 candidate foreground regions.
  2. Stage 2: RoI Pooling/Align crops each candidate to classify it and refine its box.
  - *Trade-off:* High accuracy, but slower latency and heavier compute.
- **One-Stage Detectors (e.g., YOLO, SSD, RetinaNet):**
  - Predict class probabilities and bounding boxes directly over dense spatial grids in a **single forward pass**.
  - *Trade-off:* Real-time inference speeds with competitive modern accuracy.
- **Anchor Boxes (Legacy Paradigm):** Predefined reference box shapes (tall, wide, square) placed at every grid cell so the network predicts relative offsets. Requires tuning hyperparameters per dataset and struggles with extreme aspect ratios.
- **Non-Maximum Suppression (NMS):** Detectors output hundreds of overlapping candidate boxes around the same defect. NMS cleans duplicates:
  1. Discard boxes below `conf_threshold`.
  2. Pick the highest-confidence remaining box and keep it.
  3. Suppress any other box of the same class whose overlap ($\text{IoU}$) with it exceeds `iou_threshold`.
  4. Repeat until no candidates remain.

### Relevance to VisionGuard

Steel coils can exhibit multiple overlapping defects (e.g., `crazing` overlapping `patches`). VisionGuard uses a one-stage detector (YOLOv8n) for fast API response times and applies NMS (`MODEL_IOU_THRESHOLD=0.45`) so duplicate boxes on the same defect are cleanly merged.

---

## 7. YOLO & YOLOv8 Architecture

### Clear Explanation

**YOLO ("You Only Look Once")** frames object detection as a single unified regression + classification pass over a spatial feature grid. **YOLOv8** (by Ultralytics) modernizes the design with an anchor-free decoupled head and refined feature fusion.

### Key Concepts

- **Grid-Based Prediction:** An input image (e.g., `640×640`) is downsampled by strides `8`, `16`, and `32` into three detection grids (`80×80`, `40×40`, `20×20`) responsible for small, medium, and large objects respectively.
- **Three Architectural Blocks in YOLOv8:**
  1. **Backbone (Modified CSPDarknet with `C2f` modules + `SPPF`):** Extracts multi-scale visual features efficiently using split-gradient residual flows (`C2f` replaces YOLOv5's `C3`) and Spatial Pyramid Pooling Fast (`SPPF`).
  2. **Neck (`PAN-FPN`):** Combines top-down semantic upsampling (FPN) with bottom-up localization downsampling (PAN) so every detection scale carries both strong semantics and sharp spatial coordinates.
  3. **Head (Anchor-Free & Decoupled):**
     - **Anchor-Free:** Predicts distances directly from each grid cell center to the four box edges `(left, top, right, bottom)` rather than offsets from preset anchor priors.
     - **Decoupled:** Separates bounding-box regression (using **DFL — Distribution Focal Loss**) and class classification into independent convolutional branches, avoiding conflicting feature representations.

### Relevance to VisionGuard

Anchor-free detection is ideal for NEU-DET because defect geometry varies wildly—from thin horizontal/vertical `scratches` to broad irregular `patches`—without needing manual anchor k-means clustering.

---

## 8. Transfer Learning

### Clear Explanation

Training a deep CNN detector from random weights requires tens or hundreds of thousands of labeled images to avoid overfitting. **Transfer learning** initializes the model from weights already trained on a large dataset (like MS COCO with 118k+ images) and adapts it to a specialized target task.

### Key Concepts

- **Why It Works:** Low-level convolutional filters (Gabor-like edges, corners, contrast gradients) are universal across visual domains. Reusing them accelerates convergence and improves generalization on smaller datasets.
- **Feature Extraction vs. Fine-Tuning:**
  - **Feature Extraction (Frozen Backbone):** Freeze early layers and train only the newly added head. Best when the target domain is very small and visually similar to the source dataset.
  - **Fine-Tuning (Unfrozen / Differential LR):** Initialize from pretrained weights, replace the output head (`80 -> 6` classes), and update all layers with a modest learning rate. Best when the target domain differs visually (e.g., industrial grayscale metal vs natural COCO photos).

### Relevance to VisionGuard

NEU-DET contains only 1,260 training images. Starting from COCO-pretrained `yolov8n.pt` and fine-tuning across all 6 defect classes cuts training time to ~15 minutes on a T4 GPU while preventing severe overfitting.

---

## 9. Training Deep Learning Models

### Clear Explanation

Training balances minimizing mathematical error on training batches against generalizing reliably to unseen validation images.

### Key Concepts

- **YOLOv8 Loss Components:**
  1. **Box Regression Loss (`CIoU Loss`):** Complete IoU penalizes overlap error, center-point distance, and aspect-ratio mismatch.
  2. **Distribution Focal Loss (`DFL`):** Models box edge coordinates as probability distributions, sharpening uncertain boundaries.
  3. **Classification Loss (`BCEWithLogitsLoss`):** Binary cross-entropy over each of the 6 defect class probabilities.
- **Optimizers (`SGD` vs `AdamW`):**
  - `SGD` with momentum moves reliably along consistent curvature; great for large datasets.
  - `AdamW` adapts per-parameter learning rates using first/second moment estimates with decoupled weight decay—often converging faster and more smoothly on smaller fine-tuning datasets.
- **Learning Rate & Schedules:** Too large diverges; too small stalls. Warmup ramps LR gradually during initial epochs, then **cosine annealing** decays `lr0 -> lrf * lr0` smoothly to settle into narrow minima.
- **Epochs & Batches:**
  - **Batch (`batch=16`):** Number of images processed in parallel before one weight update step.
  - **Epoch (`epochs=100`):** One complete pass over all 1,260 training images (~79 gradient steps per epoch).
- **Overfitting & Mitigation:** When training loss keeps falling while validation mAP plateaus or drops. Mitigated via **data augmentation** (flips, mosaic, brightness jitter), **weight decay**, and **early stopping** (`patience=20`).

### Relevance to VisionGuard

VisionGuard trains with `AdamW`, `lr0=0.001`, `patience=20`, and grayscale-safe augmentations (`hsv_h=0.0`, `hsv_s=0.0`, `fliplr=0.5`, `flipud=0.5`), saving `best.pt` based on highest validation fitness rather than the final epoch.

---

## 10. Bounding Box Formats & Coordinate Systems

### Clear Explanation

Image processing frameworks and ML datasets represent rectangular boxes using different conventions. Mixing them up is one of the most common bugs in computer vision pipelines.

### Key Concepts

In image coordinates, the origin `(0, 0)` is the **top-left corner**, `x` increases rightward, and `y` increases downward.

| Format | Convention | Units | Used By |
| :--- | :--- | :--- | :--- |
| **Pascal VOC (`xyxy`)** | `(xmin, ymin, xmax, ymax)` | Absolute pixels | Raw NEU-DET XML, OpenCV drawing, DB `detections` table |
| **COCO (`xywh`)** | `(x_top_left, y_top_left, width, height)` | Absolute pixels | COCO JSON annotations |
| **YOLO (`cxcywh` norm)** | `(x_center, y_center, width, height)` | Normalized `[0.0, 1.0]` | Ultralytics `.txt` training labels |

### Conversion Example (`200×200` image, box `[20, 40, 100, 160]`)

- **Pascal VOC:** `(20, 40, 100, 160)`
- **COCO:** `(20, 40, 80, 120)`
- **YOLO Normalized:**
  - $x_{\text{center}} = \frac{20+100}{2 \times 200} = 0.30$
  - $y_{\text{center}} = \frac{40+160}{2 \times 200} = 0.50$
  - $w = \frac{100-20}{200} = 0.40$, $h = \frac{160-40}{200} = 0.60$
  - Label line: `<class_id> 0.300000 0.500000 0.400000 0.600000`

### Relevance to VisionGuard

Offline scripts convert Pascal VOC `.xml` -> normalized YOLO `.txt` for training, whereas online FastAPI inference reads `(x1, y1, x2, y2)` pixel coordinates from YOLOv8 output to draw OpenCV boxes and store `bbox_x1..bbox_y2` in PostgreSQL.

---

## 11. Intersection over Union (IoU)

### Clear Explanation

**IoU (Jaccard Index)** measures how closely a predicted bounding box $B_p$ aligns with a ground-truth bounding box $B_{gt}$ on a scale from `0.0` (no overlap) to `1.0` (exact match).

### Formula

$$\text{IoU}(B_p, B_{gt}) = \frac{\text{Area}(B_p \cap B_{gt})}{\text{Area}(B_p \cup B_{gt})} = \frac{\text{Area}_{\text{intersection}}}{\text{Area}(B_p) + \text{Area}(B_{gt}) - \text{Area}_{\text{intersection}}}$$

### Concrete Calculation

Suppose $B_{gt} = [0, 0, 10, 10]$ (Area = `100`) and $B_p = [5, 0, 15, 10]$ (Area = `100`):
- Intersection box = $[5, 0, 10, 10]$ $\rightarrow$ Width `5`, Height `10` $\rightarrow$ Area = `50`.
- Union = $100 + 100 - 50 = 150$.
- $\text{IoU} = \frac{50}{150} \approx 0.333$.

### Relevance to VisionGuard

IoU plays three critical roles in VisionGuard:
1. **Training Loss:** `CIoU` guides predicted box alignment.
2. **Inference Filtering (NMS):** `MODEL_IOU_THRESHOLD=0.45` suppresses duplicate overlapping predictions on the same defect.
3. **Evaluation:** Determines whether a predicted defect matches ground truth (e.g., $\text{IoU} \ge 0.50$ counts as a True Positive).

---

## 12. Precision, Recall, and F1 Score

### Clear Explanation

At a given confidence threshold and IoU cutoff:
- **True Positive (TP):** Predicted defect matches ground truth (correct class & $\text{IoU} \ge \tau$).
- **False Positive (FP):** Predicted defect where none exists, wrong class, or poor localization ($\text{IoU} < \tau$).
- **False Negative (FN):** Real ground-truth defect missed by the detector.

### Formulas

$$\text{Precision} = \frac{TP}{TP + FP} \quad \text{(Of all alerts raised, how many were real defects?)}$$

$$\text{Recall} = \frac{TP}{TP + FN} \quad \text{(Of all real defects on the steel, how many did we catch?)}$$

$$F_1 = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}} \quad \text{(Harmonic mean balancing both)}$$

### Numerical Example

Out of 20 actual defects on 10 steel strips, VisionGuard predicts 18 boxes: 15 match real defects ($TP = 15$), 3 are false alarms ($FP = 3$), and 5 real defects are missed ($FN = 5$):
- $\text{Precision} = \frac{15}{15+3} = 0.833$ (`83.3%`)
- $\text{Recall} = \frac{15}{15+5} = 0.750$ (`75.0%`)
- $F_1 = 2 \cdot \frac{0.833 \times 0.750}{0.833 + 0.750} \approx 0.789$

### Relevance to VisionGuard

Raising `MODEL_CONFIDENCE_THRESHOLD` increases **Precision** (fewer false alarms) at the cost of **Recall** (more missed faint defects). In industrial QA, missing a severe crack (`FN`) is often costlier than flagging a borderline strip for human review (`FP`), so operators tune thresholds accordingly.

---

## 13. Mean Average Precision (mAP)

### Clear Explanation

Precision and Recall change with every confidence threshold choice. **Average Precision (AP)** summarizes the entire Precision–Recall curve across all confidence thresholds into one number per class, and **mAP** averages AP across all classes.

### Key Concepts

- **Precision–Recall (PR) Curve:** Sort predictions from highest confidence to lowest and plot Precision vs. Recall as the threshold drops.
- **AP Calculation:** The area under the interpolated Precision–Recall curve for one class $c$:
  $$\text{AP}_c = \int_{0}^{1} p_{\text{interp}}(r)\,dr$$
- **mAP@50 (`mAP@0.50`):** Mean AP across all $N=6$ defect classes when a prediction counts as TP if $\text{IoU} \ge 0.50$:
  $$\text{mAP@50} = \frac{1}{N} \sum_{c=1}^{N} \text{AP}_c^{\text{IoU}=0.50}$$
- **mAP@50-95 (`mAP@0.50:0.95`):** COCO standard metric averaging mAP across 10 progressively stricter IoU thresholds (`0.50, 0.55, 0.60, ..., 0.95`). Rewards models whose bounding boxes hug defect edges tightly rather than just hitting 50% overlap.

### Relevance to VisionGuard

During NEU-DET validation, `mAP@50` verifies whether VisionGuard classifies and locates defects reliably overall, while `mAP@50-95` reveals how tightly bounding boxes fit challenging shapes like `crazing` and `patches`.

---

## 14. FastAPI Backend Engineering

### Clear Explanation

**FastAPI** is a modern Python web framework built on Starlette (async ASGI) and Pydantic (data validation), delivering Node/Go-comparable I/O throughput with automatic OpenAPI/Swagger documentation.

### Key Concepts

- **Async Execution:** Endpoints declared with `async def` handle concurrent requests (file uploads, network calls) on a single event loop. CPU-heavy synchronous ML inference (`model.predict`) should run in standard `def` endpoints or `run_in_threadpool()` so it does not stall the event loop.
- **Dependency Injection (`Depends`):** Declaratively injects shared resources like database sessions (`get_db`) and authenticated user objects (`get_current_user`), keeping business handlers clean and testable (easy dependency overrides in `pytest`).
- **Pydantic Validation:** Automatically parses JSON payloads, validates field ranges (`Field(ge=0.05, le=0.95)`), serializes SQLAlchemy ORM objects (`from_attributes=True`), and rejects bad inputs with clear `422` errors.
- **Middleware:** Wraps every request/response cycle to enforce **CORSMiddleware**, request timing headers, structured logging, or global exception handling.

### Relevance to VisionGuard

FastAPI bridges the React UI and YOLOv8n/PostgreSQL: validating uploaded image formats, enforcing JWT security via `Depends(get_current_user)`, executing singleton model inference, and returning typed inspection JSON responses.

---

## 15. React Frontend Architecture

### Clear Explanation

**React** builds declarative, component-driven Single Page Applications (SPAs) where the UI updates automatically whenever underlying state changes.

### Key Concepts

- **Components & JSX:** Reusable UI building blocks (`Navbar`, `UploadZone`, `DefectOverlayCanvas`, `StatsCard`) accepting immutable `props`.
- **Hooks (`useState`, `useEffect`, `useContext`):**
  - `useState`: Manages local interactive state (uploaded file preview, confidence slider value, loading spinner).
  - `useEffect`: Synchronizes side effects with external APIs (fetching inspection history or analytics on mount/filter change, cleaning up object URLs).
  - `useContext`: Shares global authentication state (`user`, `accessToken`, `login`, `logout`) without prop drilling.
- **Client-Side Routing (`React Router`):** Maps URL paths (`/login`, `/dashboard`, `/inspect`, `/history/:id`) inside the browser without full page reloads—requiring Nginx `try_files $uri $uri/ /index.html;` in production so page refreshes work cleanly.

### Relevance to VisionGuard

VisionGuard's React SPA provides an intuitive QA workstation: dragging and dropping steel images, adjusting inference sliders, viewing rendered bounding boxes, filtering past inspections, and visualizing defect KPIs.

---

## 16. Relational Databases, ORMs & Migrations

### Clear Explanation

**PostgreSQL** stores structured relational records with ACID guarantees, enforcing foreign-key integrity between users, inspection runs, and detected defects.

### Key Concepts

- **Relational Modeling & Keys:**
  - **Primary Key (PK):** Uniquely identifies each row (UUIDs in VisionGuard).
  - **Foreign Key (FK):** Links child rows to parent rows (`inspections.user_id -> users.id`, `detections.inspection_id -> inspections.id`).
- **Relationships:**
  - `Users` $\xrightarrow{1:N}$ `Inspections`
  - `Inspections` $\xrightarrow{1:N}$ `Detections` (with `ON DELETE CASCADE`)
- **ORM (SQLAlchemy):** Maps Python classes (`class Inspection(Base)`) to SQL tables so queries are written in Python, parameterized automatically against SQL injection, and portable across PostgreSQL (prod) and SQLite (CI testing).
- **Schema Migrations (Alembic):** Version-controls database schema evolution (`alembic revision --autogenerate`, `alembic upgrade head`) instead of manually editing production tables.

### Relevance to VisionGuard

Persisting every inspection and bounding box in PostgreSQL enables historical audit trails, per-inspector access control, defect trend aggregation over time, and reliable CI testing via SQLAlchemy.

---

## 17. Deployment, Containers & CI/CD

### Clear Explanation

Shipping ML applications reliably requires identical runtime environments across laptops, test runners, and cloud servers—achieved through containers and automated pipelines.

### Key Concepts

- **Docker Containers & Multi-Stage Builds:**
  - A `Dockerfile` packages code, runtime, and system libraries (like `libgl1` for OpenCV) into a reproducible image.
  - **Multi-Stage Builds** (used in `frontend/Dockerfile`) compile TypeScript/Vite in `node:20-alpine` and copy only the static `dist/` bundle into a slim `nginx:alpine` image—cutting final image size dramatically and eliminating Node build tools from production.
- **Docker Compose:** Orchestrates multi-container stacks (`db`, `backend`, `frontend`) with health-checked startup order (`depends_on: condition: service_healthy`) and **named volumes** so PostgreSQL data and uploaded images survive container restarts.
- **CI/CD (GitHub Actions):** Automatically triggers tests (`pytest` on Python 3.12) and production builds (`npm run build` on Node 20) on every push or pull request to `main`, catching regressions before deployment.
- **Cloud Architecture:** Splitting stateless edge hosting (Vercel for React static bundle) from heavy ML compute (Render Docker container for FastAPI + PyTorch) and managed PostgreSQL scales cleanly as traffic grows.

### Relevance to VisionGuard

VisionGuard's `docker-compose.yml`, multi-stage `frontend/Dockerfile`, `nginx.conf`, and `.github/workflows/ci.yml` make the entire ML + full-stack system reproducible locally and verifiable automatically in GitHub Actions.
