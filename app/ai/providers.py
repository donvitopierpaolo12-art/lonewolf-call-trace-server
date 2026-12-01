"""Provider-neutral interface. Concrete vendor adapters are added after provider selection."""

import typing

from pydantic import BaseModel


T = typing.TypeVar("T", bound=BaseModel)


class AIProviderError(RuntimeError):
    """Base exception for safe, provider-independent AI failures."""


class AIProviderNotConfigured(AIProviderError):
    """Raised when no external model provider has been configured."""


class StructuredAIProvider(typing.Protocol):
    """A provider must return validated structured output, not arbitrary text."""

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        payload: dict,
        response_model: type[T],
    ) -> T: ...
