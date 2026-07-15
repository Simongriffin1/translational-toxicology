# Authentication architecture

See also: [oidc-authentication-plan.md](oidc-authentication-plan.md).

## Modes

| `AUTH_MODE` | Use |
|-------------|-----|
| `DEVELOPMENT` | Deterministic Bearer `dev:<email>` + `X-Organization-Id`. Visible UI banner. Refused in production. |
| `OIDC` | Authorization Code + PKCE; server-side sessions; opaque HttpOnly cookie. Required in production. |
| `DISABLED_FOR_TESTS` | Non-HTTP test helper mode; refused in production. |

## Production

Production fails closed unless: `AUTH_MODE=OIDC`, strong `SESSION_SECRET`, `SECURE_COOKIES=true`, `CSRF_PROTECTION_READY=true`, HTTPS redirect URI / web origin, issuer+client+redirect configured, issuer/audience validation enabled, no development auth, no legacy static service tokens.

## Legacy static tokens

`LEGACY_STATIC_SERVICE_TOKEN_ENABLED` default **false**, refused in production. Not for interactive users. Removal path documented in known-limitations.
