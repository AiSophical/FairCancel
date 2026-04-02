# ── Stage 1: Frontend build ──
FROM node:20-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python API ──
FROM python:3.12-slim AS api

# System deps for asyncpg, bcrypt, weasyprint
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY subguard/ ./subguard/
COPY alembic/ ./alembic/
COPY alembic.ini ./

# Copy frontend build into static directory
COPY --from=frontend /app/frontend/dist ./static/

# Non-root user
RUN useradd -r -s /bin/false subguard && chown -R subguard:subguard /app
USER subguard

EXPOSE 8000

# Production: gunicorn with uvicorn workers
CMD ["gunicorn", "subguard.main:app", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
