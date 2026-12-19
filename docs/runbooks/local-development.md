# Local Development Runbook

## Prerequisites

- Node.js `>= 20.0.0` and npm `>= 10.0.0`
- Python `>= 3.12` (recommended for Docker/production; note local host runs Python 3.14)
- Optional: Docker & Docker Compose for PostgreSQL 16 + Redis 7

## 1. Environment Setup

```bash
cp .env.example .env
```

Fill local secrets (`JWT_SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, `DATABASE_URL`). Never commit `.env`.

## 2. Backend (`apps/api`)

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API health check: `http://localhost:8000/api/v1/health`

## 3. Worker (`apps/worker`)

Requires Redis running on `CELERY_BROKER_URL`:

```powershell
cd apps/worker
celery -A app.celery_app worker --loglevel=info
```

## 4. Frontend (`apps/web`)

From repository root:

```powershell
npm install
npm run dev:web
```

Web app: `http://localhost:3000`

## 5. Tests

```powershell
# Backend
cd apps/api
pytest

# Frontend typecheck & build
npm run typecheck:web
npm run build:web
```
