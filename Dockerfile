# ── Python API ──
FROM python:3.12-slim

# System deps for asyncpg, bcrypt, weasyprint
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONPATH=/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY faircancel/ ./faircancel/
COPY alembic/ ./alembic/
COPY alembic.ini ./

# Non-root user
RUN useradd -r -s /bin/false faircancel && chown -R faircancel:faircancel /app
USER faircancel

EXPOSE 8000

# Production: gunicorn with uvicorn workers
CMD ["gunicorn", "faircancel.main:app", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
