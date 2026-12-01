"""Owner authentication with process-local failed-attempt lockout.

For multi-worker or multi-instance production deployments, enforce an additional
shared rate limit at the trusted reverse proxy/API gateway.
"""

import math
import threading
import time
from typing import Annotated

from fastapi import Header, HTTPException, Request, status

from app.core.config import get_settings

_FAILURES: dict[str, tuple[int, float]] = {}
_FAILURES_LOCK = threading.Lock()


def _clear_auth_failures() -> None:
    """Clear process-local state; intended for deterministic tests."""
    with _FAILURES_LOCK:
        _FAILURES.clear()


def _check_lockout(client_key: str) -> None:
    now = time.monotonic()
    with _FAILURES_LOCK:
        current = _FAILURES.get(client_key)
        if current is None:
            return
        attempts, locked_until = current
        if locked_until > now:
            retry_after = max(1, math.ceil(locked_until - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed authentication attempts; try again later",
                headers={"Retry-After": str(retry_after)},
            )
        if locked_until:
            _FAILURES.pop(client_key, None)


def _record_failure(client_key: str) -> None:
    settings = get_settings()
    now = time.monotonic()
    with _FAILURES_LOCK:
        attempts, locked_until = _FAILURES.get(client_key, (0, 0.0))
        if locked_until > now:
            retry_after = max(1, math.ceil(locked_until - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed authentication attempts; try again later",
                headers={"Retry-After": str(retry_after)},
            )
        attempts += 1
        if attempts >= max(1, settings.AUTH_FAILURE_LIMIT):
            _FAILURES[client_key] = (
                0,
                now + max(1, settings.AUTH_LOCKOUT_SECONDS),
            )
        else:
            _FAILURES[client_key] = (attempts, 0.0)
        if len(_FAILURES) > 10_000:
            expired = [
                key for key, (_, expiry) in _FAILURES.items()
                if expiry and expiry <= now
            ]
            for key in expired:
                _FAILURES.pop(key, None)


def require_owner(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Resolve the caller to an owner id, or refuse the request."""
    mapping = get_settings().owner_token_map
    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Data endpoints are disabled: authentication is not configured",
        )

    client_key = request.client.host if request.client else "unknown"
    _check_lockout(client_key)

    if not authorization or not authorization.startswith("Bearer "):
        _record_failure(client_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )

    token = authorization.removeprefix("Bearer ").strip()
    owner_id = mapping.get(token)
    if owner_id is None:
        _record_failure(client_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    with _FAILURES_LOCK:
        _FAILURES.pop(client_key, None)
    return owner_id
