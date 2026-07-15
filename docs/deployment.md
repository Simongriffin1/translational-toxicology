# Deployment

## Environments

| Environment               | Purpose                                  |
| ------------------------- | ---------------------------------------- |
| Codespaces / remote Linux | Primary development for thin-client Macs |
| Local (optional)          | Light editing; Postgres may be remote    |
| Staging                   | Pre-production validation                |
| Production                | Customer workloads                       |

## Constraints

- Do not require Docker Desktop on developer Macs.
- Significant workloads run in Codespaces or remote Linux.
- Keep idle memory low; services independently runnable.
- No large datasets or GPU stacks during setup.
- No Kubernetes by default — see [staging-architecture.md](staging-architecture.md).

## Runtime topology

- `web` (Next.js)
- `api` (FastAPI + migrations)
- `worker` (job consumer)
- PostgreSQL (managed in cloud)
- Object storage: local FS in dev, S3-compatible in staging/prod

## Configuration

Validated environment variables via Python `hss_api.config.Settings` and `packages/config`.
`.env.example` without credentials.

**Production startup refuses** insecure settings: development auth, missing OIDC config,
disabled issuer/audience validation, weak session secrets, insecure cookies, CSRF not ready,
filesystem storage, sqlite, debug logs, unintended mock generation, demo seed flag,
LLM without data-use approval, missing Sentry DSN when that backend is selected,
legacy static service tokens.

## Health & shutdown

API: `GET /health/live`, `GET /health/ready`, `GET /version`.
Readiness returns 503 while graceful drain is active.
Frontend displays API reachability.

## Observability

- Structured JSON logs with secret redaction
- Metrics / error-tracking abstractions (`noop` default)
- Worker job timing hooks

## Docs

- [staging-architecture.md](staging-architecture.md)
- [deployment-checklist.md](deployment-checklist.md)
- [rollback.md](rollback.md) · [migrations.md](migrations.md) · [backups.md](backups.md)
- [threat-model.md](threat-model.md) · [privacy-model.md](privacy-model.md)
- [incident-response.md](incident-response.md) · [data-retention.md](data-retention.md)

## CI/CD sketch

GitHub Actions quality gates (including adversarial CI-safe subset) → build → deploy staging → promote production with approvals.
Heavier adversarial suite: `.github/workflows/adversarial-heavy.yml` (`workflow_dispatch`).

## Compliance

This product does **not** claim HIPAA, GxP, or SOC 2 compliance.
