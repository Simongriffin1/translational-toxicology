# Staging OIDC acceptance plan

**Phase:** Live staging OIDC acceptance and authentication soak  
**Date:** 2026-07-15  
**Status:** Plan approved — execution requires deployed HTTPS staging + Auth0 tenant  
**Source revision:** `01cf11cc3607380ee99cf945faea9af64fc2f140`

---

## 1. Objective

Close the OIDC acceptance gap by exercising a **real external identity provider** against a **deployed HTTPS staging environment**. The in-repo fake OIDC provider remains for CI; it does not substitute for this phase.

This plan does **not** claim production readiness or regulatory compliance.

---

## 2. Selected staging identity provider

| Field | Value |
|-------|-------|
| **Provider** | [Auth0](https://auth0.com/) (dedicated staging tenant) |
| **Protocol** | OpenID Connect — Authorization Code + PKCE (S256) |
| **Why Auth0** | Standards-compliant OIDC without vendor-specific application logic; free staging tier; documented PKCE, discovery, JWKS rotation, and RP-initiated logout; widely used for pre-production validation; no code changes required beyond configuration |

**Alternatives considered:** Okta, Microsoft Entra ID, Google Identity, hosted Keycloak — all viable if they expose standard discovery, JWKS, PKCE, and HTTPS redirect URIs. Auth0 selected for operational simplicity and rotation visibility in the staging tenant dashboard.

**Not used:** In-repository fake OIDC provider (`/fake-oidc`).

---

## 3. Staging application topology

| Component | URL (assign at deploy) | Notes |
|-----------|------------------------|-------|
| Frontend (`web`) | `https://hss-staging-web.<platform>.dev` | Next.js; `NEXT_PUBLIC_API_BASE_URL` → API URL |
| API (`api`) | `https://hss-staging-api.<platform>.dev` | FastAPI; OIDC callback hosted here |
| Worker | Same platform, no public URL | Polls Postgres jobs |
| Postgres | Managed instance | Separate from production |
| Object storage | S3-compatible bucket | `STORAGE_BACKEND=s3` |

**Recommended platform:** Fly.io or Render (see [staging-architecture.md](staging-architecture.md)). No Kubernetes.

**Current state:** No live staging deployment exists in-repo as of this plan. Example templates live under `infra/staging/`. Deploy before executing acceptance flows.

---

## 4. OIDC registration (Auth0)

| Setting | Value |
|---------|-------|
| Application type | Regular Web Application (confidential) |
| **Issuer** | `https://<tenant>.us.auth0.com/` (exact, trailing slash normalized by app) |
| **Discovery URL** | `https://<tenant>.us.auth0.com/.well-known/openid-configuration` |
| **Redirect URI** | `https://hss-staging-api.<platform>.dev/auth/oidc/callback` (exact match) |
| **Post-logout redirect URI** | `https://hss-staging-web.<platform>.dev/login` (exact match) |
| **Allowed web origins** | `https://hss-staging-web.<platform>.dev` |
| **Allowed logout URLs** | `https://hss-staging-web.<platform>.dev/login` |
| **Scopes** | `openid profile email` |
| **Audience** | Default: `OIDC_CLIENT_ID` (Auth0 ID token `aud` is typically client ID) |
| **Grant types** | Authorization Code only |
| **PKCE** | Required (S256) — application sends `code_challenge` / `code_verifier` |
| **Token endpoint auth** | Client secret POST (confidential client) |

### Auth0-specific notes (isolated; not in core logic)

- Enable **OIDC Conformant** tenant (default for new tenants).
- Ensure **Email** is verified for test users used in invitation acceptance (Auth0 `email_verified` claim).
- RP-initiated logout uses Auth0 `/v2/logout` via discovery `end_session_endpoint`.
- Optional `id_token_hint` not required for MVP; local session revocation is authoritative.

---

## 5. Required application environment (staging)

```text
APP_ENV=staging
AUTH_MODE=OIDC
DEV_AUTH_ENABLED=false
SECURE_COOKIES=true
CSRF_PROTECTION_READY=true
AUTH_DEBUG_LOGGING=false

OIDC_ISSUER=https://<tenant>.us.auth0.com/
OIDC_CLIENT_ID=<from Auth0>
OIDC_CLIENT_SECRET=<from secret manager>
OIDC_REDIRECT_URI=https://hss-staging-api.<platform>.dev/auth/oidc/callback
OIDC_POST_LOGOUT_REDIRECT_URI=https://hss-staging-web.<platform>.dev/login
OIDC_SCOPES=openid profile email
# OIDC_AUDIENCE=<client_id if needed>

SESSION_SECRET=<≥32 chars, unique to staging>
SESSION_COOKIE_NAME=hss_session
SESSION_MAX_AGE=28800
SESSION_IDLE_TIMEOUT=3600

WEB_ORIGIN=https://hss-staging-web.<platform>.dev
ALLOWED_REDIRECT_ORIGINS=https://hss-staging-web.<platform>.dev
NEXT_PUBLIC_API_BASE_URL=https://hss-staging-api.<platform>.dev

STORAGE_BACKEND=s3
DEMO_SEED_ENABLED=false
TRANSCRIPTOMIC_INLINE_EXECUTE=false
ANALYSIS_PIPELINE_INLINE_EXECUTE=false
```

Fake OIDC (`/fake-oidc`) must **not** be mounted in staging (`APP_ENV=staging` + non-fake issuer).

---

## 6. Secret management

| Secret | Owner | Storage | Rotation |
|--------|-------|---------|----------|
| `OIDC_CLIENT_SECRET` | Platform / security lead | Fly/Render secrets or equivalent | 90 days or on incident |
| `SESSION_SECRET` | Platform lead | Platform secret manager | On compromise; revokes all sessions |
| `DATABASE_URL` | Platform lead | Platform secret manager | Per provider policy |
| Test user passwords | QA / platform lead | Secret manager only; never git | Per Auth0 policy |
| Invitation plaintext tokens | Ephemeral | Shown once in admin UI; stored hashed in DB | N/A |

**Emergency revocation:** Rotate Auth0 client secret; rotate `SESSION_SECRET` and `UPDATE user_sessions SET revoked_at=now()`; disable compromised Auth0 users.

**Never commit:** client secret, session secret, passwords, tokens, invitation plaintext.

---

## 7. Test users and organizations

| Identity | Purpose | Auth0 setup |
|----------|---------|-------------|
| **Test User A** | Invitation acceptance, REAL_ANALYSIS, session flows | Dedicated Auth0 user; `email_verified=true`; email e.g. `hss-staging-a@<org-domain>` |
| **Test User B** | Cross-org isolation (Org B) | Separate Auth0 user |
| **Staging Admin** | Create orgs, invitations, role changes | Auth0 user + first `organization_admin` via bootstrap script or seed |

| Organization | Members | Purpose |
|--------------|---------|---------|
| **Organization A** | User A (scientist), Staging Admin (admin) | Primary REAL_ANALYSIS workflow |
| **Organization B** | User B (read_only or scientist) | Isolation negative tests |

Bootstrap: staging admin creates Organization A via API after first OIDC login, sends invitation to User A, User A accepts in browser.

---

## 8. Expected cookies (after successful login)

| Cookie | Host | HttpOnly | Secure | SameSite | Path | Purpose |
|--------|------|----------|--------|----------|------|---------|
| `hss_session` | API host | yes | yes | Lax | `/` | Opaque session ID |
| `hss_csrf` | API host | no | yes | Lax | `/` | Double-submit CSRF token |

**Not present in browser storage:** access tokens, refresh tokens, ID tokens, authorization codes, PKCE verifiers.

Session lifetime: absolute `SESSION_MAX_AGE` (default 8h), idle `SESSION_IDLE_TIMEOUT` (default 1h).

---

## 9. Browser test matrix

| Flow | ID | Chromium | Firefox/WebKit | Automation |
|------|----|----------|----------------|------------|
| First login + invitation | A | required | optional | `e2e-staging/invitation.spec.ts` |
| Session + app access | B | required | optional | `e2e-staging/session.spec.ts` |
| REAL_ANALYSIS workflow | C | required | — | `e2e-staging/real-analysis-oidc.spec.ts` |
| Org isolation | D | required | — | manual + API checks |
| Logout + revocation | E | required | optional | `e2e-staging/logout.spec.ts` |
| Session expiration | F | required | — | manual (shortened `SESSION_IDLE_TIMEOUT`) |
| Disabled user / membership removal | G | required | — | manual |
| Invalid callback / redirect defenses | H | required | — | API + manual |
| JWKS retrieval | — | required | — | manual + fake provider rotation tests in CI |
| Key rotation (live) | — | if Auth0 tenant permits | — | conditional |
| Restart recovery | — | required | — | manual |
| Cross-browser core login/logout | — | required | one additional engine | conditional if second engine unavailable |

---

## 10. Provider logout behavior (Auth0)

| Capability | Auth0 staging |
|------------|---------------|
| `end_session_endpoint` | yes (`/v2/logout`) |
| `id_token_hint` | optional; not required for local logout |
| Post-logout redirect | yes, when `OIDC_POST_LOGOUT_REDIRECT_URI` configured |
| Upstream session termination | Auth0 SSO cookie cleared on `/v2/logout`; may not terminate all federated IdPs |

**Minimum guarantee:** `POST /auth/logout` revokes local session and clears cookies. UI must not claim full upstream termination unless verified.

---

## 11. JWKS and key rotation

1. **Live:** On login, application fetches JWKS from Auth0 `jwks_uri`; validates RS256 (or configured alg).
2. **Cache:** In-process TTL `OIDC_JWKS_CACHE_TTL_SECONDS` (default 900s); refresh on unknown `kid`.
3. **Live rotation test:** If Auth0 tenant allows key rotation on demand, rotate signing key and verify new tokens accepted after cache refresh.
4. **If rotation not triggerable:** Mark live rotation **operationally unverified**; retain fake-provider dual-key tests in `test_oidc_flow.py`.

---

## 12. Configuration validation checklist

Record each item in [acceptance/oidc-staging/ACCEPTANCE-RESULTS.md](acceptance/oidc-staging/ACCEPTANCE-RESULTS.md):

- [ ] Discovery document retrieved; issuer matches `OIDC_ISSUER`
- [ ] Authorization, token, JWKS endpoints present
- [ ] Signing algorithms in approved set (no `none`)
- [ ] Redirect URI exact match
- [ ] Post-logout URI exact match
- [ ] `WEB_ORIGIN` / `ALLOWED_REDIRECT_ORIGINS` HTTPS
- [ ] `SECURE_COOKIES=true`, `SameSite=Lax`
- [ ] CORS `allow_credentials=true` for `WEB_ORIGIN`
- [ ] Proxy forwards `X-Forwarded-Proto: https` (if applicable)
- [ ] Production refuse matrix still fails closed (automated)

---

## 13. Observability and log leakage

**Must appear (safe):** request IDs, `auth.login_*`, `auth.logout`, issuer identifier, local user ID, session row UUID (not cookie value), authz denial category.

**Must not appear:** authorization codes, access/refresh/ID tokens, session cookie values, client secret, PKCE verifier, invitation plaintext.

Post-acceptance: search staging logs for JWT-shaped strings and `Bearer eyJ`.

---

## 14. Rollback plan

1. If OIDC broken in staging: **do not** re-enable static interactive tokens or development auth in staging.
2. Temporarily set staging to maintenance mode; fix configuration or deploy previous image.
3. Rotate `SESSION_SECRET` and revoke all sessions if cookie compromise suspected.
4. Document incident per [incident-response.md](incident-response.md).

---

## 15. Evidence to retain

Directory: `docs/acceptance/oidc-staging/` (no secrets)

- Date, git SHA, app version, staging identifier
- Provider type and issuer (safe)
- Configuration checklist
- Test matrix outcomes
- Redacted screenshots
- Playwright summary (staging suite)
- Known limitations and conditional items
- Acceptance verdict

---

## 16. Exact acceptance criteria

The phase **passes** only when all are true:

1. Real external Auth0 (or equivalent) staging tenant used
2. Deployed app runs `AUTH_MODE=OIDC` over HTTPS
3. Real browser completed login
4. Invitation acceptance exercised with verified email
5. Local organization authorization verified
6. REAL_ANALYSIS workflow completed under OIDC session
7. Logout and local session revocation verified
8. Session expiration verified (shortened timeout)
9. Disabled user or membership removal revocation verified
10. Cross-organization isolation verified
11. Logs checked for token leakage
12. Production-insecure auth config still fails closed
13. Existing scientific tests remain green
14. Acceptance evidence recorded without secrets

**Conditional pass** allowed only for:

- Live JWKS key rotation not exercised (document explicitly)
- Second browser engine not tested
- Full upstream provider logout not verified

---

## 17. Automation

```bash
cd apps/web
ALLOW_STAGING_E2E=true \
STAGING_BASE_URL=https://hss-staging-web.<platform>.dev \
STAGING_API_BASE_URL=https://hss-staging-api.<platform>.dev \
STAGING_TEST_USER=hss-staging-a@example.com \
STAGING_TEST_PASSWORD=<from secret manager> \
npm run test:e2e:staging
```

Guards: refuses production-like URLs; requires explicit `ALLOW_STAGING_E2E=true`; never stores credentials in repo; traces on failure only.

Manual runbook: [staging-oidc-runbook.md](staging-oidc-runbook.md).

---

## 18. Legacy static provider

After successful staging acceptance, audit `LegacyStaticServiceTokenProvider` call sites in `auth/deps.py` and recommend removal per [known-limitations.md](known-limitations.md). Do not remove during initial staging test unless blocking.
