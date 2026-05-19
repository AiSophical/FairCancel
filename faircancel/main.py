"""FairCancel — FastAPI application entry point.

Multi-jurisdictional subscription cancellation compliance SaaS.
"""

import logging

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from faircancel import __version__
from faircancel.config import get_settings
from faircancel.api.v1 import api_v1_router

settings = get_settings()

logging.basicConfig(
    level=logging.DEBUG if settings.environment == "development" else logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

app = FastAPI(
    title="FairCancel API",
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
    "staging": ["https://app-staging.faircancel.com"],
    "production": [
        "https://faircancel.com",
        "https://www.faircancel.com",
        "https://app.faircancel.com",
    ],
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS.get(settings.environment, []),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
    max_age=3600,
)


# Request body size limit — defense-in-depth (nginx also enforces 1MB)
MAX_BODY_SIZE = 1_048_576  # 1 MB


@app.middleware("http")
async def limit_request_body(request: Request, call_next) -> Response:
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_BODY_SIZE:
        return JSONResponse(
            status_code=413,
            content={"detail": "Request body too large"},
        )
    return await call_next(request)


# Security headers middleware — comprehensive coverage
@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    # Standard security headers (all environments)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["X-DNS-Prefetch-Control"] = "off"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    # Remove server version disclosure
    if "server" in response.headers:
        del response.headers["server"]
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains; preload"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' https://js.stripe.com; "
            "frame-src https://js.stripe.com; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self' https://api.stripe.com;"
        )
    return response


app.include_router(api_v1_router)


@app.get("/")
async def root():
    resp = {
        "name": "FairCancel",
        "description": "Subscription cancellation compliance",
        "disclaimer": (
            "FairCancel is a compliance automation tool, not legal advice. "
            "Consult qualified legal counsel for jurisdiction-specific guidance."
        ),
    }
    # Only expose version and docs URL in development — prevent info disclosure
    if settings.environment == "development":
        resp["version"] = __version__
        resp["docs"] = "/docs"
    return resp
