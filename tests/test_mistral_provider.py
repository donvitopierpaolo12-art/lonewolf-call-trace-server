"""Unit tests for the Mistral adapter; no external API calls are made."""

import json

import pytest

from app.ai.contracts import AgentAnalysis
from app.ai.mistral import AIProviderError, MistralProvider


@pytest.mark.anyio
async def test_mistral_provider_uses_json_mode_and_validates(monkeypatch):
    provider = MistralProvider(api_key="test-key", model="mistral-large-latest")
    captured = {}

    def fake_send(body):
        captured.update(body)
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "agent": "sentinel",
                                "summary": "Analisi valida",
                                "findings": [],
                                "limitations": [],
                            }
                        )
                    }
                }
            ]
        }

    monkeypatch.setattr(provider, "_send", fake_send)
    result = await provider.generate_structured(
        system_prompt="Analizza statistiche aggregate.",
        payload={"analytics": {"total_calls": 4}},
        response_model=AgentAnalysis,
    )

    assert result.agent == "sentinel"
    assert captured["response_format"] == {"type": "json_object"}
    assert captured["model"] == "mistral-large-latest"
    assert "JSON Schema" in captured["messages"][0]["content"]


@pytest.mark.anyio
async def test_mistral_provider_rejects_invalid_model_output(monkeypatch):
    provider = MistralProvider(api_key="test-key", model="mistral-large-latest")
    monkeypatch.setattr(
        provider,
        "_send",
        lambda body: {"choices": [{"message": {"content": '{"agent":"unknown"}'}}]},
    )

    with pytest.raises(AIProviderError, match="invalid structured response"):
        await provider.generate_structured(
            system_prompt="test",
            payload={"analytics": {}},
            response_model=AgentAnalysis,
        )


def test_mistral_provider_requires_api_key():
    with pytest.raises(ValueError, match="API key"):
        MistralProvider(api_key=" ", model="mistral-large-latest")
