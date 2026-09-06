"""Authentication helpers for Fantasy IQ.

Supabase Auth owns authentication and issues access tokens.
Fantasy IQ verifies those tokens and maps the authenticated Supabase
user ID to the local users table.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from supabase import Client, create_client

from app.config import settings
from app.database import get_db
from app.supabase_keys import server_auth_key
from models.user import User


# Do not automatically return FastAPI's default auth error.
# We handle missing/invalid credentials ourselves so the API response
# remains consistent.
bearer_scheme = HTTPBearer(auto_error=False)


supabase: Client = create_client(
    settings.SUPABASE_URL,
    server_auth_key(),
)


def _extract_claims(response: Any) -> dict[str, Any]:
    """Normalize the Supabase get_claims response into a claims dictionary."""

    if response is None:
        return {}

    # Current supabase-py response objects expose claims directly.
    claims = getattr(response, "claims", None)

    if isinstance(claims, dict):
        return claims

    # Keep this compatible with dict-like responses as well.
    if isinstance(response, dict):
        nested_claims = response.get("claims")

        if isinstance(nested_claims, dict):
            return nested_claims

        data = response.get("data")

        if isinstance(data, dict):
            nested_claims = data.get("claims")

            if isinstance(nested_claims, dict):
                return nested_claims

    return {}


def verify_access_token(token: str) -> dict[str, Any]:
    """Verify a Supabase access token and return its trusted JWT claims."""

    try:
        response = supabase.auth.get_claims(token)
        claims = _extract_claims(response)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if not claims:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    subject = claims.get("sub")

    if not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token does not contain a user ID.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        UUID(str(subject))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token contains an invalid user ID.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return claims


def get_authenticated_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UUID:
    """Return the verified Supabase user UUID from the bearer token."""

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = verify_access_token(credentials.credentials)

    return UUID(str(claims["sub"]))


def get_authenticated_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """Return verified Supabase JWT claims from the bearer token."""

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return verify_access_token(credentials.credentials)


def get_current_user(
    user_id: UUID = Depends(get_authenticated_user_id),
    database: Session = Depends(get_db),
) -> User:
    """
    Return the authenticated Fantasy IQ user.

    Authentication and application identity are intentionally separate:

        Supabase Auth
            -> verified JWT `sub`
            -> Fantasy IQ users.id
            -> User
    """

    user = database.scalar(
        select(User).where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fantasy IQ user profile not found.",
        )

    return user
