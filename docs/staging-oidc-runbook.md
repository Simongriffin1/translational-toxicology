# Staging OIDC runbook

Operational steps for Auth0 + HTTPS staging acceptance.
See also: [staging-oidc-acceptance-plan.md](staging-oidc-acceptance-plan.md).

---

## Prerequisites

1. Staging web + API + worker + managed Postgres + S3 bucket deployed.
2. Auth0 staging tenant and Regular Web Application created.
3. Secrets stored in the platform secret manager (never in git).
4. Test users A/B and admin created in Auth0 with verified emails.
5. Application revision tagged; `GIT_SHA` set at deploy.

---

## 1. Register Auth0 application

1. Applications → Create → Regular Web Application.
2. Allowed Callback URLs:

   `https://<api-host>/auth/oidc/callback`

3. Allowed Logout URLs:

   `https://<web-host>/login`

4. Allowed Web Origins:

   `https://<web-host>`

5. Copy Domain, Client ID, Client Secret into the secret manager.

---

## 2. Configure staging secrets

Set at minimum:

| Variable | Notes |
|----------|-------|
| `AUTH_MODE` | `OIDC` |
| `APP_ENV` | `staging` |
| `OIDC_ISSUER` | `https://<tenant>.us.auth0.com/` |
| `OIDC_CLIENT_ID` | From Auth0 |
| `OIDC_CLIENT_SECRET` | Secret manager |
| `OIDC_REDIRECT_URI` | Exact callback URL |
| `OIDC_POST_LOGOUT_REDIRECT_URI` | `https://<web-host>/login` |
| `SESSION_SECRET` | ≥32 random chars |
| `SECURE_COOKIES` | `true` |
| `CSRF_PROTECTION_READY` | `true` |
| `WEB_ORIGIN` | `https://<web-host>` |
| `ALLOWED_REDIRECT_ORIGINS` | Same as `WEB_ORIGIN` |
| `NEXT_PUBLIC_API_BASE_URL` | `https://<api-host>` |
| `DEV_AUTH_ENABLED` | `false` |
| `AUTH_DEBUG_LOGGING` | `false` |
| `DEMO_SEED_ENABLED` | `false` |

Restart API and web after secret injection.

---

## 3. Validate discovery

```bash
curl -sS "$OIDC_ISSUER/.well-known/openid-configuration" | jq '{issuer,authorization_endpoint,token_endpoint,jwks_uri,end_session_endpoint}'
curl -sS "$OIDC_ISSUER/.well-known/jwks.json" | jq '.keys | length'
curl -sS "https://<api-host>/health/ready"
curl -sS "https://<api-host>/auth/mode"
# Expect: {"auth_mode":"OIDC","development_banner":false,"login_path":"/auth/oidc/login"}
```

---

## 4. Bootstrap organization and invitation

1. Log in as Staging Admin via browser OIDC.
2. Create Organization A (API or admin UI).
3. `POST /organizations/{id}/invitations` for Test User A with role `scientist`.
4. Copy invitation token **once** (do not commit).
5. Open invitation acceptance in a clean browser profile; complete OIDC login; accept.

---

## 5. Manual browser flows (A–H)

Execute the matrix in the acceptance plan. Record outcomes in
`docs/acceptance/oidc-staging/ACCEPTANCE-RESULTS.md`.

**Session expiration (Flow F):** temporarily set `SESSION_IDLE_TIMEOUT=60`, restart API,
log in, idle >60s, confirm session rejected, restore timeout.

---

## 6. Automated staging Playwright

```bash
cd apps/web
export ALLOW_STAGING_E2E=true
export STAGING_BASE_URL=https://<web-host>
export STAGING_API_BASE_URL=https://<api-host>
export STAGING_TEST_USER=<from secret manager>
export STAGING_TEST_PASSWORD=<from secret manager>
# optional: export STAGING_INVITATION_URL=...
# optional: export STAGING_E2E_FIREFOX=true
npm run test:e2e:staging
```

Do **not** paste passwords into chat, evidence docs, or tickets.

---

## 7. Log leakage review

Search staging logs after the acceptance window for:

- `eyJ` (JWT-shaped)
- `authorization_code`
- `id_token`
- `refresh_token`
- `hss_session=`
- client secret substrings

Confirm structured auth events contain only safe identifiers.

---

## 8. Restart recovery

1. Redeploy or restart API process; existing valid session should remain (Postgres-backed).
2. Restart web; cookies still sent to API origin.
3. Restart worker; sessions unaffected.
4. If DB restart: sessions fail until DB recovers (fail closed).

---

## 9. Rollback

1. Do not enable `AUTH_MODE=DEVELOPMENT` or legacy static tokens on staging as a permanent fix.
2. Roll back container image if code defect.
3. On cookie compromise: rotate `SESSION_SECRET`, revoke all `user_sessions`, rotate Auth0 client secret.

---

## 10. Evidence

Update `docs/acceptance/oidc-staging/ACCEPTANCE-RESULTS.md` with date, git SHA, matrix,
and verdict. Redact screenshots. Do not attach HAR/traces containing tokens.
