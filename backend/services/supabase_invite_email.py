"""Supabase-backed invitation email delivery."""

from __future__ import annotations

from dataclasses import dataclass
from supabase import create_client

from app.config import settings
from app.supabase_keys import admin_key


@dataclass(frozen=True)
class InvitationEmailResult:
    """Outcome for an attempted Supabase invitation email."""

    status: str
    detail: str | None = None


def send_league_invitation_email(
    *,
    email: str,
    invite_url: str,
    league_name: str,
    invited_by: str,
) -> InvitationEmailResult:
    """Send a Supabase Auth invite email from the trusted backend."""

    secret_key = admin_key()

    if not secret_key:
        return InvitationEmailResult(
            status="not_configured",
            detail=(
                "Set SUPABASE_SERVICE_ROLE_KEY or SUPABASE_SECRET_KEY "
                "to send invite emails."
            ),
        )

    try:
        client = create_client(
            settings.SUPABASE_URL,
            secret_key,
        )
        client.auth.admin.invite_user_by_email(
            email,
            {
                "redirect_to": invite_url,
                "data": {
                    "fantasy_iq_invite_url": invite_url,
                    "league_name": league_name,
                    "invited_by": invited_by,
                },
            },
        )
    except Exception as exc:
        provider_message = str(exc)
        status = (
            "rate_limited"
            if "rate limit" in provider_message.lower()
            else "failed"
        )
        return InvitationEmailResult(
            status=status,
            detail="Invitation email delivery failed.",
        )

    return InvitationEmailResult(
        status="sent",
        detail=None,
    )
