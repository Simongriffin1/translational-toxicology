"""OIDC discovery, token exchange, ID token validation, JWKS cache."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from jwt import PyJWKClient

from hss_api.auth.crypto_utils import approved_jwt_algorithms


class OidcError(Exception):
    def __init__(self, message: str, *, public_message: str = "Authentication failed") -> None:
        super().__init__(message)
        self.message = message
        self.public_message = public_message


@dataclass(frozen=True, slots=True)
class OidcDiscovery:
    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str
    end_session_endpoint: str | None
    raw: dict[str, Any]


@dataclass
class _JwksCacheEntry:
    client: PyJWKClient
    fetched_at: float


class OidcClient:
    """Configuration-driven OIDC adapter (Authorization Code + PKCE)."""

    def __init__(
        self,
        *,
        issuer: str,
        client_id: str,
        client_secret: str | None,
        redirect_uri: str,
        scopes: str,
        audience: str | None,
        clock_skew_seconds: int,
        jwks_cache_ttl_seconds: int,
        http_timeout_seconds: float = 10.0,
    ) -> None:
        self.issuer = issuer.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.scopes = scopes
        self.audience = audience or client_id
        self.clock_skew_seconds = clock_skew_seconds
        self.jwks_cache_ttl_seconds = jwks_cache_ttl_seconds
        self.http_timeout_seconds = http_timeout_seconds
        self._discovery: OidcDiscovery | None = None
        self._jwks: _JwksCacheEntry | None = None
        self._lock = threading.Lock()

    def discovery(self, *, force: bool = False) -> OidcDiscovery:
        if self._discovery is not None and not force:
            return self._discovery
        url = f"{self.issuer}/.well-known/openid-configuration"
        try:
            with httpx.Client(timeout=self.http_timeout_seconds) as client:
                response = client.get(url)
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            raise OidcError(f"OIDC discovery failed: {exc}") from exc
        if not isinstance(data, dict):
            raise OidcError("OIDC discovery document invalid")
        issuer = str(data.get("issuer", "")).rstrip("/")
        if issuer != self.issuer:
            raise OidcError(
                f"OIDC discovery issuer mismatch: expected {self.issuer}, got {issuer}"
            )
        for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not data.get(key):
                raise OidcError(f"OIDC discovery missing {key}")
        discovered = OidcDiscovery(
            issuer=issuer,
            authorization_endpoint=str(data["authorization_endpoint"]),
            token_endpoint=str(data["token_endpoint"]),
            jwks_uri=str(data["jwks_uri"]),
            end_session_endpoint=(
                str(data["end_session_endpoint"]) if data.get("end_session_endpoint") else None
            ),
            raw=data,
        )
        self._discovery = discovered
        return discovered

    def _jwks_client(self) -> PyJWKClient:
        now = time.monotonic()
        with self._lock:
            if (
                self._jwks is not None
                and (now - self._jwks.fetched_at) < self.jwks_cache_ttl_seconds
            ):
                return self._jwks.client
            disc = self.discovery()
            client = PyJWKClient(disc.jwks_uri, cache_keys=True, lifespan=self.jwks_cache_ttl_seconds)
            self._jwks = _JwksCacheEntry(client=client, fetched_at=now)
            return client

    def invalidate_jwks(self) -> None:
        with self._lock:
            self._jwks = None

    def build_authorize_url(
        self,
        *,
        state: str,
        nonce: str,
        code_challenge: str,
    ) -> str:
        disc = self.discovery()
        from urllib.parse import urlencode

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": self.scopes,
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{disc.authorization_endpoint}?{urlencode(params)}"

    def exchange_code(self, *, code: str, code_verifier: str) -> dict[str, Any]:
        disc = self.discovery()
        data: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "code_verifier": code_verifier,
        }
        if self.client_secret:
            data["client_secret"] = self.client_secret
        try:
            with httpx.Client(timeout=self.http_timeout_seconds) as client:
                response = client.post(disc.token_endpoint, data=data)
                if response.status_code >= 400:
                    raise OidcError(
                        f"Token endpoint error: {response.status_code}",
                        public_message="Authentication failed",
                    )
                payload = response.json()
        except OidcError:
            raise
        except Exception as exc:
            raise OidcError(f"Token exchange failed: {exc}") from exc
        if not isinstance(payload, dict) or "id_token" not in payload:
            raise OidcError("Token response missing id_token")
        return payload

    def validate_id_token(self, id_token: str, *, nonce: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(id_token)
        except jwt.PyJWTError as exc:
            raise OidcError("Invalid ID token header") from exc
        alg = header.get("alg")
        if alg is None or alg == "none" or alg not in approved_jwt_algorithms():
            raise OidcError(f"Rejected ID token alg={alg!r}")

        try:
            signing_key = self._jwks_client().get_signing_key_from_jwt(id_token)
        except Exception:
            # Rotation / unknown kid — refresh once
            self.invalidate_jwks()
            try:
                signing_key = self._jwks_client().get_signing_key_from_jwt(id_token)
            except Exception as exc:
                raise OidcError("JWKS lookup failed", public_message="Authentication failed") from exc

        try:
            claims = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=list(approved_jwt_algorithms()),
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.clock_skew_seconds,
                options={
                    "require": ["exp", "iat", "iss", "aud", "sub"],
                    "verify_signature": True,
                    "verify_aud": True,
                    "verify_iss": True,
                    "verify_exp": True,
                    "verify_iat": True,
                },
            )
        except jwt.PyJWTError as exc:
            raise OidcError(f"ID token validation failed: {exc}") from exc

        token_nonce = claims.get("nonce")
        if not token_nonce or token_nonce != nonce:
            raise OidcError("ID token nonce mismatch")
        return claims
