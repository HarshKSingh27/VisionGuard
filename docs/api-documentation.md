# VisionGuard REST API Documentation

## 1. Overview & Base URL

- **Local Base URL:** `http://localhost:8000`
- **API Version Prefix:** `/api/v1`
- **Interactive OpenAPI Docs (Swagger UI):** `http://localhost:8000/docs`
- **ReDoc Specification:** `http://localhost:8000/redoc`

All JSON request and response bodies use `application/json; charset=utf-8` unless uploading image files (`multipart/form-data`) or downloading binary image files (`image/jpeg`, `image/png`).

---

## 2. Authentication Flow

VisionGuard uses **JWT Bearer Authentication**:

1. **Register** via `POST /api/v1/auth/register` (or log in with an existing account).
2. **Authenticate** via `POST /api/v1/auth/login` to receive an `access_token` (60 min) and `refresh_token` (7 days).
3. **Include the Access Token** in every protected request header:
   ```http
   Authorization: Bearer <access_token>
   ```
4. **Refresh** an expired access token without re-entering credentials via `POST /api/v1/auth/refresh`.

---

## 3. Standard Error Codes & Format

Errors follow FastAPI's JSON structure:

```json
{
  "detail": "Human-readable description of what failed."
}
```

| HTTP Status | Meaning | Typical Causes |
| :---: | :--- | :--- |
| `400` | Bad Request | Invalid query parameter, corrupted image, or malformed payload |
| `401` | Unauthorized | Missing, expired, or invalid JWT access/refresh token, or wrong password |
| `403` | Forbidden | Attempting to access/delete another user's inspection without admin privileges |
| `404` | Not Found | Inspection ID or image file does not exist |
| `409` | Conflict | Email or username already registered |
| `413` | Payload Too Large | Uploaded image exceeds `MAX_UPLOAD_SIZE_MB` (default `10 MB`) |
| `415` | Unsupported Media Type | File extension/MIME type not in `ALLOWED_EXTENSIONS` (`jpg, jpeg, png, bmp`) |
| `422` | Unprocessable Entity | Pydantic schema validation failure (e.g., `confidence` outside `[0.05, 0.95]`) |
| `503` | Service Unavailable | Model weights not loaded or database connection unreachable |

---

## 4. System & Health Endpoints

### `GET /`

Returns basic service metadata.

- **Auth Required:** No
- **Response (`200 OK`):**

```json
{
  "name": "VisionGuard",
  "version": "1.0.0",
  "docs_url": "/docs",
  "health_url": "/api/v1/health"
}
```

---

### `GET /api/v1/health`

Checks application liveness, PostgreSQL connectivity, and YOLOv8 model readiness.

- **Auth Required:** No
- **Response (`200 OK`):**

```json
{
  "status": "healthy",
  "environment": "development",
  "database": "connected",
  "model_loaded": true,
  "model_path": "ml/weights/best.pt",
  "device": "cpu"
}
```

---

## 5. Authentication Endpoints

### `POST /api/v1/auth/register`

Creates a new user account.

- **Auth Required:** No
- **Request Body:**

```json
{
  "email": "inspector@visionguard.io",
  "username": "qa_inspector_1",
  "full_name": "Alex Rivera",
  "password": "StrongPassword!2024"
}
```

- **Response (`201 Created`):**

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "inspector@visionguard.io",
  "username": "qa_inspector_1",
  "full_name": "Alex Rivera",
  "role": "inspector",
  "is_active": true,
  "created_at": "2024-11-20T10:15:30Z"
}
```

---

### `POST /api/v1/auth/login`

Authenticates credentials and issues JWT access and refresh tokens.

- **Auth Required:** No
- **Request Body:**

```json
{
  "email": "inspector@visionguard.io",
  "password": "StrongPassword!2024"
}
```

- **Response (`200 OK`):**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "inspector@visionguard.io",
    "username": "qa_inspector_1",
    "role": "inspector"
  }
}
```

