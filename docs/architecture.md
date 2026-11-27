# VisionGuard System Architecture

## 1. Overview

VisionGuard follows a **decoupled three-tier client–server architecture** designed for clean separation of concerns between presentation, REST API orchestration + ML inference, and relational persistence:

1. **Presentation Layer (React SPA + Nginx):** Handles image uploads, authentication flows, bounding-box inspection visualization, historical filtering, and analytics dashboards.
2. **Application & Inference Layer (FastAPI + YOLOv8n):** Validates requests via Pydantic schemas, enforces JWT authentication, runs Ultralytics YOLOv8n object detection, renders annotated output images with OpenCV, and orchestrates persistence.
3. **Data & Artifact Layer (PostgreSQL 16 + File Storage):** Stores relational user accounts, inspection metadata, and individual defect bounding-box records in PostgreSQL, while persisting original and annotated images in `storage/uploads/` and `storage/annotated/`.

---

## 2. Component Diagram

```mermaid
flowchart TB
    subgraph Client["Client Tier"]
        Browser["Web Browser (React 18 + TypeScript + Tailwind)"]
    end

    subgraph Edge["Web Serving Tier"]
        Nginx["Nginx Static Server & SPA Router (:3000 -> :80)"]
    end

    subgraph Backend["Application & ML Tier (FastAPI :8000)"]
        API["FastAPI Routers (/api/v1/*)"]
        Auth["Auth Service (JWT + Bcrypt)"]
        Inference["YOLOv8n Inference Service (Singleton)"]
        Annotator["OpenCV Image Annotator"]
        ORM["SQLAlchemy ORM Layer"]
    end

    subgraph Data["Persistence Tier"]
        DB[("PostgreSQL 16")]
        Uploads[("storage/uploads")]
        Annotated[("storage/annotated")]
        Weights[("ml/weights/best.pt")]
    end

    Browser -->|HTTP/HTTPS| Nginx
    Nginx -->|Serves Static Bundle| Browser
    Browser -->|REST JSON / Multipart + JWT| API
    API --> Auth
    API --> Inference
    API --> ORM
    Inference --> Weights
    Inference --> Annotator
    Annotator --> Uploads
    Annotator --> Annotated
    ORM --> DB
```

---

## 3. Data Flow

### 3.1 Authentication Flow

1. A user submits credentials (`email` and `password`) to `POST /api/v1/auth/login`.
2. FastAPI queries `users` via SQLAlchemy and verifies the plaintext password against the stored bcrypt hash.
3. On success, the Auth Service signs a short-lived **JWT Access Token** (`ACCESS_TOKEN_EXPIRE_MINUTES=60`) and a **Refresh Token** (`REFRESH_TOKEN_EXPIRE_DAYS=7`) using `SECRET_KEY` and `HS256`.
4. Protected endpoints extract the token from `Authorization: Bearer <token>` via a FastAPI dependency (`get_current_user`), validate signature/expiration, and inject the authenticated user context.

### 3.2 Defect Inspection Flow

```mermaid
sequenceDiagram
    actor U as User (React UI)
    participant A as FastAPI Router
    participant S as Storage & Validation
    participant M as YOLOv8n Engine
    participant C as OpenCV Annotator
    participant D as PostgreSQL

    U->>A: POST /api/v1/inspections/detect (Image + JWT)
    A->>A: Verify JWT & validate file extension/MIME/size
    A->>S: Save raw image to storage/uploads/{uuid}.jpg
    A->>M: Run model.predict(image, conf, iou, imgsz)
    M-->>A: Detections [(class_id, conf, x1, y1, x2, y2), ...] + latency_ms
    A->>C: Draw color-coded bounding boxes + labels
    C->>S: Save annotated image to storage/annotated/{uuid}_annotated.jpg
    A->>D: INSERT into inspections & detections (atomic transaction)
    D-->>A: Committed Inspection ID
    A-->>U: 201 Created (Inspection summary + detections + image URLs)
```

---

## 4. API Design Principles

- **URL Versioning:** All resource routes live under `/api/v1` so breaking schema changes can coexist safely in `/api/v2` without disrupting active clients.
- **Strict Schema Validation:** Request parameters and responses are declared with **Pydantic v2** models, guaranteeing automatic OpenAPI (`/docs`) generation and type safety.
- **Stateless Authentication:** FastAPI holds no server-side session state; every request carries a verifiable JWT, simplifying horizontal scaling behind a load balancer.
- **Consistent Error Envelopes:** Predictable HTTP status codes (`400`, `401`, `403`, `404`, `413`, `415`, `422`, `500`, `503`) paired with structured JSON `detail` payloads.
- **Pagination & Filtering:** Collection endpoints (`GET /api/v1/inspections`) enforce `page` and `page_size` bounds plus optional filters (`status`, `defect_class`, `start_date`, `end_date`) to prevent unbounded queries.

