# Staging architecture

Simple managed topology — **no Kubernetes** unless justified in the decision log.

```
[Browser] → [Web: Next.js]
                ↓
            [API: FastAPI] ↔ [Postgres]
                ↓
            [Worker] ↔ [Object storage (S3-compatible)]
```

| Component | Staging choice |
|-----------|----------------|
| Web | Managed container / PaaS (e.g. Fly, Render, Cloud Run) |
| API | Same platform; health `/health/live` + `/health/ready` |
| Worker | Same image family; poll PG jobs |
| Postgres | Managed Postgres |
| Object storage | S3-compatible bucket |
| Secrets | Platform secret store / env injection |

See [infra/staging/](../infra/staging/) for example env and compose sketches.
Runbooks: [deployment-checklist.md](deployment-checklist.md), [rollback.md](rollback.md),
[migrations.md](migrations.md), [backups.md](backups.md).