---

### `POST /api/v1/auth/refresh`

Issues a new access token from a valid refresh token.

- **Auth Required:** Valid refresh token
- **Request Body:**

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

- **Response (`200 OK`):**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

---

### `GET /api/v1/auth/me`

Returns the profile of the currently authenticated user.

- **Auth Required:** Bearer JWT
- **Response (`200 OK`):**

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "inspector@visionguard.io",
  "username": "qa_inspector_1",
  "full_name": "Alex Rivera",
  "role": "inspector",
  "is_active": true,
  "created_at": "2024-11-20T10:15:30Z"
}
```

---

## 6. Inspection & Defect Detection Endpoints

### `POST /api/v1/inspections/detect`

Uploads a single steel surface image, runs YOLOv8n defect detection, draws annotated bounding boxes, stores artifacts, and saves the inspection record to PostgreSQL.

- **Auth Required:** Bearer JWT
- **Content-Type:** `multipart/form-data`
- **Form / Query Parameters:**
  - `file` *(required)*: Image file (`.jpg`, `.jpeg`, `.png`, `.bmp`)
  - `confidence` *(optional, float, default `0.25`)*: Override confidence threshold (`0.05`–`0.95`)
  - `iou` *(optional, float, default `0.45`)*: Override NMS IoU threshold (`0.10`–`0.95`)
  - `notes` *(optional, string)*: Operator notes (e.g., `"Coil #A-42, Shift 2"`)
- **Example cURL:**

```bash
curl -X POST "http://localhost:8000/api/v1/inspections/detect?confidence=0.30" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@sample_strip.jpg" \
  -F "notes=Batch 104 inspection"
