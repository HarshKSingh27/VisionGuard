# VisionGuard Deployment Guide

This guide covers running VisionGuard in local development, containerized Docker Compose environments, and cloud deployments (Vercel for Frontend, Render for Backend, and Managed PostgreSQL).

---

## 1. Local Development (Without Docker)

### Prerequisites

- Python `3.12+`
- Node.js `20+`
- PostgreSQL `16+` (or SQLite for rapid local testing)
- Trained weights placed at `ml/weights/best.pt`

### Setup Steps

1. **Create `.env` from template:**
   ```bash
   cp .env.example .env
   ```
   Update `SECRET_KEY`, `DATABASE_URL` (using `localhost`), and `CORS_ORIGINS=http://localhost:5173,http://localhost:3000`.

2. **Start PostgreSQL and run migrations:**
   ```bash
   cd backend
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

3. **Start the React Vite dev server:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

4. Access the app at `http://localhost:5173` and Swagger API docs at `http://localhost:8000/docs`.

---

## 2. Docker Compose Deployment (Recommended Self-Hosted)

`docker-compose.yml` orchestrates three services over an internal bridge network (`visionguard-net`):

- **`db`** (`postgres:16-alpine`) with persistent `postgres_data` volume and `pg_isready` health check.
- **`backend`** (FastAPI + YOLOv8n) with named volumes for uploads, annotated outputs, and model weights.
- **`frontend`** (multi-stage `node:20-alpine` -> `nginx:alpine`) serving the compiled React SPA on host port `3000`.

### Commands

```bash
# 1. Configure .env
cp .env.example .env
# Set strong POSTGRES_PASSWORD and SECRET_KEY

# 2. Build images and start detached
docker compose up --build -d

# 3. Check container health and logs
docker compose ps
docker compose logs -f backend

# 4. Run Alembic database migrations inside the backend container (if not automated in entrypoint)
docker compose exec backend alembic upgrade head

# 5. Stop containers (preserves database & storage volumes)
docker compose down

# 6. Full cleanup INCLUDING named volumes (DESTRUCTIVE)
docker compose down -v
```

> **Note on `ml/weights/best.pt`:** Because `docker-compose.yml` mounts `ml_weights:/app/ml/weights`, ensure `best.pt` is either copied into the backend image during `backend/Dockerfile` build or copied into the `ml_weights` volume (`docker cp ml/weights/best.pt visionguard-backend:/app/ml/weights/best.pt`).

---

## 3. Deploying Frontend to Vercel

1. Push your repository to GitHub.
2. In the **Vercel Dashboard**, click **Add New -> Project** and import your GitHub repo.
3. Configure project build settings:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add Environment Variables in Vercel:
   - `VITE_API_BASE_URL`: `https://<your-render-backend>.onrender.com/api/v1`
   - `VITE_APP_TITLE`: `VisionGuard`
5. **SPA Routing on Vercel:** Add a `frontend/vercel.json` rewrite rule so direct refreshes on `/history` or `/dashboard` do not 404:
   ```json
   {
     "rewrites": [
       { "source": "/(.*)", "destination": "/index.html" }
     ]
   }
   ```
6. Click **Deploy**. Copy the resulting `https://<app>.vercel.app` URL to add to your backend's `CORS_ORIGINS`.

---

## 4. Deploying Backend to Render

1. In the **Render Dashboard**, create a **New Web Service** connected to your repository.
2. Configure the service:
   - **Root Directory:** `backend` (or repo root if deploying via `backend/Dockerfile`)
   - **Runtime:** `Docker` (recommended so OpenCV system libs like `libgl1` and `libglib2.0-0` are bundled predictably) or `Python 3.12` (using `opencv-python-headless` in `requirements.txt`)
   - **Start Command (if native Python):**
     ```bash
     alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
     ```
3. Set Render **Environment Variables**:
   - `APP_ENV=production`
   - `DEBUG=false`
   - `DATABASE_URL=<Managed PostgreSQL Internal/External URL>`
   - `SECRET_KEY=<64-char random hex string>`
   - `CORS_ORIGINS=https://<your-app>.vercel.app`
   - `MODEL_PATH=ml/weights/best.pt`
   - `DEVICE=cpu`
4. **Important Storage & Memory Caveats on Render:**
   - **RAM:** PyTorch + Ultralytics + OpenCV typically require **~600–900 MB RAM** at runtime. Render's 512 MB starter/free tier may trigger OOM kills during model load or inference—use at least a **1–2 GB RAM** instance (or export to **ONNX Runtime** to reduce RAM usage dramatically).
   - **Ephemeral Filesystem:** Render containers reset local disk on redeploy/restart. Attach a **Render Persistent Disk** mounted at `/app/storage` or migrate storage to **S3 / Cloudflare R2**.

---

## 5. Managed PostgreSQL Setup

You can provision PostgreSQL via **Render PostgreSQL**, **Neon**, or **Supabase**:

1. Create a PostgreSQL 16 database instance.
2. Copy the connection URI. If the provider gives `postgres://...`, replace the scheme with `postgresql://...` for SQLAlchemy 2.x compatibility (and include `?sslmode=require` if connecting over public internet).
3. Run Alembic migrations against the production database:
   ```bash
   DATABASE_URL="postgresql://user:pass@host:5432/visionguard_db?sslmode=require" alembic upgrade head
   ```

---

## 6. Production Readiness Checklist

- [ ] `DEBUG=false` and `APP_ENV=production` set in environment.
- [ ] Cryptographically random `SECRET_KEY` generated (`python -c "import secrets; print(secrets.token_hex(32))"`).
- [ ] Strong unique `POSTGRES_PASSWORD` configured and SSL enabled for remote DB connections.
- [ ] `CORS_ORIGINS` restricted strictly to exact production frontend domain(s) (no `*`).
- [ ] `ml/weights/best.pt` bundled cleanly or fetched reliably at build/startup; verified via `GET /api/v1/health`.
- [ ] Persistent storage (Docker volume, Render Persistent Disk, or S3/R2) configured for `uploads/` and `annotated/`.
- [ ] Database automated daily backups enabled.
- [ ] HTTPS enforced on both frontend and API endpoints.
- [ ] CI pipeline (`.github/workflows/ci.yml`) green on `main`.
