# Migrations runbook

```bash
export PATH="$HOME/.local/bin:$PATH"
cd services/api
# upgrade
DATABASE_URL=... uv run alembic upgrade head
# history
uv run alembic history
# downgrade one revision (prefer restore from backup in production)
uv run alembic downgrade -1
```

## Rules

- Never edit applied migrations in place.
- Take a backup before production upgrade.
- Application code that requires a new column must ship in the same release window as the migration.
- Demo seed is **not** a migration.
