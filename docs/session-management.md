# Session management

Server-side `user_sessions` rows; browser holds opaque `SESSION_COOKIE_NAME` (HttpOnly) + readable CSRF cookie.

| Property | Behavior |
|----------|----------|
| Absolute expiry | `SESSION_MAX_AGE` |
| Idle expiry | `SESSION_IDLE_TIMEOUT` |
| Fixation | New session after login; login challenges single-use |
| Revocation | Logout; user disable; membership/role high-risk changes |
| CSRF | Double-submit header `CSRF_HEADER_NAME` vs cookie for mutating cookie-auth routes |

Raw access/refresh/ID tokens are never stored in `localStorage`.
