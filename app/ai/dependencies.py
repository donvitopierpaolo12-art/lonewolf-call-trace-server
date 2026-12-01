"""FastAPI dependency construction for configured AI providers."""

from fastapi import HTTPException, status

from app.ai.mistral import MistralProvider
from app.core.config import get_settings


def get_ai_provider() -> MistralProvider | None:
    """Return the configured provider, or None when no API key is configured.

    Missing optional AI configuration is handled by the route after request
    parameter validation, so invalid requests still receive a 422 response.
    """
    settings = get_settings()
    if not settings.MISTRAL_API_KEY.strip():
        return None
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
