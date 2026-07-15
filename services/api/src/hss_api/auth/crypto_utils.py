"""Cryptographic helpers for sessions, PKCE, and invitation tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from typing import Final

from cryptography.fernet import Fernet

_APPROVED_JWT_ALGS: Final[frozenset[str]] = frozenset({"RS256", "ES256"})


def approved_jwt_algorithms() -> frozenset[str]:
    return _APPROVED_JWT_ALGS


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def generate_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge S256)."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def fernet_from_session_secret(session_secret: str) -> Fernet:
    """Derive a Fernet key from SESSION_SECRET (must be strong in production)."""
    digest = hashlib.sha256(session_secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(session_secret: str, plaintext: str) -> str:
    return fernet_from_session_secret(session_secret).encrypt(plaintext.encode("utf-8")).decode(
        "ascii"
    )


def decrypt_secret(session_secret: str, token: str) -> str:
    return fernet_from_session_secret(session_secret).decrypt(token.encode("ascii")).decode("utf-8")


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def hash_user_agent(user_agent: str | None) -> str | None:
    if not user_agent:
        return None
    return sha256_hex(user_agent.strip()[:512])


def hash_ip(ip: str | None) -> str | None:
    """Optional privacy-preserving IP hash (full IP not stored)."""
    if not ip:
        return None
    return sha256_hex(ip.strip())
