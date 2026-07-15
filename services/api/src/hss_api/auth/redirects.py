"""Safe redirect helpers for OIDC return_to and post-login navigation."""

from __future__ import annotations

from urllib.parse import urlparse


def is_safe_return_to(return_to: str, *, allowed_origins: list[str], web_origin: str) -> bool:
    """Allow relative paths or absolute URLs matching allowlisted origins."""
    value = (return_to or "").strip()
    if not value:
        return False
    if value.startswith("//"):
        return False
    if value.startswith("/") and not value.startswith("//"):
        # Path-only: forbid backslash tricks and scheme-relative
        if "\\" in value or "://" in value:
            return False
        return True
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    origin = f"{parsed.scheme}://{parsed.netloc}"
    allow = {o.rstrip("/") for o in allowed_origins if o.strip()}
    allow.add(web_origin.rstrip("/"))
    return origin in allow


def normalize_return_to(return_to: str | None, *, default: str = "/") -> str:
    value = (return_to or default).strip() or default
    if value.startswith("/") and not value.startswith("//"):
        return value
    return value
