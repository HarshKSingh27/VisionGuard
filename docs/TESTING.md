# VisionGuard — Testing Guide & Verification Matrix

## 1. Backend Automated Tests (`pytest`)

Run from `backend/`:

```bash
python -m pytest tests/ -v --tb=short
```

### Test Suites
- `tests/test_auth.py` (6 tests): user registration, duplicate email `409`, login, wrong password `401`, `/api/auth/me` authenticated & unauthenticated.
- `tests/test_inspections.py` (6 tests): unauthenticated `401`, empty history, invalid file type `400`, non-trailing-slash `/api/inspections?page=1&limit=10` & `POST /api/inspections` (no `307` redirect), protected dashboard/model routes & invalid JWT `401`.
- `tests/test_ml_service.py` (6 tests): `ml/runs/best.pt` loading & metadata, real defect detection on `datasets/crazing_135.jpg` with bounding-box bounds & timing breakdown, confidence threshold monotonicity, clean-image DB persistence, corrupted image `400` handling, and `ModelNotLoadedError`.
- `tests/test_e2e_reports_dashboard.py` (1 test): full end-to-end flow from image upload -> YOLO inference -> DB persistence -> history filtering (`per_page`, `defect_class`, `status`, `date_from`/`date_to`) -> dashboard summary/distribution/trends/recent/confidence-summary -> PDF report download (`%PDF-`) -> cross-user `403` isolation -> clean deletion.

---

## 2. Database Migration Verification (`alembic`)

Verify clean schema migration from `backend/`:

```bash
alembic upgrade head
```

---

## 3. Frontend Automated Tests, Lint & Build

Run from `frontend/`:

```bash
npm test
npm run lint
npm run build
```

- `src/test/App.test.jsx` (6 tests): unauthenticated redirect to `/login`, `/register` rendering, `404` route, authenticated dashboard KPI rendering, Axios Bearer token attachment & malformed token filtering, and `/inspections` navigation without login redirect.
