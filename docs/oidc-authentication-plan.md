# OIDC authentication plan

**Phase:** Replace static-token production authentication with production-capable OIDC.  
**Date:** 2026-07-15  
**Status:** Plan approved for implementation (internally consistent).  
**Non-goals:** Scientific AnalysisRun behavior; S3; live Synthesize Bio; new cloud deploy topology; compliance certification claims.

---

## 1. Current authentication architecture

| Layer | Behavior today |
|-------|----------------|
| Abstraction | `AuthPort` → `authenticate(authorization_header, organization_id_header, default_email)` → `AuthenticatedPrincipal` |
| Development | `DevelopmentAuthProvider`: `Authorization: Bearer dev:<email>` + `X-Organization-Id` |
| Staging/prod interim | `StaticTokenAuthProvider`: env JSON map token→email + org header |
| API trust | Every protected route uses `Depends(get_current_principal)` then `require_permission` / `require_project` |
| Frontend | Hard-coded `DEFAULT_DEV_AUTH`; sends Bearer `dev:` headers from the browser |
| Sessions | **None** (no cookie auth, CSRF flag `CSRF_PROTECTION_READY=false`) |
| Identity key | Email uniqueness on `users.email`; no issuer/subject |
| Membership | Local `organization_memberships.role` is authoritative |
| Audit | Domain actions only; **no** login/logout/session events |

Config keys: `AUTH_PROVIDER ∈ {development, static_token}`, `DEV_AUTH_ENABLED`, `AUTH_STATIC_TOKENS`.  
Production currently **requires** `static_token` (REVIEW B3) — this phase removes that as an accepted production mode.

---

## 2. Current development-auth behavior

- Deterministic seeded users/orgs (`make seed`).
- Production refuses `APP_ENV=production` + development provider / `DEV_AUTH_ENABLED=true`.
- Org membership and role checks still apply (no authz bypass).
- Playwright and API tests depend on this path.

**Preserve** as explicit `AUTH_MODE=DEVELOPMENT` with a visible UI banner. Separate code path from OIDC.

---

## 3. Current static-token behavior

- Bearer token looked up in `AUTH_STATIC_TOKENS` JSON → email → user + membership.
- Used as the only production-capable provider today.
- Rejects `dev:` prefix tokens.

**Disposition (this phase):**

| Rule | Decision |
|------|----------|
| Production interactive auth | **OIDC only** |
| `static_token` as `AUTH_MODE` | **Removed** |
| Legacy code | Renamed `LegacyStaticServiceTokenProvider`; gated by `LEGACY_STATIC_SERVICE_TOKEN_ENABLED` (default **false**) |
| Production start with flag true | **Refuse** |
| Interactive browser clients | Must never use legacy static tokens |
| Removal path | Delete provider + env after one staging cycle with OIDC confirmed; track in known-limitations |

---

## 4. API and frontend trust boundaries

```
Browser (Next.js :3000)
  ├── public pages (login, callback landing, error states)
  ├── after login: opaque session cookie on API origin (credentialed fetch)
  └── never stores access/refresh/ID tokens in localStorage

API (FastAPI :8000)
  ├── /auth/*           public (login start, callback, logout, session probe)
  ├── /health/*, /version  public
  ├── all other routes  authenticated
  └── authorization: local User + Membership + Permission matrix

Worker
  └── no browser sessions; uses existing Postgres job table / process-local trust
      (no new broad service-account system this phase)
```

CORS: `WEB_ORIGIN` with `allow_credentials=True`. Cookie set by API; same-site on `localhost` across ports per modern browser rules. Production: HTTPS + `Secure` cookies.

Frontend route guards are UX only. **API remains authoritative.**

---

## 5. Recommended OIDC flow

**Authorization Code Flow with PKCE (S256).**

1. `GET /auth/oidc/login?return_to=<safe path>`  
   - Create login challenge: `state`, `nonce`, `code_verifier`, `code_challenge`, expiry, hashed binding.  
   - Redirect to IdP authorize URL (from discovery).
