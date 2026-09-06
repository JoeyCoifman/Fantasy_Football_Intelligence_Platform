"""Authentication routes for Fantasy IQ."""

from uuid import UUID
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from supabase import create_client
from supabase_auth.errors import AuthApiError

from app.auth import get_authenticated_claims, get_current_user
from app.config import settings
from app.database import get_db
from app.supabase_keys import admin_key, browser_key
from data_pipeline.certificates import configure_requests_ca_bundle
from models.user import User
from schemas.auth import (
    AuthConfigResponse,
    CurrentUserResponse,
    ProfileUpdateRequest,
    ProfileSyncRequest,
    RegisterRequest,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.get(
    "/config",
    response_model=AuthConfigResponse,
)
def get_auth_config() -> AuthConfigResponse:
    """Return public Supabase browser auth configuration."""

    public_key = browser_key()
    if not public_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Browser authentication is not configured safely.",
        )

    return AuthConfigResponse(
        supabase_url=settings.SUPABASE_URL,
        supabase_anon_key=public_key,
    )


@router.post(
    "/register",
    response_model=CurrentUserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    payload: RegisterRequest,
    database: Session = Depends(get_db),
) -> CurrentUserResponse:
    """Create a confirmed Supabase Auth user and Fantasy IQ profile."""

    secret_key = admin_key()

    if not secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server-side registration is not configured.",
        )

    email = str(payload.email).strip().lower()
    display_name = payload.display_name.strip()

    configure_requests_ca_bundle()
    client = create_client(settings.SUPABASE_URL, secret_key)
    retire_stale_profile(database=database, email=email, client=client)

    try:
        response = client.auth.admin.create_user(
            {
                "email": email,
                "password": payload.password,
                "email_confirm": True,
                "user_metadata": {
                    "display_name": display_name,
                    "full_name": display_name,
                },
            }
        )
    except Exception as exc:
        database.rollback()
        message = str(exc)
        status_code = (
            status.HTTP_409_CONFLICT
            if "already" in message.lower()
            or "registered" in message.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        detail = (
            "An account already exists for this email. Sign in instead."
            if status_code == status.HTTP_409_CONFLICT
            else "Account registration failed."
        )
        raise HTTPException(
            status_code=status_code,
            detail=detail,
        ) from exc

    auth_user = getattr(response, "user", None)
    auth_user_id = getattr(auth_user, "id", None)

    if not auth_user_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase did not return the created user ID.",
        )

    user_id = UUID(str(auth_user_id))
    user = User(
        id=user_id,
        email=email,
        display_name=display_name,
    )
    database.add(user)
    try:
        database.commit()
    except SQLAlchemyError as exc:
        database.rollback()
        # Compensate for a profile write failure so retrying signup remains possible.
        try:
            client.auth.admin.delete_user(str(user_id))
        except Exception:
            logging.getLogger(__name__).error("Could not roll back Auth user after profile creation failed.")
        raise HTTPException(status_code=503, detail="Account setup could not be completed. Please try again.") from exc
    database.refresh(user)

    return CurrentUserResponse.model_validate(user)


@router.get(
    "/me",
    response_model=CurrentUserResponse,
)
def get_me(
    current_user: User = Depends(
        get_current_user
    ),
) -> CurrentUserResponse:
    """Return the currently authenticated Fantasy IQ user."""

    return CurrentUserResponse.model_validate(
        current_user
    )


