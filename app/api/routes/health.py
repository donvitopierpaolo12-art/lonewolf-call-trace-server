"""Health and root endpoints."""

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings

router = APIRouter()


@router.get("/health", tags=["health"])
async def health_check() -> dict:
    """Liveness probe. Exposes no sensitive information."""
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": __version__,
    }


@router.get("/", tags=["health"])
async def root() -> dict:
    """API root: minimal service description."""
    settings = get_settings()
    return {
        "service": settings.APP_NAME,
        "version": __version__,
        "docs": "/docs" if not settings.is_production else None,
        "health": "/health",
    }
