# Incident response (lightweight)

Operational guide for suspected security or integrity incidents.
**Not** a certified IR playbook.

## Severity (examples)

| Level | Example |
|-------|---------|
| SEV1 | Cross-org data exposure; production secrets leaked |
| SEV2 | Auth misconfiguration; mock provider used as live in staging |
| SEV3 | Single-user abuse; rate-limit evasion suspected |

## Immediate actions

1. Preserve logs (request IDs, audit events) — do not scrub evidence.
2. Rotate exposed secrets (`SYNTHESIZE_API_KEY`, DB credentials, etc.).
3. Disable insecure flags (`DEV_AUTH_ENABLED`, unintended `AUTH_MODE`, mock providers). Rotate `SESSION_SECRET` and revoke sessions if cookie compromise is suspected. For OIDC staging/production: rotate IdP client secret and revoke Auth0 (or equivalent) users if credentials leaked.
4. If data exposure: notify org admins per customer agreement; begin deletion/retention hooks.
5. Open a tracked incident with timeline, blast radius, and fix PR.

## OIDC-specific recovery

1. Confirm local sessions revoked (`user_sessions.revoked_at`).
2. Confirm opaque cookies cleared for affected clients.
3. Re-invite or re-enable users only via explicit admin action.
4. Search logs for token-shaped leakage before sharing evidence externally.
5. Follow [staging-oidc-runbook.md](staging-oidc-runbook.md) rollback if the incident is staging-scoped.

## Evidence to collect

- `APP_ENV`, `GIT_SHA`, deploy time
- Audit events for affected org/project
- Config snapshot (redacted)
- Whether LLM data-use was enabled

## After-action

Update [threat-model.md](threat-model.md) and add a regression test when a control failed.
