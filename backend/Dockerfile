# ── Tempest Progress Tracker — Backend Dockerfile ─────────────────────────
# Multi-stage build: builder installs deps, final image is lean.
#
# Build:   docker build -t tempest-backend -f backend/Dockerfile backend/
# Run:     docker run --env-file .env -p 8000:8000 tempest-backend
# ──────────────────────────────────────────────────────────────────────────

# ── Stage 1: builder ──────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /app

# Install build deps needed by some packages (argon2-cffi, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Stage 2: runtime ──────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Non-root user for least-privilege execution
RUN useradd --no-create-home --shell /bin/false tempest

WORKDIR /app

# Copy installed packages from builder stage
COPY --from=builder /install /usr/local

# Copy application source
COPY . .

# Ensure alembic.ini and migrations are present
# (they are part of the repo — no special copy needed)

# Expose API port
EXPOSE 8000

USER tempest

# Run database migrations then start the API server.
# In production, consider running migrations as a separate init container
# or one-shot job before scaling the API pods.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 2"]

