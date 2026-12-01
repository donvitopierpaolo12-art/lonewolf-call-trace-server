"""Mistral Chat Completions adapter with strict Pydantic validation."""

import asyncio
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, ValidationError

from app.ai.providers import AIProviderError, StructuredAIProvider

MISTRAL_CHAT_COMPLETIONS_URL = "https://api.mistral.ai/v1/chat/completions"
_MAX_RESPONSE_BYTES = 2_000_000


class AIProviderTimeout(AIProviderError):
    """The configured AI provider did not respond before the timeout."""


class MistralProvider(StructuredAIProvider):
    """Call Mistral using JSON mode, then validate every response locally."""

    def __init__(self, *, api_key: str, model: str, timeout_seconds: int = 45) -> None:
        if not api_key.strip():
            raise ValueError("A Mistral API key is required")
        self._api_key = api_key.strip()
        self._model = model.strip() or "mistral-large-latest"
        self._timeout_seconds = max(5, min(timeout_seconds, 120))

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        payload: dict,
        response_model: type[BaseModel],
    ) -> BaseModel:
        """Generate JSON through Mistral and validate it against response_model."""
        schema = response_model.model_json_schema()
        system_message = (
            f"{system_prompt}\n\n"
            "Output requirements: return one JSON object only, with no markdown or prose. "
            "It must conform exactly to this JSON Schema; do not add fields:\n"
            f"{json.dumps(schema, ensure_ascii=False)}"
        )
        request_body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_message},
                {
                    "role": "user",
                    "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                },
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
        }
        try:
            response_data = await asyncio.to_thread(self._send, request_body)
            content = response_data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise AIProviderError("Mistral returned an empty structured response")
            return response_model.model_validate_json(content)
        except AIProviderError:
            raise
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
            raise AIProviderError("Mistral returned an invalid structured response") from exc

    def _send(self, body: dict) -> dict:
        """Perform the blocking HTTPS request in a worker thread."""
        request = Request(
            MISTRAL_CHAT_COMPLETIONS_URL,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(raw) > _MAX_RESPONSE_BYTES:
                raise AIProviderError("Mistral response exceeded the size limit")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise AIProviderError("Mistral returned an invalid response envelope")
            return parsed
        except HTTPError as exc:
            raise AIProviderError(f"Mistral request failed with HTTP {exc.code}") from None
        except (TimeoutError,):
            raise AIProviderTimeout("Mistral request timed out") from None
        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise AIProviderTimeout("Mistral request timed out") from None
            raise AIProviderError("Mistral connection failed") from None
        except json.JSONDecodeError:
            raise AIProviderError("Mistral returned invalid JSON") from None
