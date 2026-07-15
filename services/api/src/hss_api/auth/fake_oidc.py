"""In-process / local fake OIDC provider for tests and CI (never production)."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter, Form, HTTPException, Query
from fastapi.responses import JSONResponse, RedirectResponse


def _b64url_uint(val: int) -> str:
    as_bytes = val.to_bytes((val.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(as_bytes).rstrip(b"=").decode("ascii")


@dataclass
class FakeOidcUser:
    subject: str
    email: str
    email_verified: bool = True
    name: str = "Fake User"


@dataclass
class FakeOidcProvider:
    """Standards-compatible fake IdP supporting discovery, code+PKCE, JWKS, rotation."""

    issuer: str
    client_id: str
    client_secret: str | None = None
    users: dict[str, FakeOidcUser] = field(default_factory=dict)
    default_user_key: str = "alice"
    fail_discovery: bool = False
    fail_jwks: bool = False
    rotate_on_next_token: bool = False
    _codes: dict[str, dict[str, Any]] = field(default_factory=dict)
    _private_keys: list[Any] = field(default_factory=list)
    _kids: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.users:
            self.users = {
                "alice": FakeOidcUser(
                    subject="sub-alice",
                    email="alice@example.com",
                    name="Alice Scientist",
                ),
                "bob": FakeOidcUser(
                    subject="sub-bob",
                    email="bob@example.com",
                    name="Bob Reviewer",
                ),
            }
        self._add_key()

    def _add_key(self) -> None:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        kid = secrets.token_hex(8)
        self._private_keys.append(key)
        self._kids.append(kid)

    def rotate_keys(self) -> None:
        self._add_key()

    def current_kid(self) -> str:
        return self._kids[-1]

    def jwks(self) -> dict[str, Any]:
        if self.fail_jwks:
            raise RuntimeError("forced JWKS failure")
        keys = []
        for priv, kid in zip(self._private_keys, self._kids, strict=True):
            pub = priv.public_key().public_numbers()
            keys.append(
                {
                    "kty": "RSA",
                    "use": "sig",
                    "alg": "RS256",
                    "kid": kid,
                    "n": _b64url_uint(pub.n),
                    "e": _b64url_uint(pub.e),
                }
            )
        return {"keys": keys}

    def discovery_document(self) -> dict[str, Any]:
        if self.fail_discovery:
            raise RuntimeError("forced discovery failure")
        base = self.issuer.rstrip("/")
        return {
            "issuer": base,
            "authorization_endpoint": f"{base}/authorize",
            "token_endpoint": f"{base}/token",
            "jwks_uri": f"{base}/jwks",
            "end_session_endpoint": f"{base}/logout",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "code_challenge_methods_supported": ["S256"],
        }

    def start_authorize(
        self,
        *,
        client_id: str,
        redirect_uri: str,
        state: str,
        nonce: str,
        code_challenge: str,
        code_challenge_method: str,
        user_key: str | None = None,
    ) -> str:
        if client_id != self.client_id:
            raise HTTPException(status_code=400, detail="invalid_client")
        if code_challenge_method != "S256":
            raise HTTPException(status_code=400, detail="unsupported_challenge")
        key = user_key or self.default_user_key
        if key not in self.users:
            raise HTTPException(status_code=400, detail="unknown_user")
        code = secrets.token_urlsafe(24)
        self._codes[code] = {
            "redirect_uri": redirect_uri,
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "user_key": key,
            "exp": time.time() + 300,
        }
        sep = "&" if "?" in redirect_uri else "?"
        return f"{redirect_uri}{sep}{urlencode({'code': code, 'state': state})}"

    def exchange(
        self,
        *,
        code: str,
        redirect_uri: str,
        client_id: str,
        code_verifier: str,
        client_secret: str | None,
    ) -> dict[str, Any]:
        if client_id != self.client_id:
            raise HTTPException(status_code=400, detail="invalid_client")
        if self.client_secret and client_secret != self.client_secret:
            raise HTTPException(status_code=400, detail="invalid_client")
        entry = self._codes.pop(code, None)
        if entry is None or entry["exp"] < time.time():
            raise HTTPException(status_code=400, detail="invalid_grant")
        if entry["redirect_uri"] != redirect_uri:
            raise HTTPException(status_code=400, detail="invalid_grant")
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        if challenge != entry["code_challenge"]:
            raise HTTPException(status_code=400, detail="invalid_grant")
        if self.rotate_on_next_token:
            self.rotate_keys()
            self.rotate_on_next_token = False
        user = self.users[entry["user_key"]]
        now = int(time.time())
        kid = self.current_kid()
        priv = self._private_keys[-1]
        claims = {
            "iss": self.issuer.rstrip("/"),
            "sub": user.subject,
            "aud": self.client_id,
            "exp": now + 600,
            "iat": now,
            "nonce": entry["nonce"],
            "email": user.email,
            "email_verified": user.email_verified,
            "name": user.name,
        }
        id_token = jwt.encode(claims, priv, algorithm="RS256", headers={"kid": kid})
        return {
            "access_token": secrets.token_urlsafe(16),
            "token_type": "Bearer",
            "expires_in": 600,
            "id_token": id_token,
        }

    def build_router(self) -> APIRouter:
        router = APIRouter(tags=["fake-oidc"])

        @router.get("/.well-known/openid-configuration")
        def discovery() -> JSONResponse:
            try:
                return JSONResponse(self.discovery_document())
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc

        @router.get("/jwks")
        def jwks() -> JSONResponse:
            try:
                return JSONResponse(self.jwks())
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc

        @router.get("/authorize")
        def authorize(
            client_id: str = Query(...),
            redirect_uri: str = Query(...),
            state: str = Query(...),
            nonce: str = Query(...),
            code_challenge: str = Query(...),
            code_challenge_method: str = Query("S256"),
            user: str | None = Query(default=None),
        ) -> RedirectResponse:
            url = self.start_authorize(
                client_id=client_id,
                redirect_uri=redirect_uri,
                state=state,
                nonce=nonce,
                code_challenge=code_challenge,
                code_challenge_method=code_challenge_method,
                user_key=user,
            )
            return RedirectResponse(url, status_code=302)

        @router.post("/token")
        async def token(
            grant_type: str = Form(...),
            code: str = Form(...),
            redirect_uri: str = Form(...),
            client_id: str = Form(...),
            code_verifier: str = Form(...),
            client_secret: str | None = Form(default=None),
        ) -> JSONResponse:
            if grant_type != "authorization_code":
                raise HTTPException(status_code=400, detail="unsupported_grant")
            return JSONResponse(
                self.exchange(
                    code=code,
                    redirect_uri=redirect_uri,
                    client_id=client_id,
                    code_verifier=code_verifier,
                    client_secret=client_secret,
                )
            )

        @router.get("/logout")
        def logout(post_logout_redirect_uri: str | None = None) -> RedirectResponse:
            target = post_logout_redirect_uri or "/"
            return RedirectResponse(target, status_code=302)

        return router
