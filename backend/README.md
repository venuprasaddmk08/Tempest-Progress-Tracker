# Tempest Progress Tracker — Backend

> Digital Attendance and Productivity Tracker for Students.
> Backend-only. Built with **Python · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL / SQLite · pytest**.

---

## Stack choice rationale

| Concern | Choice | Reason |
|---|---|---|
| Framework | FastAPI | Async-native, automatic OpenAPI, Pydantic validation, excellent DI |
| ORM | SQLAlchemy 2 (async) | Mature, type-safe, supports PostgreSQL and SQLite |
| Migrations | Alembic | First-class SQLAlchemy integration, forward-only approach |
| Validation | Pydantic v2 | Fast, Python-typed schemas; shared between API and internal layers |
| Auth | python-jose + passlib | Industry-standard JWT + bcrypt; no external auth service dependency |
| Tests | pytest + pytest-asyncio + httpx | Async-first, full ASGI integration testing without a live server |
| DB (prod) | PostgreSQL (asyncpg driver) | Reliable, constraint-enforcing, concurrent-write-safe |
| DB (dev/test) | SQLite (aiosqlite driver) | Zero-setup, runs in CI without additional services |

---

## Folder structure

```
backend/
├── app/
│   ├── main.py                  — FastAPI app factory, middleware, lifespan
│   ├── core/
│   │   ├── config.py            — Env-var settings (pydantic-settings)
│   │   ├── database.py          — Async engine, session factory, Base model
│   │   ├── errors.py            — Unified JSON error envelope + handlers
│   │   └── logging.py           — Structured JSON logging + request_id context
│   ├── dependencies/
│   │   └── db.py                — get_db() FastAPI dependency
│   ├── models/                  — SQLAlchemy ORM models (added per phase)
│   ├── schemas/                 — Pydantic request/response schemas
│   ├── routers/
│   │   └── health.py            — /health/live and /health/ready endpoints
│   ├── services/                — Business logic (stateless service functions)
│   ├── repositories/            — Data-access helpers (where abstraction helps)
│   └── background_jobs/         — Idempotent background tasks (leave expiry etc.)
├── migrations/
│   ├── env.py                   — Alembic async driver (reads DATABASE_URL)
│   ├── script.py.mako           — Migration script template
│   └── versions/                — Generated migration files
├── tests/
│   ├── conftest.py              — Shared fixtures: engine, session, async client
│   └── test_foundation.py       — Phase 01 acceptance tests
├── alembic.ini                  — Alembic config (URL set via env.py, not here)
├── pyproject.toml               — pytest + ruff config
├── requirements.txt             — Python dependencies
└── .env.example                 — Environment variable template (copy to .env)
```

---

## Module → requirement mapping

| Backend module | Functional requirement |
|---|---|
| `auth` (phase 03) | Student/teacher registration, login, OTP forgot-password, JWT |
| `models/user` | Student (S######) and teacher (T######) accounts |
| `models/class_` | Class creation, invitations, student enrolment |
| `models/timetable` | 8 teaching periods + lunch, weekly scheduling |
| `models/attendance` | Per-period attendance records, shortage formula |
| `models/leave` | Leave request workflow (10 h respond → 2 h review → 24 h max) |
| `models/exam` | Exam records, marks, assignment submissions |
| `services/analytics` | Attendance %, shortage calculator, dashboard aggregates |
| `background_jobs/leave_expiry` | Idempotent 24-hour leave lifecycle sweep |
| `routers/notifications` | In-app notifications and reminder delivery |

---

## API conventions

- **Prefix**: `/api/v1`
- **Auth**: Bearer JWT (`Authorization: Bearer <token>`)
- **Pagination**: `?page=1&page_size=20` (max 100)
- **Timestamps**: ISO 8601 UTC in storage; `+05:30` offset on display if requested
- **IDs**: Public student IDs `S######`, teacher IDs `T######`; internal UUIDs never exposed directly
- **Versioning**: Breaking changes get a new prefix (`/api/v2`); `/api/v1` is deprecated with a `Deprecation` response header

**Error envelope:**
```json
{
  "error": {
    "code": "SNAKE_CASE_CODE",
    "message": "Human-readable description.",
    "request_id": "uuid",
    "details": [{"field": "email", "message": "value is not a valid email address"}]
  }
}
```

---

## Setup — development

```bash
# 1. Clone
git clone https://github.com/venuprasaddmk08/Tempest-Progress-Tracker.git
cd Tempest-Progress-Tracker

# 2. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. Configure environment
cp backend/.env.example backend/.env
# Edit backend/.env — set SECRET_KEY and any other values

# 5. Apply migrations (or let the dev server auto-create tables)
cd backend
alembic upgrade head

# 6. Start development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## Setup — production

```bash
# Set environment variables (do NOT use .env in production containers)
export APP_ENV=production
export DATABASE_URL=postgresql+asyncpg://user:password@host:5432/tempest
export SECRET_KEY=<32-byte hex secret>
export CORS_ORIGINS=https://yourdomain.com
# ... other mail / job variables

cd backend
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## Running tests

```bash
cd backend
pytest -v
```

Tests use an isolated SQLite database (`tempest_test.db`) and require no live external services or real credentials.

---

## API documentation

Once the server is running:

- **Swagger UI**: http://localhost:8000/api/v1/docs
- **ReDoc**: http://localhost:8000/api/v1/redoc
- **OpenAPI JSON**: http://localhost:8000/api/v1/openapi.json

---

## Migration commands

```bash
cd backend

# Create a new migration (after adding/changing models)
alembic revision --autogenerate -m "describe the change"

# Apply all pending migrations
alembic upgrade head

# Roll back one step
alembic downgrade -1

# Show current revision
alembic current
```

---

## Leave workflow — documented interpretation

The source document specifies both a 24-hour expiry and a "10 hours to respond, then 2-hour review" rule. The implemented interpretation:

1. Teacher has **10 hours** to approve or reject after the leave is submitted.
2. If approved, a **2-hour review window** follows during which the decision can be revised.
3. The entire leave lifecycle expires at **24 hours** from submission regardless of state.
4. The background job sweeps every 15 minutes (configurable via `LEAVE_EXPIRY_CRON`).

---

## Timetable — documented interpretation

The source document lists 8 teaching periods and a lunch interval. Even though a "board divided into 10 hours" is also mentioned, the prompts preserve only the **explicitly listed** period times. No additional periods are invented.
