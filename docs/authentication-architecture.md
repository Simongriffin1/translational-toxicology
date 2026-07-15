# Authentication architecture

See also: [oidc-authentication-plan.md](oidc-authentication-plan.md), [staging-oidc-acceptance-plan.md](staging-oidc-acceptance-plan.md).

## Modes

| `AUTH_MODE` | Use |
|-------------|-----|
| `DEVELOPMENT` | Deterministic Bearer `dev:<email>` + `X-Organization-Id`. Visible UI banner. Refused in production. |
| `OIDC` | Authorization Code + PKCE; server-side sessions; opaque HttpOnly cookie. Required in production; required for staging acceptance. |
| `DISABLED_FOR_TESTS` | Non-HTTP test helper mode; refused in production. |

## Frontend trust boundary

| Mode | Browser behavior |
|------|------------------|
| `DEVELOPMENT` | API clients send Bearer `dev:` headers (labeled banner). |
| `OIDC` | Credentialed fetches to the API origin; session established via `/auth/oidc/callback`; CSRF double-submit on mutating cookie routes. No ID/access/refresh tokens in `localStorage`. |

The frontend never treats client-visible role fields as authoritative. Authorization remains server-side.

## Production

Production fails closed unless: `AUTH_MODE=OIDC`, strong `SESSION_SECRET`, `SECURE_COOKIES=true`, `CSRF_PROTECTION_READY=true`, HTTPS redirect URI / web origin, issuer+client+redirect configured, issuer/audience validation enabled, no development auth, no legacy static service tokens.

## Staging acceptance

Staging OIDC soak uses a real IdP (Auth0 selected). CI continues to use the in-repo fake provider. Live results: [acceptance/oidc-staging/ACCEPTANCE-RESULTS.md](acceptance/oidc-staging/ACCEPTANCE-RESULTS.md). Runbook: [staging-oidc-runbook.md](staging-oidc-runbook.md).

## Legacy static tokens

`LEGACY_STATIC_SERVICE_TOKEN_ENABLED` default **false**, refused in production. Not for interactive users.

### Remaining call sites (post-staging audit)

| Location | Behavior |
|----------|----------|
| `hss_api.auth.static_token.LegacyStaticServiceTokenProvider` | Bearer token → email lookup |
| `hss_api.auth.deps.get_auth_provider` | Instantiates when flag enabled and non-production |
| `hss_api.auth.deps.get_current_principal` | After missing session cookie, may use legacy provider if flagged |

**Recommendation after successful staging soak:** time-bounded deprecation — remove the flag and provider within one release cycle unless a narrowly scoped machine-to-machine service account is explicitly required (then isolate behind a non-interactive service auth path, not browser login). Do not keep it as an undocumented interactive option.
