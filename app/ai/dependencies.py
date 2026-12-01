"""FastAPI dependency construction for configured AI providers."""

from fastapi import HTTPException, status

from app.ai.mistral import MistralProvider
from app.ai.providers import AIProviderNotConfigured
from app.core.config import get_settings


def get_ai_provider() -> MistralProvider:
    """Return the configured provider or fail closed when no API key exists."""
    settings = get_settings()
    if not settings.MISTRAL_API_KEY.strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider is not configured",
        )
    try:
        return MistralProvider(
            api_key=settings.MISTRAL_API_KEY,
            model=settings.MISTRAL_MODEL,
            timeout_seconds=settings.MISTRAL_TIMEOUT_SECONDS,
        )
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider is not configured correctly",
        ) from None
