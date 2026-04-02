"""SubGuard — FastAPI application entry point.

Multi-jurisdictional subscription cancellation compliance SaaS.
"""

import logging

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from subguard import __version__
from subguard.config import get_settings
from subguard.api.v1 import api_v1_router

settings = get_settings()

logging.basicConfig(
    level=logging.DEBUG if settings.environment == "development" else logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

app = FastAPI(
    title="SubGuard API",
    description=(
        "Multi-jurisdictional subscription cancellation compliance. "
        "Covers ROSCA, FTC Section 5, 27 US state laws, EU Consumer Rights Directive, GDPR, "
        "UK DMCCA, Visa & Mastercard subscription rules."
    ),
    version=__version__,
    docs_url="/docs" if settings.environment == "development" else None,
    redoc_url="/redoc" if settings.environment == "development" else None,
)

# CORS — strict per-environment origins
ALLOWED_ORIGINS = {
    "development": ["http://localhost:3000", "http://localhost:5173"],
    "staging": ["https://app-staging.subguard.io"],
    "production": ["https://app.subguard.io"],
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS.get(settings.environment, []),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
    max_age=3600,
)


# Security headers middleware
@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


app.include_router(api_v1_router)


@app.get("/")
async def root():
    return {
        "name": "SubGuard",
        "version": __version__,
        "description": "Subscription cancellation compliance",
        "docs": "/docs" if settings.environment == "development" else None,
        "disclaimer": (
            "SubGuard is a compliance automation tool, not legal advice. "
            "Consult qualified legal counsel for jurisdiction-specific guidance."
        ),
    }