@router.post(
    "/sync-profile",
    response_model=CurrentUserResponse,
)
def sync_profile(
    payload: ProfileSyncRequest,
    claims: dict = Depends(get_authenticated_claims),
    database: Session = Depends(get_db),
) -> CurrentUserResponse:
    """Create or update the Fantasy IQ profile for the authenticated user."""

    user_id = UUID(str(claims["sub"]))

    try:
        email = normalize_email(claims)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    display_name = resolve_display_name(
        claims=claims,
        requested_display_name=payload.display_name,
        email=email,
    )
    avatar_url = resolve_metadata_text(
        claims=claims,
        keys=("avatar_url", "picture"),
        max_length=1000,
    )
    favorite_nfl_team = normalize_favorite_nfl_team(
        resolve_metadata_text(
            claims=claims,
            keys=("favorite_nfl_team", "team"),
            max_length=5,
        )
    )

    user = database.get(User, user_id)

    if user is None:
        retire_stale_profile(database=database, email=email)
        user = User(
            id=user_id,
            email=email,
            display_name=display_name,
            avatar_url=avatar_url,
            favorite_nfl_team=favorite_nfl_team,
        )
        database.add(user)
    else:
        user.email = email
        if payload.display_name:
            user.display_name = display_name
        if avatar_url and not user.avatar_url:
            user.avatar_url = avatar_url
        if favorite_nfl_team and not user.favorite_nfl_team:
            user.favorite_nfl_team = favorite_nfl_team

    database.commit()
    database.refresh(user)

    return CurrentUserResponse.model_validate(user)


@router.patch(
    "/profile",
    response_model=CurrentUserResponse,
)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> CurrentUserResponse:
    """Update user-controlled Fantasy IQ profile fields."""

    user = database.get(User, current_user.id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fantasy IQ user profile not found.",
        )

    user.display_name = payload.display_name.strip()
    user.avatar_url = normalize_optional_text(payload.avatar_url)
    user.favorite_nfl_team = normalize_favorite_nfl_team(
        payload.favorite_nfl_team
    )

    database.commit()
    database.refresh(user)

    return CurrentUserResponse.model_validate(user)


def normalize_email(claims: dict) -> str:
    """Extract a normalized email from Supabase claims."""

    email = str(claims.get("email") or "").strip().lower()

    if not email:
        raise ValueError("Authentication token does not contain an email.")

    return email


def retire_stale_profile(
    *,
    database: Session,
    email: str,
    client=None,
) -> None:
    """Free an orphaned email only after Auth definitively reports its UUID deleted."""
    existing = database.scalar(
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    )
    if existing is None:
        return
    if client is None:
        key = admin_key()
        if not key:
            raise HTTPException(status_code=503, detail="Account verification is temporarily unavailable.")
        configure_requests_ca_bundle()
        client = create_client(settings.SUPABASE_URL, key)
    try:
        response = client.auth.admin.get_user_by_id(str(existing.id))
    except AuthApiError as exc:
        if exc.status != 404 or exc.code != "user_not_found":
            raise HTTPException(status_code=503, detail="Account verification is temporarily unavailable. Please try again.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Account verification is temporarily unavailable. Please try again.") from exc
    else:
        if not getattr(response, "user", None):
            raise HTTPException(status_code=503, detail="Account verification is temporarily unavailable.")
        raise HTTPException(status_code=409, detail="An account already exists for this email. Sign in instead.")

    # Preserve old ownership under the deleted identity; never give it to a new signup.
    existing.email = f"deleted-{existing.id}@accounts.example.com"
    database.flush()


def resolve_display_name(
    *,
    claims: dict,
    requested_display_name: str | None,
    email: str,
) -> str:
    """Choose the best display name for a Fantasy IQ profile."""

    if requested_display_name and requested_display_name.strip():
        return requested_display_name.strip()

    metadata = claims.get("user_metadata")

    if isinstance(metadata, dict):
        for key in ("display_name", "full_name", "name"):
            value = metadata.get(key)

            if isinstance(value, str) and value.strip():
                return value.strip()[:100]

    return email.split("@")[0][:100]


def resolve_metadata_text(
    *,
    claims: dict,
    keys: tuple[str, ...],
    max_length: int,
) -> str | None:
    """Return the first non-empty metadata string matching the given keys."""

    metadata = claims.get("user_metadata")

    if not isinstance(metadata, dict):
        return None

    for key in keys:
        value = metadata.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip()[:max_length]

    return None


def normalize_optional_text(
    value: str | None,
) -> str | None:
    """Normalize optional free-text profile fields."""

    if value is None:
        return None

    stripped_value = value.strip()

    return stripped_value or None


def normalize_favorite_nfl_team(
    value: str | None,
) -> str | None:
    """Normalize an optional NFL team abbreviation."""

    normalized = normalize_optional_text(value)

    return normalized.upper() if normalized else None
