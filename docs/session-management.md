# Session management

Server-side `user_sessions` rows; browser holds opaque `SESSION_COOKIE_NAME` (HttpOnly) + readable CSRF cookie.

| Property | Behavior |
|----------|----------|
| Absolute expiry | `SESSION_MAX_AGE` |
| Idle expiry | `SESSION_IDLE_TIMEOUT` |
| Fixation | New session after login; login challenges single-use |
| Revocation | Logout; user disable; membership/role high-risk changes |
| CSRF | Double-submit header `CSRF_HEADER_NAME` vs cookie for mutating cookie-auth routes |
| Staging | `SECURE_COOKIES=true` over HTTPS; cookie host is the API origin |

Raw access/refresh/ID tokens are never stored in `localStorage`.

Postgres-backed sessions remain valid across **stateless API process restarts** until expired or revoked. Session cookie values are hashed at rest; audit logs may reference the session row UUID, never the raw cookie.

Staging expiration soak: temporarily lower `SESSION_IDLE_TIMEOUT`, confirm rejection, restore. See [staging-oidc-runbook.md](staging-oidc-runbook.md).