```

- **Response (`201 Created`):**

```json
{
  "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "original_filename": "sample_strip.jpg",
  "image_width": 200,
  "image_height": 200,
  "status": "fail",
  "defect_count": 2,
  "confidence_threshold": 0.30,
  "iou_threshold": 0.45,
  "inference_time_ms": 48.7,
  "model_version": "yolov8n-neudet-v1",
  "notes": "Batch 104 inspection",
  "original_image_url": "/api/v1/inspections/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d/image/original",
  "annotated_image_url": "/api/v1/inspections/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d/image/annotated",
  "detections": [
    {
      "id": "11223344-5566-7788-99aa-bbccddeeff00",
      "class_id": 5,
      "class_name": "scratches",
      "confidence": 0.89,
      "bbox_x1": 42.5,
      "bbox_y1": 10.0,
      "bbox_x2": 68.2,
      "bbox_y2": 188.4,
      "area_px": 4584.9,
      "severity": "high"
    },
    {
      "id": "22334455-6677-8899-aabb-ccddeeff0011",
      "class_id": 1,
      "class_name": "inclusion",
      "confidence": 0.64,
      "bbox_x1": 120.0,
      "bbox_y1": 74.0,
      "bbox_x2": 146.0,
      "bbox_y2": 110.0,
      "area_px": 936.0,
      "severity": "medium"
    }
  ],
  "created_at": "2024-11-20T11:02:14Z"
}
```

---

### `POST /api/v1/inspections/batch`

Uploads multiple images (up to e.g. 20 files per request) and returns inspection summaries for each image.

- **Auth Required:** Bearer JWT
- **Content-Type:** `multipart/form-data`
- **Form Fields:** `files` (repeated image files), optional `confidence`, `iou`
- **Response (`201 Created`):**

```json
{
  "total_processed": 2,
  "passed": 1,
  "failed": 1,
  "results": [
    {
      "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
      "original_filename": "strip_01.jpg",
      "status": "fail",
      "defect_count": 2,
      "inference_time_ms": 48.7
    },
    {
      "id": "3c6d8e1a-2f4b-4a9e-8c1d-9a0b1c2d3e4f",
      "original_filename": "strip_02.jpg",
      "status": "pass",
      "defect_count": 0,
      "inference_time_ms": 44.1
    }
  ]
}
```

---

### `GET /api/v1/inspections`

Retrieves paginated inspection history for the authenticated user (or all users for `admin`).

- **Auth Required:** Bearer JWT
- **Query Parameters:**
  - `page` (int, default `1`)
  - `page_size` (int, default `20`, max `100`)
  - `status` (`pass` | `fail`)
  - `defect_class` (e.g., `scratches`, `crazing`, `inclusion`, `patches`, `pitted_surface`, `rolled-in_scale`)
  - `start_date` / `end_date` (ISO 8601 timestamps)
- **Response (`200 OK`):**

```json
{
  "items": [
    {
      "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
      "original_filename": "sample_strip.jpg",
      "status": "fail",
      "defect_count": 2,
      "inference_time_ms": 48.7,
      "annotated_image_url": "/api/v1/inspections/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d/image/annotated",
      "created_at": "2024-11-20T11:02:14Z"
    }
  ],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

---

### `GET /api/v1/inspections/{inspection_id}`

Fetches full inspection metadata and all detected defect bounding boxes.

- **Auth Required:** Bearer JWT
- **Response (`200 OK`):** Same schema as `POST /api/v1/inspections/detect`.

---

### `DELETE /api/v1/inspections/{inspection_id}`

Deletes an inspection record, cascades to its `detections` rows, and removes original/annotated images from disk.

- **Auth Required:** Bearer JWT (owner or `admin`)
- **Response (`204 No Content`):** Empty body.

---

### `GET /api/v1/inspections/{inspection_id}/image/original`
### `GET /api/v1/inspections/{inspection_id}/image/annotated`

Streams the raw uploaded image or the OpenCV-annotated image.

- **Auth Required:** Bearer JWT
- **Response (`200 OK`):** Binary image bytes (`Content-Type: image/jpeg` or `image/png`).

---

## 7. Analytics & Model Endpoints

### `GET /api/v1/analytics/summary`

Returns aggregated inspection metrics and per-class defect counts.

- **Auth Required:** Bearer JWT
- **Response (`200 OK`):**

```json
{
  "total_inspections": 150,
  "passed_count": 58,
  "failed_count": 92,
  "pass_rate_percent": 38.67,
  "total_defects_detected": 214,
  "avg_confidence": 0.76,
  "avg_inference_time_ms": 51.3,
  "defects_by_class": {
    "crazing": 28,
    "inclusion": 46,
    "patches": 31,
    "pitted_surface": 22,
    "rolled-in_scale": 34,
    "scratches": 53
  }
}
```

---

### `GET /api/v1/analytics/trends`

Returns daily or weekly inspection and defect frequency series for dashboard charts.

- **Auth Required:** Bearer JWT
- **Query Parameters:**
  - `days` (int, default `30`, range `1`–`365`)
- **Response (`200 OK`):**

```json
{
  "period_days": 30,
  "series": [
    {
      "date": "2024-11-19",
      "inspections": 18,
      "passed": 7,
      "failed": 11,
      "defects_detected": 24
    },
    {
      "date": "2024-11-20",
      "inspections": 22,
      "passed": 9,
      "failed": 13,
      "defects_detected": 29
    }
  ]
}
```

---

### `GET /api/v1/model/info`

Returns metadata and active thresholds for the loaded YOLOv8 model.

- **Auth Required:** Bearer JWT
- **Response (`200 OK`):**

```json
{
  "model_name": "YOLOv8n (NEU-DET Fine-Tuned)",
  "weights_path": "ml/weights/best.pt",
  "device": "cpu",
  "input_size": 640,
  "default_confidence_threshold": 0.25,
  "default_iou_threshold": 0.45,
  "num_classes": 6,
  "classes": [
    "crazing",
    "inclusion",
    "patches",
    "pitted_surface",
    "rolled-in_scale",
    "scratches"
  ]
}
```
