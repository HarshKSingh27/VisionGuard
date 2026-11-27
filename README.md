# 🛡️ VisionGuard

**Automated Industrial Steel Surface Defect Detection Powered by YOLOv8, FastAPI, and React**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-00FFFF?logo=yolo&logoColor=black)](https://docs.ultralytics.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Tech Stack](#tech-stack)
- [System Architecture](#system-architecture)
- [Dataset](#dataset)
- [Model Architecture & Training](#model-architecture--training)
- [Quick Start](#quick-start)
- [Detailed Installation](#detailed-installation)
- [Environment Variables](#environment-variables)
- [API Endpoints](#api-endpoints)
- [Project Directory Structure](#project-directory-structure)
- [Training Instructions](#training-instructions)
- [Deployment Guide Summary](#deployment-guide-summary)
- [Screenshots](#screenshots)
- [Known Limitations](#known-limitations)
- [Future Enhancements](#future-enhancements)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Project Overview

### Problem Statement

In steel manufacturing and hot-rolled strip production, surface defects such as crazing, inclusions, patches, pitted surfaces, rolled-in scale, and scratches degrade structural integrity and cause costly material rejections. Traditional manual visual inspection is slow, subjective, fatigue-prone, and difficult to scale consistently across high-throughput production lines.

### Objectives

**VisionGuard** is an end-to-end computer vision web application designed to automate surface defect inspection on hot-rolled steel strips:

1. **Detect and localize** six standardized surface defect classes with bounding boxes and confidence scores using a fine-tuned **YOLOv8n** object detector.
2. **Expose a production-structured REST API** via **FastAPI** with JWT authentication, input validation, inference orchestration, and persistent audit logging.
3. **Provide an interactive web dashboard** built with **React** for uploading inspection images, inspecting annotated results, reviewing historical inspections, and tracking defect analytics.
4. **Ensure reproducibility and portability** through **PostgreSQL**, **Docker Compose**, and **GitHub Actions CI/CD**.

---

## Key Features

- **Real-Time Defect Detection & Localization:** Identifies 6 steel surface defect classes with pixel-accurate bounding boxes, class labels, confidence scores, and pass/fail status.
- **Annotated Visual Output:** Automatically renders bounding boxes and class labels onto inspection images and preserves both raw and annotated artifacts.
- **Role-Ready JWT Authentication:** Secure user registration, login, token refresh, and protected inspection history endpoints.
- **Inspection Audit Log & Filtering:** Searchable, paginated history of every inspection with timestamps, inference latency, thresholds, and detected defect breakdowns.
- **Quality Analytics Dashboard:** Aggregated KPIs covering total inspections, pass/fail ratios, defect class distributions, average confidence, and time-series trends.
- **Configurable Inference Thresholds:** Tune confidence and NMS IoU thresholds via environment configuration or request parameters.
- **Containerized Full-Stack Deployment:** Multi-service Docker Compose setup with PostgreSQL 16, FastAPI backend, and Nginx-served React SPA.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Machine Learning** | Ultralytics YOLOv8n, PyTorch, OpenCV, NumPy | Transfer-learned object detection & image annotation |
| **Backend API** | Python 3.12, FastAPI, Uvicorn, Pydantic v2 | Async REST API, validation, dependency injection |
| **Database & ORM** | PostgreSQL 16, SQLAlchemy, Alembic | Relational persistence & schema migrations |
| **Authentication** | JWT (`python-jose` / `PyJWT`), `passlib` (`bcrypt`) | Stateless authentication & password hashing |
| **Frontend** | React 19, JavaScript, Vite, Tailwind CSS | Responsive SPA UI, upload workflow & analytics charts |
| **Containerization** | Docker, Docker Compose, Nginx | Multi-stage frontend build, reverse-friendly static serving |
| **CI/CD** | GitHub Actions | Automated backend pytest suite & frontend production builds |

---

## System Architecture

```mermaid
flowchart LR
    User["Quality Inspector (Browser)"] -->|HTTPS / REST JSON| React["React SPA (Frontend / Nginx)"]
    React -->|Bearer JWT + Multipart Image| FastAPI["FastAPI Backend (Python 3.12)"]
    FastAPI -->|SQLAlchemy ORM| PostgreSQL[("PostgreSQL 16 Database")]
    FastAPI -->|Preprocessed Frame| YOLOv8["YOLOv8n Inference Engine"]
    YOLOv8 -->|Bounding Boxes + Confidences| FastAPI
    FastAPI -->|Save Raw & Annotated Images| Storage[("Local Storage: uploads / annotated")]
```

For full component diagrams, database ER diagrams, and security architecture, see [docs/architecture.md](docs/architecture.md).

---

## Dataset

VisionGuard is trained on the **NEU-DET (Northeastern University Surface Defect Database)** benchmark dataset for hot-rolled steel strips:

- **Total Images:** 1,800 grayscale images (300 images per class)
- **Native Resolution:** 200 × 200 pixels
- **Defect Classes (6):**
  1. `crazing` (Cr)
  2. `inclusion` (In)
  3. `patches` (Pa)
  4. `pitted_surface` (PS)
  5. `rolled-in_scale` (RS)
  6. `scratches` (Sc)
- **Annotations:** Original Pascal VOC XML bounding boxes converted into normalized YOLO TXT format (`class_id x_center y_center width height`).

See [docs/dataset.md](docs/dataset.md) for class descriptions, XML-to-YOLO conversion details, and dataset splitting.

---

## Model Architecture & Training

- **Base Model:** `yolov8n.pt` (YOLOv8 Nano — anchor-free single-stage object detector with CSPDarknet-inspired backbone, PAN-FPN neck, and decoupled detection head).
- **Training Strategy:** Transfer learning from COCO-pretrained weights, fine-tuning across all 6 NEU-DET defect classes.
- **Why YOLOv8n:** Lightweight footprint (~3.2M parameters), fast inference even on CPU environments or edge nodes, and clean Python exportability (PyTorch `.pt`, ONNX).

See [docs/model-training.md](docs/model-training.md) for hyperparameters and training setup, and [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md) for full evaluation curves and per-class analysis.

### Held-Out Test Set Metrics (`ml/runs/best.pt`, `270` images, `conf=0.25`, `iou=0.45`)

| Metric | Value |
| :--- | ---: |
| **Precision** | 72.76% |
| **Recall** | 70.23% |
| **F1 Score** | 71.47% |
| **mAP@50** | 63.09% |
| **mAP@50–95** | 36.17% |
| **T4 GPU Avg Latency** | 9.7 ms/image |

*(Training validation best at Epoch 99: `76.98%` mAP@50 at `conf=0.001`. See [docs/TESTING.md](docs/TESTING.md) for test suite details.)*

---

## Quick Start

### Option A: Run with Docker Compose (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/your-username/VisionGuard.git
cd VisionGuard

# 2. Configure environment variables
cp .env.example .env
# Edit .env and set a secure SECRET_KEY and POSTGRES_PASSWORD

# 3. Verify trained model weights are present at ml/runs/best.pt

# 4. Build and start all services (PostgreSQL, FastAPI, React + Nginx)
docker compose up --build
```

Once running:
- **Frontend UI:** `http://localhost:3000`
- **Backend API:** `http://localhost:8000`
- **Interactive API Docs (Swagger):** `http://localhost:8000/docs`

### Option B: Run Locally Without Docker

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

---

## Detailed Installation

### Prerequisites

- **Python:** 3.12+
- **Node.js:** 20+ and **npm** 10+
- **PostgreSQL:** 16+ (or SQLite for local testing / CI)
- **Git** and optionally **Docker Desktop / Docker Engine + Compose v2**

### 1. Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Apply database migrations (after PostgreSQL is running and .env is configured)
alembic upgrade head

# Start FastAPI development server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend Setup

```bash
cd frontend

# Install Node dependencies
npm install

# Run Vite development server (default: http://localhost:5173)
npm run dev

# Or build optimized production static files
npm run build
```

---

## Environment Variables

Copy `.env.example` to `.env` before running. All configuration keys:

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `APP_NAME` | Application display name | `VisionGuard` |
| `APP_ENV` | Environment mode (`development`, `staging`, `production`) | `development` |
| `DEBUG` | Enable debug mode & verbose errors | `true` |
| `API_V1_PREFIX` | Versioned API route prefix | `/api/v1` |
| `LOG_LEVEL` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) | `INFO` |
| `BACKEND_HOST` | Uvicorn bind host | `0.0.0.0` |
| `BACKEND_PORT` | Uvicorn bind port | `8000` |
| `POSTGRES_USER` | PostgreSQL database user | `visionguard` |
| `POSTGRES_PASSWORD` | PostgreSQL database password | `changeme_strong_password` |
| `POSTGRES_DB` | PostgreSQL database name | `visionguard_db` |
| `POSTGRES_HOST` | PostgreSQL host (`localhost` locally, `db` in Docker) | `localhost` |
| `POSTGRES_PORT` | PostgreSQL TCP port | `5432` |
| `DATABASE_URL` | Full SQLAlchemy connection URI | `postgresql://visionguard:...@localhost:5432/visionguard_db` |
| `SECRET_KEY` | Cryptographic key for JWT signing | *Generate with `secrets.token_hex(32)`* |
| `ALGORITHM` | JWT signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token TTL in minutes | `60` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL in days | `7` |
| `CORS_ORIGINS` | Comma-separated allowed CORS origins | `http://localhost:3000,http://localhost:5173` |
| `MODEL_PATH` | Path to YOLOv8 `.pt` model weights | `ml/weights/best.pt` |
| `MODEL_CONFIDENCE_THRESHOLD` | Minimum detection confidence threshold `[0, 1]` | `0.25` |
| `MODEL_IOU_THRESHOLD` | NMS IoU suppression threshold `[0, 1]` | `0.45` |
| `MODEL_IMAGE_SIZE` | Target input dimension for YOLO inference | `640` |
| `DEVICE` | Compute backend (`cpu`, `cuda:0`, `mps`) | `cpu` |
| `UPLOAD_DIR` | Directory for raw uploaded images | `storage/uploads` |
| `ANNOTATED_DIR` | Directory for annotated output images | `storage/annotated` |
| `MAX_UPLOAD_SIZE_MB` | Max upload size in megabytes | `10` |
| `ALLOWED_EXTENSIONS` | Permitted upload image formats | `jpg,jpeg,png,bmp` |
| `VITE_API_BASE_URL` | Frontend API base URL | `http://localhost:8000/api/v1` |
| `VITE_APP_TITLE` | Frontend page title | `VisionGuard` |

---

## API Endpoints

Full request/response schemas and examples are documented in [docs/api-documentation.md](docs/api-documentation.md).

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | No | Root service metadata |
| `GET` | `/api/v1/health` | No | API, database, and model readiness check |
| `POST` | `/api/v1/auth/register` | No | Register a new inspector/admin user |
| `POST` | `/api/v1/auth/login` | No | Authenticate and receive access/refresh tokens |
| `POST` | `/api/v1/auth/refresh` | Refresh Token | Issue a new access token |
| `GET` | `/api/v1/auth/me` | Bearer JWT | Retrieve current user profile |
| `POST` | `/api/v1/inspections/detect` | Bearer JWT | Upload an image and run YOLOv8 defect detection |
| `POST` | `/api/v1/inspections/batch` | Bearer JWT | Upload multiple images for batch detection |
| `GET` | `/api/v1/inspections` | Bearer JWT | List inspections with pagination and filters |
| `GET` | `/api/v1/inspections/{inspection_id}` | Bearer JWT | Get inspection details and bounding boxes |
| `DELETE` | `/api/v1/inspections/{inspection_id}` | Bearer JWT | Delete inspection record and stored image files |
| `GET` | `/api/v1/inspections/{inspection_id}/image/original` | Bearer JWT | Fetch raw uploaded image |
| `GET` | `/api/v1/inspections/{inspection_id}/image/annotated` | Bearer JWT | Fetch annotated image with bounding boxes |
| `GET` | `/api/v1/analytics/summary` | Bearer JWT | Overall pass/fail rates and defect statistics |
| `GET` | `/api/v1/analytics/trends` | Bearer JWT | Time-series defect frequency counts |
| `GET` | `/api/v1/model/info` | Bearer JWT | Active model metadata, classes, and thresholds |

---

## Project Directory Structure

```text
VisionGuard/
├── .github/
│   └── workflows/
│       └── ci.yml                 # GitHub Actions CI (backend tests + frontend build)
├── backend/
│   ├── app/
│   │   ├── api/                   # FastAPI routers (auth, inspections, analytics, health)
│   │   ├── models/                # SQLAlchemy ORM models
│   │   ├── schemas/               # Pydantic request/response schemas
│   │   ├── services/              # Inference, storage, and auth business logic
│   │   ├── utils/                 # Image utilities and security helpers
│   │   ├── config.py              # Environment configuration via pydantic-settings
│   │   ├── database.py            # SQLAlchemy engine and session management
│   │   └── main.py                # FastAPI application entrypoint
│   ├── alembic/                   # Database migration scripts
│   ├── tests/                     # Pytest unit and integration tests
│   ├── Dockerfile                 # Backend container definition
│   └── requirements.txt           # Python dependencies
├── datasets/
│   └── raw/.gitkeep               # Placeholder for raw NEU-DET dataset
├── docs/
│   ├── api-documentation.md       # REST API reference
│   ├── architecture.md            # System architecture & ER diagrams
│   ├── dataset.md                 # NEU-DET dataset documentation
│   ├── deployment.md              # Local, Docker & cloud deployment guide
│   ├── interview-preparation.md   # Technical Q&A and project pitches
│   ├── learning-guide.md          # Comprehensive ML, CV & full-stack guide
│   ├── model-training.md          # YOLOv8 training & Colab instructions
│   └── progress.md                # Phase 1 progress tracker
├── frontend/
│   ├── src/                       # React + TypeScript application source
│   ├── Dockerfile                 # Multi-stage Node 20 + Nginx build
│   ├── nginx.conf                 # SPA routing and caching config
│   └── package.json               # Frontend dependencies and scripts
├── ml/
│   ├── configs/                   # YOLO dataset YAML configurations
│   ├── notebooks/                 # Google Colab training notebooks
│   ├── scripts/                   # Annotation conversion, training & evaluation scripts
│   └── weights/                   # Trained .pt/.onnx weights (gitignored)
├── storage/
│   ├── uploads/.gitkeep           # Uploaded raw images
│   └── annotated/.gitkeep         # Annotated inspection outputs
├── .env.example                   # Environment template
├── .gitignore                     # Git ignore rules
├── docker-compose.yml             # Multi-container orchestration
├── LICENSE                        # MIT License
└── README.md                      # Project documentation
```

---

## Training Instructions

1. **Download NEU-DET** and place the extracted dataset under `datasets/raw/`.
2. **Convert Pascal VOC XML annotations to YOLO TXT format** and perform a stratified `70/20/10` train/val/test split into `datasets/processed/`.
3. **Train YOLOv8n** (locally on GPU or via Google Colab):
   ```bash
   yolo detect train \
     data=ml/configs/neu_det.yaml \
     model=yolov8n.pt \
     epochs=100 \
     imgsz=640 \
     batch=16 \
     patience=20
   ```
4. **Copy the best checkpoint** (`runs/detect/train/weights/best.pt`) to `ml/weights/best.pt`.

Detailed step-by-step commands, hyperparameters, and Google Colab instructions are provided in [docs/model-training.md](docs/model-training.md).

---

## Deployment Guide Summary

VisionGuard supports multiple deployment topologies:

- **Docker Compose:** Full local or single-VM stack (`frontend` on `:3000`, `backend` on `:8000`, `db` on `:5432`).
- **Cloud Split Deployment:**
  - **Frontend:** Vercel (automatic Vite static builds with SPA routing).
  - **Backend:** Render (Docker or Python web service with `opencv-python-headless`).
  - **Database:** Managed PostgreSQL (Render PostgreSQL, Neon, or Supabase).

Read [docs/deployment.md](docs/deployment.md) for environment setup, cloud caveats (ephemeral filesystem vs object storage), and the production checklist.

---

## Screenshots

> *Screenshots will be added once UI implementation and model training are finalized.*

| View | Preview |
| :--- | :--- |
| **Inspection Upload & Live Detection** | *Placeholder: Upload interface with annotated bounding boxes and confidence badges* |
| **Analytics Dashboard** | *Placeholder: Defect distribution chart, pass/fail KPI cards, and trend graph* |
| **Inspection History Detail** | *Placeholder: Side-by-side raw vs annotated comparison and defect table* |

---

## Known Limitations

- **Portfolio & Educational Scope:** VisionGuard is built as an engineering portfolio and learning project. It is **not** certified for safety-critical or regulated industrial quality assurance without domain validation, calibration, and hardware integration.
- **CPU Inference Latency:** Running PyTorch YOLOv8n on CPU takes noticeably longer per frame than GPU/TensorRT inference and is suited for batch/asynchronous inspection rather than high-speed line cameras (~60+ FPS).
- **Domain Specificity:** Trained exclusively on the NEU-DET grayscale hot-rolled steel dataset (200 × 200 px); performance will degrade on unseen materials (aluminum, PCB, textiles) or drastically different lighting without fine-tuning.
- **Local Disk Storage:** Default image storage writes to local disk (`storage/uploads`, `storage/annotated`), which is non-persistent on ephemeral PaaS containers (such as Render free tier) unless backed by S3/Cloudflare R2 or persistent volumes.

---

## Future Enhancements

- [ ] Export weights to **ONNX Runtime** / **TensorRT** for 2–5× faster CPU/GPU inference.
- [ ] Integrate **S3 / MinIO / Cloudflare R2** object storage for stateless cloud deployments.
- [ ] Support **real-time RTSP / webcam video stream** defect inspection via WebSockets.
- [ ] Add **active learning feedback loop** allowing inspectors to correct false positives/negatives and export new training labels.
- [ ] Implement **PDF inspection report generation** for QA audit compliance.
- [ ] Add **Grad-CAM / Explainability overlays** and **Prometheus + Grafana** inference monitoring.

---

## Contributing

Contributions, bug reports, and documentation improvements are welcome!

1. Fork the repository.
2. Create a feature branch (`git checkout -b feature/your-feature`).
3. Commit your changes with clear messages.
4. Push to your fork and open a Pull Request against `main`.

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## Acknowledgments

- **NEU-DET Dataset:** Provided by the Northeastern University (NEU) Surface Defect Database team:
  > K. Song and Y. Yan, *"A noise robust method based on completed local binary patterns for hot-rolled steel strip surface defects,"* Applied Surface Science, vol. 285, pp. 858–864, Nov. 2013.
  >
  > Y. He, K. Song, Q. Meng, and Y. Yan, *"An End-to-End Steel Surface Defect Detection Approach via Fusing Multiple Hierarchical Features,"* IEEE Transactions on Instrumentation and Measurement, vol. 69, no. 4, pp. 1493–1504, Apr. 2020.
- **Ultralytics** for the YOLOv8 framework.
- **FastAPI** and **React** open-source ecosystems.
