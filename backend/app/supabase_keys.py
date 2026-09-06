"""Supabase key selection with strict public/server separation."""

from __future__ import annotations

import base64
import json

from app.config import settings


PRIVILEGED_ROLES = {"service_role", "supabase_admin"}


def jwt_role(key: str | None) -> str | None:
    """Read a JWT role only to classify key exposure risk, not to verify it."""
    if not key or key.count(".") != 2:
        return None
    try:
        payload = key.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        decoded = json.loads(base64.urlsafe_b64decode(payload))
    except (ValueError, json.JSONDecodeError):
        return None
    role = decoded.get("role") if isinstance(decoded, dict) else None
    return str(role) if role else None


def is_privileged_key(key: str | None) -> bool:
    """Return whether a key is an admin/service credential."""
    return bool(
        key
        and (
            key.startswith("sb_secret_")
            or jwt_role(key) in PRIVILEGED_ROLES
        )
    )


def browser_key() -> str | None:
    """Return a browser-safe Supabase key, never an administrative key."""
    key = settings.SUPABASE_BROWSER_KEY or settings.SUPABASE_ANON_KEY
    return key if key and not is_privileged_key(key) else None


def admin_key() -> str | None:
    """Return only an explicitly configured server-side administrative key."""
    return settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_SECRET_KEY


def server_auth_key() -> str:
    """Return a server-only key usable to verify Supabase access tokens."""
    # Legacy deployments may have a privileged key in SUPABASE_ANON_KEY.
    # It may be used server-side temporarily, but browser_key() will never expose it.
    key = browser_key() or admin_key() or settings.SUPABASE_ANON_KEY
    if not key:
        raise RuntimeError("Supabase server authentication is not configured safely.")
    return key
