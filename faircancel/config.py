"""Application configuration — loaded from environment variables."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://faircancel:faircancel@localhost:5432/faircancel"
    database_url_sync: str = "postgresql://faircancel:faircancel@localhost:5432/faircancel"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # API rate limit: auto = try Redis then in-memory; redis = Redis only; memory = in-process only
    rate_limit_backend: str = "auto"

    # Stripe (processor — for customer cancellations)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    # Stripe billing (FairCancel's own billing)
    stripe_billing_key: str = ""  # Stripe key for FairCancel billing
    stripe_billing_webhook_secret: str = ""
    stripe_price_starter: str = ""  # price_xxx for $149/mo
    stripe_price_growth: str = ""  # price_xxx for $349/mo
    stripe_price_scale: str = ""  # price_xxx for $799/mo
    stripe_price_enterprise: str = ""  # price_xxx for $2499/mo

    # App URLs
    app_url: str = "http://localhost:3000"

    # PayPal
    paypal_client_id: str = ""
    paypal_client_secret: str = ""

    # Adyen
    adyen_api_key: str = ""
    adyen_hmac_key: str = ""  # Separate HMAC key for webhook verification
    adyen_merchant_account: str = ""

    # Recurly
    recurly_api_key: str = ""

    # Audit — NO default in production; dev placeholder for local only
    audit_hmac_secret: str = "dev-only-change-in-production"

    # Email
    resend_api_key: str = ""
    email_from: str = "noreply@faircancel.com"

    # Slack
    slack_webhook_url: str = ""

    # API — NO default in production; dev placeholder for local only
    api_secret_key: str = "dev-only-change-in-production"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Environment
    environment: str = "development"

    # Data retention (ROSCA requires 3 years minimum)
    audit_retention_days: int = 1095  # 3 years

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    import logging
    s = Settings()
    if s.environment == "production":
        _enforce_production_secrets(s)
    else:
        _detect_misclassified_environment(s, logging.getLogger("faircancel.config"))
    return s


def _enforce_production_secrets(s: Settings) -> None:
    """Fail fast if production is running with dev placeholder secrets."""
    import logging
    _logger = logging.getLogger("faircancel.config")
    problems = []
    if "dev-only" in s.audit_hmac_secret:
        problems.append("AUDIT_HMAC_SECRET contains dev placeholder")
    if "dev-only" in s.api_secret_key:
        problems.append("API_SECRET_KEY contains dev placeholder")
    if len(s.audit_hmac_secret) < 32:
        problems.append(f"AUDIT_HMAC_SECRET too short ({len(s.audit_hmac_secret)} chars, need >=32)")
    if len(s.api_secret_key) < 32:
        problems.append(f"API_SECRET_KEY too short ({len(s.api_secret_key)} chars, need >=32)")
    if s.stripe_billing_key and not s.stripe_billing_webhook_secret:
        problems.append("STRIPE_BILLING_KEY is set but STRIPE_BILLING_WEBHOOK_SECRET is missing — webhooks will be rejected")
    if s.stripe_secret_key and not s.stripe_webhook_secret:
        problems.append("STRIPE_SECRET_KEY is set but STRIPE_WEBHOOK_SECRET is missing — processor webhooks unverified")
    if problems:
        raise ValueError(
            f"PRODUCTION SECURITY ERROR — cannot start with insecure config:\n"
            + "\n".join(f"  - {p}" for p in problems)
        )
    # Non-fatal warnings for optional integrations
    if not s.stripe_billing_key:
        _logger.warning("STRIPE_BILLING_KEY not set — Stripe Checkout disabled, signup still works")


def _detect_misclassified_environment(s: Settings, logger) -> None:
    """Block startup if it looks like production but ENVIRONMENT != 'production'.

    Heuristic: if real Stripe live keys are configured but environment is still
    'development', someone forgot to set ENVIRONMENT=production. This would
    disable CORS restrictions, expose /docs, enable debug logging, etc.
    """
    signals = []
    if s.stripe_billing_key and s.stripe_billing_key.startswith("sk_live_"):
        signals.append("STRIPE_BILLING_KEY is a live key")
    if s.stripe_secret_key and s.stripe_secret_key.startswith("sk_live_"):
        signals.append("STRIPE_SECRET_KEY is a live key")
    if s.database_url and "localhost" not in s.database_url and "127.0.0.1" not in s.database_url:
        signals.append("DATABASE_URL points to non-localhost host")
    if s.app_url and "localhost" not in s.app_url and "127.0.0.1" not in s.app_url:
        signals.append(f"APP_URL is {s.app_url} (not localhost)")

    if signals:
        # Live Stripe keys with non-production environment = hard fail
        has_live_keys = any("live key" in s for s in signals)
        msg = (
            f"ENVIRONMENT is '{s.environment}' but config looks like production:\n"
            + "\n".join(f"  - {sig}" for sig in signals)
            + "\n  Set ENVIRONMENT=production to enable security enforcement."
        )
        if has_live_keys:
            raise ValueError(
                f"SECURITY ERROR — refusing to start with live Stripe keys "
                f"in '{s.environment}' mode.\n{msg}"
            )
        logger.critical(msg)
