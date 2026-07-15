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
3. Disable insecure flags (`DEV_AUTH_ENABLED`, unintended `AUTH_MODE`, mock providers). Rotate `SESSION_SECRET` and revoke sessions if cookie compromise is suspected.
4. If data exposure: notify org admins per customer agreement; begin deletion/retention hooks.
5. Open a tracked incident with timeline, blast radius, and fix PR.

## Evidence to collect

- `APP_ENV`, `GIT_SHA`, deploy time
- Audit events for affected org/project
- Config snapshot (redacted)
- Whether LLM data-use was enabled

## After-action

Update [threat-model.md](threat-model.md) and add a regression test when a control failed.
