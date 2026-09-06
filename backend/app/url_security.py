"""Validation for administrator-configured outbound service URLs."""

from urllib.parse import urlsplit


def validated_http_url(url: str, *, require_https: bool = False) -> str:
    """Return a normalized HTTP(S) URL or reject unsafe/custom schemes."""
    normalized = url.strip().rstrip("/")
    parsed = urlsplit(normalized)
    allowed_schemes = {"https"} if require_https else {"http", "https"}
    if (
        parsed.scheme.lower() not in allowed_schemes
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("Outbound service URL is not permitted.")
    return normalized
