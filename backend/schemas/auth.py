"""Authentication schemas for Fantasy IQ."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CurrentUserResponse(BaseModel):
    """Authenticated Fantasy IQ user."""

    id: UUID
    email: EmailStr
    display_name: str
    avatar_url: str | None = None
    favorite_nfl_team: str | None = None

    model_config = ConfigDict(
        from_attributes=True,
    )


class AuthConfigResponse(BaseModel):
    """Public Supabase auth config for the browser client."""

    supabase_url: str
    supabase_anon_key: str


class ProfileSyncRequest(BaseModel):
    """Create or update the Fantasy IQ user profile for an auth user."""

    display_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )


class RegisterRequest(BaseModel):
    """Create a confirmed Fantasy IQ auth account from the trusted backend."""

    email: EmailStr
    password: str = Field(
        min_length=10,
        max_length=128,
    )
    display_name: str = Field(
        min_length=1,
        max_length=100,
    )


class ProfileUpdateRequest(BaseModel):
    """Update user-controlled Fantasy IQ profile fields."""

    display_name: str = Field(
        min_length=1,
        max_length=100,
    )
    avatar_url: str | None = Field(
        default=None,
        max_length=1000,
    )
    favorite_nfl_team: str | None = Field(
        default=None,
        max_length=5,
    )