2. IdP authenticates user → redirect `GET /auth/oidc/callback?code&state`.
3. API validates `state` (single-use), loads verifier, exchanges code (PKCE), validates ID token:
   - signature (JWKS), `iss`, `aud`, `exp`, `iat` (+ skew), `nonce`, `alg` ∈ approved set (no `none`).
4. Map `(iss, sub)` → `ExternalIdentity` → `User` (or invitation acceptance path).
5. Create server-side `UserSession`; set opaque HttpOnly cookie; revoke login challenge.
6. Redirect to safe `return_to` on `WEB_ORIGIN` only.

Discovery via issuer `.well-known/openid-configuration`. Cache document + JWKS with TTL; refresh on unknown `kid`.

---

## 6. Token and session storage strategy

| Material | Storage |
|----------|---------|
| Authorization code | Transient IdP; never persisted by HSS |
| Access / refresh / ID tokens | **Not** browser storage. Access/refresh optionally held **server-side encrypted or omitted**; MVP stores only validated claims needed for session (iss, sub, auth_time). Refresh tokens: store hashed/encrypted server-side only if silent renew is required; MVP logout clears session without mandatory refresh retention |
| Session | Row in `user_sessions`; cookie = opaque random ID (high entropy); cookie value **hashed** at rest |
| PKCE verifier / state / nonce | Short-lived `oidc_login_challenges` rows; single-use |

**Cookie:** `HttpOnly`; `Secure` when `SECURE_COOKIES=true` (required in production); `SameSite=Lax` (justified for top-level OIDC return + same-site API XHR); `Path=/`; explicit `Max-Age`; no overly broad `Domain`.

Session fixation: new session ID after login; old anonymous challenge discarded.  
Rotation: optional session ID rotate on privilege change; always revoke on high-risk events (below).

---

## 7. Identity-to-user mapping

Stable key: **`(issuer, subject)`**, not email alone.

| Field | Use |
|-------|-----|
| `issuer`, `subject` | Primary identity |
| verified email | Display; invitation matching when `email_verified` |
| display name | UI |
| Minimized claims JSON | Optional small bag (`email_verified`); **not** full ID token |

User states: `active` | `disabled` | `pending_invitation` | `deprovisioned`.

First login without membership: no org access until invitation acceptance or admin link.  
**No automatic org grant by email domain.**

Existing seeded users without OIDC binding remain usable under `DEVELOPMENT` mode only. OIDC mode requires explicit `ExternalIdentity` link or invitation acceptance (do not auto-bind on unverified email).

---

## 8. Organization membership mapping

Unchanged authority: `organization_memberships`.

OIDC proves identity. Application DB grants:

- membership  
- role  
- project access via org isolation  
- `Permission` checks  

Optional future: trusted claim→role mapping behind an explicit config flag — **out of scope** this phase (document as deferred). Default: ignore role claims from IdP.

---

## 9. Role mapping

Roles remain:

- `organization_admin`
- `scientist`
- `reviewer`
- `read_only`

Invitation specifies intended role. Acceptance cannot escalate beyond invitation role. Admins cannot invent new role strings.

---

## 10. Invitation flow

Entity `organization_invitations`:

- organization_id, email (normalized), role, inviter_user_id  
- created_at, expires_at, accepted_at, revoked_at  
- token_hash (SHA-256 of unguessable token), audit metadata  

Rules:

- Token shown once at creation; stored hashed.  
- Single-use; expire; revoke.  
- Accept only when authenticated user’s **verified** email matches (casefold), unless org admin reassigns (admin override audited).  
- No membership disclosure before auth.  
- Cross-org acceptance forbidden.  
- Prevent last-admin removal/demotion without transfer.

States: pending / accepted / revoked / expired (derived).

---

## 11. Logout and session revocation

