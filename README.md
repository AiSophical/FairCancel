# FairCancel

Open-source subscription cancellation compliance engine. Deterministic rule checks against ROSCA, 35+ US state laws, EU Consumer Rights Directive, UK DMCCA, and Visa/Mastercard network rules.

## What it does

FairCancel sits between your application and payment processors. When a customer cancels, it:

1. **Checks compliance** — runs the cancellation against all applicable regulations for that customer's jurisdiction, scored 0–100
2. **Processes the cancellation** — unified interface across Stripe, PayPal, Adyen, and Recurly
3. **Calculates refunds** — pro-rata, trial, UK cooling-off, multi-currency with zero-decimal handling
4. **Logs everything** — HMAC-SHA256 chained audit trail, tamper-evident, 3-year retention, PDF export

No AI, no machine learning. Every rule is a deterministic check against published regulatory text.

## Regulatory coverage

| Jurisdiction | What's checked |
|---|---|
| **US Federal** | ROSCA, FTC Section 5, Telemarketing Sales Rule |
| **US States** | CA, NY, CO, IL, VA, OR, FL, CT, MA, MD + 17 more |
| **European Union** | Consumer Rights Directive 2023/2673, GDPR Art. 17 |
| **United Kingdom** | DMCCA, 14-day cooling-off period |
| **Visa** | Subscription enrollment, trial, cancellation rules |
| **Mastercard** | Billing notifications, receipts, consent rules |

## Quick start

```bash
git clone https://github.com/AiSophical/FairCancel.git
cd FairCancel

cp .env.example .env

docker compose up -d
```

API at `http://localhost:8000` · Docs at `http://localhost:8000/docs`

## Stack

| Component | Technology |
|---|---|
| Backend | FastAPI + Python 3.11 |
| Database | PostgreSQL 16 + SQLAlchemy 2.0 (async) |
| Task queue | Celery + Redis 7 |
| Frontend | React 19 + Vite + Tailwind |
| Deployment | Docker Compose (4 services dev, 7 production) |
| Tests | ~2,000 LOC across 8 test files |

## Project structure

```
faircancel/
├── api/v1/          # REST endpoints (cancel, audit, webhooks, dashboard, billing)
├── compliance/
│   ├── engine.py    # ComplianceEngine — runs all rules, returns scored result
│   ├── jurisdictions.py
│   └── rules/
│       ├── federal.py       # ROSCA, FTC Section 5, TSR
│       ├── states.py        # 27+ state auto-renewal laws
│       ├── eu_uk.py         # EU CRD 2023/2673, GDPR Art. 17, UK DMCCA
│       └── card_networks.py # Visa & Mastercard subscription rules
├── processors/
│   ├── stripe_adapter.py
│   ├── paypal_adapter.py
│   ├── adyen_adapter.py
│   └── recurly_adapter.py
├── audit/
│   └── trail.py     # HMAC-SHA256 chained entries, PDF export
├── refund/
│   └── calculator.py # Pro-rata, trial, cooling-off, multi-currency
├── models/          # SQLAlchemy models (Subscription, CancellationRequest, Company, AuditEntry)
├── notifications/   # Email (Resend) + Slack alerts
├── tasks/           # Celery async tasks
├── config.py        # Environment-aware settings with production validation
└── main.py          # FastAPI app entry point
```

## Configuration

Copy `.env.example` to `.env`. Key settings:

```bash
# Required
DATABASE_URL=postgresql+asyncpg://faircancel:faircancel@db:5432/faircancel
REDIS_URL=redis://redis:6379/0

# At least one payment processor
STRIPE_SECRET_KEY=sk_test_xxx
STRIPE_WEBHOOK_SECRET=whsec_xxx

# Security (change in production)
AUDIT_HMAC_SECRET=<random-64-chars>
API_SECRET_KEY=<random-64-chars>
```

Set `ENVIRONMENT=production` to enforce secret validation — the app won't start with default values.

## API endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/cancel` | Submit a cancellation request |
| `GET` | `/api/v1/audit` | Query audit trail |
| `GET` | `/api/v1/audit/export/pdf` | Export audit trail as PDF |
| `POST` | `/api/v1/webhooks/stripe` | Stripe webhook receiver |
| `POST` | `/api/v1/webhooks/paypal` | PayPal webhook receiver |
| `POST` | `/api/v1/webhooks/adyen` | Adyen webhook receiver |
| `POST` | `/api/v1/webhooks/recurly` | Recurly webhook receiver |
| `GET` | `/api/v1/dashboard/stats` | Compliance scores and analytics |
| `GET` | `/api/v1/health` | Health check |

Full OpenAPI docs available at `/docs` when the server is running.

## Testing

```bash
# Run all tests
docker compose exec api pytest tests/ -v

# Run specific test file
docker compose exec api pytest tests/test_compliance.py -v
```

8 test files covering compliance rules, audit trail integrity, refund calculations, processor adapters, rate limiting, billing, and integration flows.

## Production deployment

```bash
# Uses docker-compose.prod.yml with Nginx SSL, backup service, Celery worker
docker compose -f docker-compose.prod.yml up -d
```

Production config includes:
- Nginx with SSL termination
- PostgreSQL automated daily/monthly backups with rotation
- Celery worker with task limits and concurrency controls
- Health checks on all services

## License

[AGPL 3.0](LICENSE) — you can use, modify, and distribute this software freely. If you run a modified version as a network service, you must make your source code available under the same license.

## Disclaimer

FairCancel is a compliance automation tool, not legal advice. It implements published regulatory requirements as deterministic software rules. Consult qualified legal counsel for your specific situation.

## About

A [WhiteAndPoint](https://whiteandpoint.com) project by [Aisophical SRL](https://aisophical.com) · Made in Romania
