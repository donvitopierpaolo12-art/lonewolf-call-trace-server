"""Owner authentication for data endpoints.

A bearer token maps to an owner id via the OWNER_TOKENS environment
variable ("token:owner_id" pairs, comma-separated). Tokens are never
logged. When OWNER_TOKENS is empty, data endpoints are disabled (503).
"""

from typing import Annotated

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


def require_owner(
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Resolve the caller to an owner id, or refuse the request."""
    mapping = get_settings().owner_token_map
    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Data endpoints are disabled: authentication is not configured",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    token = authorization.removeprefix("Bearer ").strip()
    owner_id = mapping.get(token)
    if owner_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    return owner_id
