from fastapi import APIRouter

from faircancel.api.v1.cancel import router as cancel_router
from faircancel.api.v1.audit import router as audit_router
from faircancel.api.v1.webhooks import router as webhooks_router
from faircancel.api.v1.health import router as health_router
from faircancel.api.v1.dashboard import router as dashboard_router
from faircancel.api.v1.reports import router as reports_router
from faircancel.api.v1.billing import router as billing_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(cancel_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(webhooks_router)
api_v1_router.include_router(health_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(billing_router)
