# Deployment checklist

- [ ] `APP_ENV` set correctly (`staging` or `production`)
- [ ] Secrets injected (never committed): `DATABASE_URL`, `SYNTHESIZE_API_KEY` (if live), etc.
- [ ] Production refuse rules pass (no `DEV_AUTH_ENABLED`, no filesystem storage, no mock live path, no debug logs, no sqlite)
- [ ] `LLM_ENABLED` implies `LLM_DATA_USE_APPROVED`
- `DEMO_SEED_ENABLED=false` in production
- [ ] Migrations applied (`make migrate` / Alembic upgrade)
- [ ] Backup snapshot taken before migrate (see [backups.md](backups.md))
- [ ] Web `NEXT_PUBLIC_API_BASE_URL` points at API
- [ ] `/health/ready` returns 200 with `database=up`
- [ ] Worker process running and claiming jobs
- [ ] Rollback plan reviewed ([rollback.md](rollback.md))
