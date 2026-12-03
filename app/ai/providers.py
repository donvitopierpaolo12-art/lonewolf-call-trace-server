"""Provider-neutral interface. Concrete vendor adapters are added after provider selection."""

from pydantic import BaseModel


class AIProviderError(RuntimeError):
    """Base exception for safe, provider-independent AI failures."""


class AIProviderNotConfigured(AIProviderError):
    """Raised when no external model provider has been configured."""


class AIProviderTimeout(AIProviderError):
    """The configured AI provider did not respond before the timeout."""


class StructuredAIProvider:
    """Base interface: providers return validated structured output, not arbitrary text."""

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        payload: dict,
        response_model: type[BaseModel],
    ) -> BaseModel:
        """Generate a validated response; concrete providers must implement this method."""
        raise NotImplementedError