- `POST /auth/logout` (CSRF-protected when cookie auth): mark session revoked; clear cookie; optional IdP `end_session` redirect if `OIDC_POST_LOGOUT_REDIRECT_URI` configured.  
- Immediate revoke all user sessions when: user disabled/deprovisioned; membership removed (for that org context and optionally all); ExternalIdentity disconnected.  
- Role change: revoke sessions for that user (fail-safe default).

---

## 12. Refresh-token strategy

MVP: **session lifetime** (`SESSION_MAX_AGE`) + idle timeout (`SESSION_IDLE_TIMEOUT`).  
Do not require refresh tokens for browser UX.  
If refresh tokens are present from token endpoint: store encrypted server-side only if renew is implemented; otherwise discard after ID token validation. Prefer discarding in MVP to shrink blast radius.

---

## 13. Key rotation

JWKS fetch on cache miss / unknown `kid`. Reject tokens after max JWKS fetch failures. Fake provider supports dual keys for rotation tests.

---

## 14. JWKS caching

In-process cache: `{jwks, fetched_at, ttl}`. TTL configurable (default 15m). Thread-safe. Timeout on JWKS HTTP. No permanent trust of stale keys beyond TTL + grace for in-flight validation once.

---

## 15. Clock-skew handling

`OIDC_CLOCK_SKEW_SECONDS` default 120. Reject `iat` too far in the future beyond skew; reject `exp` past skew; reject missing `exp`.

---

## 16. Audit requirements

Record (safe metadata only):

login_initiated, login_succeeded, login_failed, logout, session_expired, session_revoked,  
user_disabled, user_reenabled, invitation_created, invitation_revoked, invitation_accepted,  
membership_added, membership_removed, role_changed, organization_switched,  
authz_denied_burst (optional rate-limited).

**Never log:** codes, tokens, ID/access/refresh, PKCE verifiers, session cookie values, invitation plaintext, secrets.

---

## 17. Migration behavior

Migration `20260715_0007_oidc_auth`:

1. Add `users.status`, `users.email_verified_at` (nullable).  
2. Tables: `external_identities`, `user_sessions`, `oidc_login_challenges`, `organization_invitations`.  
3. Backfill existing users → `status=active`; **no** automatic `external_identities`.  
4. Mark legacy: config comment + `LEGACY_STATIC_SERVICE_TOKEN_*` docs.  
5. Production Settings: require `AUTH_MODE=OIDC` + OIDC vars + session secret + secure cookies; refuse DEVELOPMENT, DISABLED_FOR_TESTS, legacy static flag, weak session secret, missing issuer/client/redirect, disabled audience/issuer validation, auth debug logging.

Rollback: downgrade drops new tables/columns; restore prior `AUTH_PROVIDER` only in non-prod; production must not re-enable interactive static tokens.

Do not delete email uniqueness; link OIDC accounts explicitly.

---

## 18. Testing strategy

| Layer | Coverage |
|-------|----------|
| Unit | JWT validation, PKCE, state/nonce, open-redirect allowlist, invitation hash, last-admin, session hash |
| Integration | Fake OIDC discovery + code flow; cookie session; CSRF; production Settings refuse matrix |
| Authz | Existing org isolation + removed membership / disabled user / role change |
| Playwright | Fake OIDC login/logout/invite/org select/denials; **retain** real-analysis + result-workflow under DEVELOPMENT |

`AUTH_MODE=DISABLED_FOR_TESTS` only inside pytest fixtures that inject a principal factory — not routable via HTTP login in production builds.

---

## 19. Threats and mitigations

| Threat | Mitigation |
|--------|------------|
| Stolen browser XSS reads tokens | HttpOnly cookie; no localStorage tokens |
| Session fixation | New session after auth; invalidate challenge |
| Login CSRF | `state` + SameSite; CSRF token on logout/state-changing auth |
| Callback replay | Single-use state; one-time code exchange |
| Open redirect | Allowlist `ALLOWED_REDIRECT_ORIGINS` + path-only return_to |
| Cross-org | Unchanged 404 isolation |
| Dev auth in prod | Startup refuse |
| Static interactive tokens in prod | Startup refuse; flag off |
| Alg=none / wrong iss/aud | Strict JWT checks |
| Invitation replay/enum | Hashed single-use + constant-ish errors |
| Token leakage in logs | Redaction + audit sanitize |
| Worker as user | No session reuse for workers |

