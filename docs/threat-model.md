# Threat model (research-use decision-support)

Scope: Human Safety Simulator API, web, worker, Postgres, and object storage.
**Not** a formal certification audit.

## Assets

- Organization-isolated projects, candidates, evidence, datasets, simulation/analysis outputs
- Credentials / API keys (`SYNTHESIZE_API_KEY`, future IdP secrets)
- Audit logs and structured operational logs

## Actors

| Actor | Intent |
|-------|--------|
| Authenticated scientist | Legitimate use within org |
| Cross-org peer | Accidental or malicious cross-tenant read |
| External attacker | Credential stuffing, abuse, upload attacks |
| Insider | Exfiltrate datasets or enable insecure config |
| Supply chain | Compromised dependency |

## Key threats & mitigations

| Threat | Mitigation |
|--------|------------|
| OIDC callback replay / login CSRF | Single-use state + PKCE; CSRF on mutating session routes |
| Open redirect after login | `ALLOWED_REDIRECT_ORIGINS` allowlist |
| Staging IdP misconfiguration | Fail-closed Settings; discovery issuer equality; HTTPS redirect URIs |
| Session cookie theft / XSS | HttpOnly opaque session; no tokens in localStorage |
| Dev auth in production | Startup refuse (`AUTH_MODE` / `DEV_AUTH_ENABLED`) |
| Static interactive tokens in production | Startup refuse; OIDC required |
| Cross-org data access | Server-side org isolation; 404 on unknown IDs |
| Mock providers in production | Startup refuse mock generation mode |
| Path traversal / formula CSV | Ingest security validators |
| Secret leakage in logs | Structlog redaction processor |
| LLM exfil of uploads | Default deny; `LLM_DATA_USE_APPROVED` required |
| Abuse / DoS | Rate-limit abstraction (per-process MVP) |
| Insecure storage | Production refuses filesystem backend |

## Out of scope (residual)

Physical facility, cloud IAM misconfiguration outside app config, sophisticated timing side channels, end-user screenshot exfiltration.
