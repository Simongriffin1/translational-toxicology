# Rollback runbook

1. Identify failing release (`GIT_SHA`, deploy timestamp).
2. Stop worker drain if mid-migration risk; keep API readiness returning 503 if draining.
3. Redeploy previous known-good image/SHA.
4. If migration went forward incompatibly: follow [migrations.md](migrations.md) downgrade only with backup restore preference.
5. Verify `/health/ready` and a smoke project list for a staging org.
6. Record incident if user-visible impact.
