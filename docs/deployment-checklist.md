# Deployment checklist

- [ ] `APP_ENV` set correctly (`staging` or `production`)
- [ ] Secrets injected (never committed): `DATABASE_URL`, `OIDC_CLIENT_SECRET`, `SESSION_SECRET`, `SYNTHESIZE_API_KEY` (if live), etc.
- [ ] Staging/production refuse rules pass (no `DEV_AUTH_ENABLED`, `AUTH_MODE=OIDC` for staging acceptance, no filesystem storage in production, no mock live path, no debug logs, no sqlite)
- [ ] OIDC redirect URI exact-match registered at IdP; discovery issuer matches `OIDC_ISSUER`
- [ ] `SECURE_COOKIES=true`, `CSRF_PROTECTION_READY=true` for OIDC cookie sessions
- [ ] `LLM_ENABLED` implies `LLM_DATA_USE_APPROVED`
- [ ] `DEMO_SEED_ENABLED=false` in production
- [ ] Migrations applied (`make migrate` / Alembic upgrade)
- [ ] Backup snapshot taken before migrate (see [backups.md](backups.md))
- [ ] Web `NEXT_PUBLIC_API_BASE_URL` points at API
- [ ] `/health/ready` returns 200 with `database=up`
- [ ] `/auth/mode` reports `OIDC` with `development_banner=false` in staging
- [ ] Worker process running and claiming jobs
- [ ] Rollback plan reviewed ([rollback.md](rollback.md))
- [ ] Staging OIDC runbook followed when accepting auth ([staging-oidc-runbook.md](staging-oidc-runbook.md))