---

## 5. Database Schema

VisionGuard uses three normalized relational tables managed through **SQLAlchemy** and **Alembic** migrations.

```mermaid
erDiagram
    USERS ||--o{ INSPECTIONS : performs
    INSPECTIONS ||--o{ DETECTIONS : contains

    USERS {
        uuid id PK
        string email UK
        string username UK
        string full_name
        string hashed_password
        string role
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    INSPECTIONS {
        uuid id PK
        uuid user_id FK
        string original_filename
        string original_image_path
        string annotated_image_path
        int image_width
        int image_height
        string status
        int defect_count
        float confidence_threshold
        float iou_threshold
        float inference_time_ms
        string model_version
        text notes
        timestamp created_at
    }

    DETECTIONS {
        uuid id PK
        uuid inspection_id FK
        int class_id
        string class_name
        float confidence
        float bbox_x1
        float bbox_y1
        float bbox_x2
        float bbox_y2
        float area_px
        string severity
    }
```

### Key Integrity Rules

- **Cascade Deletion:** Deleting an `inspections` row cascades (`ON DELETE CASCADE`) to all child `detections` rows, while the service handler simultaneously deletes corresponding image files from disk.
- **Indexing:** Composite/B-tree indexes on `inspections(user_id, created_at DESC)`, `inspections(status)`, and `detections(class_name)` keep history queries and analytics aggregations fast.
- **Pass/Fail Derivation:** `status` is `"fail"` if `defect_count > 0` above the configured `confidence_threshold`; otherwise `"pass"`.

---

## 6. ML Pipeline Architecture

```mermaid
flowchart LR
    Raw["Raw NEU-DET (XML + 200x200 Grayscale)"] --> Convert["XML to YOLO TXT Converter"]
    Convert --> Split["Stratified Split (70% Train / 20% Val / 10% Test)"]
    Split --> Train["YOLOv8n Fine-Tuning (COCO Weights)"]
    Train --> Eval["Validation & Test Evaluation (mAP50, mAP50-95)"]
    Eval --> Weights["Export best.pt to ml/weights/"]
    Weights --> Loader["FastAPI Startup Singleton Loader"]
    Loader --> Predict["Inference + NMS + OpenCV Box Rendering"]
```

### Inference Optimization Choices

- **Singleton Model Loading:** `best.pt` is loaded **once** during FastAPI application lifespan startup (not per HTTP request), avoiding repeated disk I/O and PyTorch graph initialization overhead.
- **Thread-Pool Offloading:** Synchronous PyTorch/Ultralytics `.predict()` calls should run inside FastAPI's worker thread pool (`def` endpoint or `run_in_threadpool`) rather than blocking the `asyncio` event loop.
- **Configurable Thresholds:** Default confidence (`0.25`) and NMS IoU (`0.45`) come from environment variables and can be overridden per inspection request within `[0.05, 0.95]`.

---

## 7. Security Architecture

| Threat / Area | Mitigation |
| :--- | :--- |
| **Password Storage** | Salted `bcrypt` hashing via `passlib`; plaintext passwords are never logged or stored. |
| **Token Forgery** | HMAC-SHA256 (`HS256`) JWTs signed with high-entropy `SECRET_KEY`; short-lived access tokens + refresh rotation. |
| **Malicious File Uploads** | Strict allowlist (`jpg,jpeg,png,bmp`), file-size cap (`MAX_UPLOAD_SIZE_MB=10`), magic-byte/OpenCV decode check, and UUID filename renaming to block path traversal (`../`). |
| **Cross-Origin Abuse** | Explicit `CORS_ORIGINS` allowlist instead of wildcard `*` in production. |
| **SQL Injection** | Parameterized SQL queries enforced automatically via SQLAlchemy ORM. |
| **Secret Exposure** | `.env` excluded via `.gitignore`; non-sensitive template documented in `.env.example`. |

---

## 8. Deployment Topology

- **Local / Single-Host (Docker Compose):**
  - `db` (`postgres:16-alpine`) on internal bridge network `visionguard-net` with `postgres_data` named volume.
  - `backend` (Python 3.12 + Uvicorn) connected to `db` via `service_healthy` check, persisting uploads/annotated images/weights in Docker volumes.
  - `frontend` (`node:20-alpine` build -> `nginx:alpine`) serving static assets and handling SPA fallback routing on port `3000`.
- **Managed Cloud Split:**
  - **Vercel** hosts the compiled Vite React bundle at global edge nodes.
  - **Render** runs the FastAPI + YOLOv8 container or Python service.
  - **Managed PostgreSQL** hosts relational tables over TLS.
  - *(Note: For multi-replica or ephemeral cloud backends, replace local disk storage with S3-compatible object storage such as AWS S3 or Cloudflare R2.)*
