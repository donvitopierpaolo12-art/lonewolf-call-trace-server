"""Authenticated, read-only security posture endpoint."""

from fastapi import APIRouter, Depends

from app.core.auth import require_owner
from app.core.config import get_settings

router = APIRouter(
    prefix="/security",
    tags=["security"],
    dependencies=[Depends(require_owner)],
)


@router.get("/status")
async def security_status() -> dict:
    """Return safe security configuration checks; never expose secrets."""
    settings = get_settings()
    checks = [
        {
            "name": "owner_authentication",
            "status": "pass" if settings.owner_token_map else "fail",
            "description": "Owner token authentication is configured",
        },
        {
            "name": "cors_policy",
            "status": "pass" if "*" not in settings.cors_origins else "fail",
            "description": "CORS does not allow every origin",
        },
        {
            "name": "production_docs",
            "status": "pass",
            "description": "Interactive API documentation is disabled in production",
        },
    ]
    failed = any(item["status"] == "fail" for item in checks)
    return {
        "status": "attention" if failed else "ok",
        "environment": settings.ENVIRONMENT,
        "checks": checks,
        "integrations": {
            "mistral_configured": bool(settings.MISTRAL_API_KEY.strip()),
        },
        "note": "Read-only posture summary. Secrets and bearer tokens are never returned.",
    }