---

## 20. Rollback plan

1. Deploy OIDC behind staging IdP (or fake) first.  
2. Keep DEVELOPMENT for local/CI.  
3. If OIDC broken in staging: set non-prod `AUTH_MODE=DEVELOPMENT` temporarily — **never** reintroduce static interactive tokens to production.  
4. Alembic downgrade only if no dependent data; otherwise leave tables and feature-flag routes.  
5. Document incident: rotate `SESSION_SECRET`, revoke all sessions (`UPDATE user_sessions SET revoked_at=now()`).

---

## Canonical AUTH_MODE

```text
AUTH_MODE = DEVELOPMENT | OIDC | DISABLED_FOR_TESTS
```

Compatibility: deprecate `AUTH_PROVIDER`; if present without `AUTH_MODE`, map:

- `development` → `DEVELOPMENT`  
- `static_token` → reject at settings load with message to migrate to OIDC / legacy flag  

---

## Environment variables (planned)

| Variable | Purpose |
|----------|---------|
| `AUTH_MODE` | DEVELOPMENT \| OIDC \| DISABLED_FOR_TESTS |
| `OIDC_ISSUER` | Issuer URL |
| `OIDC_CLIENT_ID` | Client ID |
| `OIDC_CLIENT_SECRET` | Confidential clients only |
| `OIDC_REDIRECT_URI` | Callback |
| `OIDC_POST_LOGOUT_REDIRECT_URI` | Optional RP-initiated logout |
| `OIDC_SCOPES` | Default `openid profile email` |
| `OIDC_AUDIENCE` | Expected aud (default client_id) |
| `OIDC_CLOCK_SKEW_SECONDS` | Default 120 |
| `OIDC_JWKS_CACHE_TTL_SECONDS` | Default 900 |
| `SESSION_SECRET` | Signing/encryption material (≥32 chars prod) |
| `SESSION_COOKIE_NAME` | Default `hss_session` |
| `SESSION_MAX_AGE` | Absolute lifetime seconds |
| `SESSION_IDLE_TIMEOUT` | Idle seconds |
| `SECURE_COOKIES` | Required true in production |
| `ALLOWED_REDIRECT_ORIGINS` | CSV of allowed web origins |
| `CSRF_PROTECTION_READY` | Must be true when OIDC cookie sessions enabled in prod |
| `LEGACY_STATIC_SERVICE_TOKEN_ENABLED` | Default false; refused in production |
| `LEGACY_STATIC_SERVICE_TOKENS` | Renamed map; non-interactive only if ever needed |
| `DEV_AUTH_ENABLED` | DEVELOPMENT helper; refused in production |
| `AUTH_DEBUG_LOGGING` | Refused in production |

---

## Implementation sequence

1. Migration + models + enums (`UserStatus`, etc.).  
2. Settings fail-closed rewrite.  
3. OIDC client (discovery, PKCE, JWT, JWKS).  
4. Sessions + CSRF + auth routes.  
5. Principal resolution from session cookie (OIDC) / development bearer (DEVELOPMENT).  
6. Invitations + admin membership APIs.  
7. Fake OIDC provider for tests + Playwright.  
8. Frontend login/callback/logout/org selector/banners.  
9. Docs + FINAL-ACCEPTANCE.  
10. Quality gates + clean OIDC acceptance.

## Consistency checklist

- [x] One production interactive mode: OIDC  
- [x] Development preserved and labeled  
- [x] Static interactive tokens not production-viable  
- [x] Membership local, not claim-driven  
- [x] Sessions server-side; browser opaque cookie  
- [x] Invitations hashed, single-use, email-matched  
- [x] Fail-closed production Settings  
- [x] Scientific paths untouched  
- [x] Fake OIDC for CI; no live IdP dependency  
