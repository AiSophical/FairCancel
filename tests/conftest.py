"""Pytest configuration and shared fixtures."""

import os

# Force development mode for tests
os.environ["ENVIRONMENT"] = "development"
os.environ["AUDIT_HMAC_SECRET"] = "test-secret"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["DATABASE_URL_SYNC"] = "sqlite://"
os.environ["RATE_LIMIT_BACKEND"] = "memory"

# Register PostgreSQL type compilers for SQLite so models work in tests
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(type_, compiler, **kw):
    return "VARCHAR(36)"
