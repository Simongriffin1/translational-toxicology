# Security

## Principles

- Secrets only from environment variables or approved secret stores.
- Organization isolation enforced server-side.
- Explicit authorization policies (not ad-hoc checks).
- Redacted logging; no raw uploaded datasets in logs or audit metadata.
- Development auth providers must be impossible to enable accidentally in production.

## Authentication

- Explicit `AUTH_MODE`: `DEVELOPMENT` | `OIDC` | `DISABLED_FOR_TESTS`.
- Production interactive auth is **OIDC only** (Authorization Code + PKCE, server-side sessions).
- Staging acceptance uses a **real** IdP (Auth0 selected); see [staging-oidc-acceptance-plan.md](staging-oidc-acceptance-plan.md).
- Development auth remains deterministic and visibly labeled; refused in production.
- Legacy interactive static bearer tokens are **not** accepted in production.
- Secrets for OIDC client and session signing live in the deployment platform secret manager only.
- Organization isolation enforced server-side.
- Explicit authorization policies (not ad-hoc checks).
- Redacted logging; no raw uploaded datasets in logs or audit metadata.
- Development auth providers must be impossible to enable accidentally in production.

Details: [authentication-architecture.md](authentication-architecture.md), [session-management.md](session-management.md).

## Authorization roles

`organization_admin`, `scientist`, `reviewer`, `read_only`.

Cross-organization access of projects (read, update, archive, or existence inference) is forbidden.

## LLM and data

- Default deny for sending uploads to LLMs.
- Minimize and aggregate with explicit permit paths.

## Transport and storage

- TLS in deployed environments.
- Encrypted object storage in production.
- Content hashes for integrity.
- Uploads validated for extension, MIME, size, and path traversal; storage keys are content-addressed safe names.
- Object storage goes through typed adapters (`LocalFilesystemStorage` in development; S3-compatible interface for production).
- Artifacts are immutable by default; soft-delete + retention policy hooks gate permanent removal (see `DefaultRetentionPolicy`).
- Retention MVP: immutable artifacts cannot be hard-deleted until soft-deleted; after soft-delete, a configurable grace period (default 30 days) must elapse before `RetentionDecision.may_delete`. Scheduled purge jobs are not yet wired.
- Malware-scanning hook (`MalwareScanPort`) is required in the ingest path; MVP uses a no-op scanner for development only.

## CI / supply chain

Secret scanning and dependency scanning in GitHub Actions.

## Incident posture

Prefer fail-closed on authz and scientific labeling errors.

See also: [threat-model.md](threat-model.md), [privacy-model.md](privacy-model.md),
[incident-response.md](incident-response.md), [data-retention.md](data-retention.md).

**Compliance note:** This document does not claim HIPAA, GxP, or SOC 2 certification.
