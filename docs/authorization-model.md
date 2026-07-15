# Authorization model

OIDC proves **identity**. Local DB proves **authorization**.

## Roles

`organization_admin`, `scientist`, `reviewer`, `read_only` — see `policies/authorization.py`.

Organization admins uniquely hold `membership:admin` (invite, revoke, role change, remove, disable).

## Rules

- No domain auto-join by email.
- Membership checks on every protected project/org resource.
- Cross-organization access returns **404** (no existence leak).
- Role changes and membership removal revoke user sessions (fail-safe).
- Last `organization_admin` cannot be demoted/removed without transfer.
