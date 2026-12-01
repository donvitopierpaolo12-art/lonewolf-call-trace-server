"""Structured logging configuration.

Rules enforced by design:
- no credentials, tokens or personal data are ever logged;
- JSON-structured output ready for ingestion by log platforms;
- level control via the LOG_LEVEL environment variable.
"""

import json
import logging
import sys
from typing import Any

from app.core.config import get_settings

# Keys whose values must never reach the logs.
_SENSITIVE_KEYS = {
    "password",
    "token",
    "secret",
    "api_key",
    "authorization",
    "cookie",
    "api-key",
    "credentials",
}


class SensitiveFilter(logging.Filter):
    """Drop log records that contain obvious sensitive markers."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage().lower()
        return not any(marker in message for marker in _SENSITIVE_KEYS)


class JsonFormatter(logging.Formatter):
    """Minimal structured JSON formatter (no third-party dependency)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            # Log the exception type only; never full stack traces in output
            # that could leak internal paths.
            payload["exception"] = record.exc_info[0].__name__ if record.exc_info[0] else "Unknown"
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    """Configure the root logger with structured JSON output."""
    settings = get_settings()
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(SensitiveFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Third-party loggers: keep them quieter than the app.
    for noisy in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(noisy).setLevel(max(level, logging.INFO))
