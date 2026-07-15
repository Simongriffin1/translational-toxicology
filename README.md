# Human Safety Simulator

Research-use decision-support platform for translational toxicology and experiment prioritization.

**This product does not determine whether a drug is clinically safe.** Outputs are molecular hypotheses and prioritization aids that require experimental validation.

Primary agent manual: [AGENTS.md](AGENTS.md). Architecture: [docs/architecture.md](docs/architecture.md).

## Tooling

| Layer             | Choice                                                   |
| ----------------- | -------------------------------------------------------- |
| Node workspaces   | **npm** (`apps/*`, `packages/*`)                         |
| Python workspaces | **uv** (`services/api`, `services/worker`, `scientific`) |
| Database          | PostgreSQL 16 (Docker Compose / Codespaces)              |

## Codespaces-first setup (recommended)

Local Docker Desktop on macOS is **not** required. Prefer GitHub Codespaces or another Linux remote environment.

1. Open the repository in a **GitHub Codespace** (`.devcontainer/devcontainer.json` installs Node 22, Python 3.12, uv, and Docker-in-Docker).
2. In the Codespace terminal:

```bash
export PATH="$HOME/.local/bin:$PATH"
make setup
make db-up
make migrate
make seed     # development orgs/users (refuses APP_ENV=production)
```

3. Start services (separate terminals):

```bash
make api      # http://localhost:8000
make web      # http://localhost:3000
make worker   # Phase 1/2: startup readiness check (--once)
```

4. Verify:

```bash
curl -s http://localhost:8000/health/live
curl -s http://localhost:8000/health/ready
curl -s http://localhost:8000/version
```

The web home page shows API reachability using shared `@hss/contracts` schemas.

### Environment

```bash
cp .env.example .env   # done automatically by make setup when missing
```

`.env.example` contains usable local defaults (Postgres user/password `hss`/`hss`, development auth enabled). Never commit a real `.env` with secrets.

## Authentication

Development (`AUTH_MODE=DEVELOPMENT`):

- `Authorization: Bearer dev:<email>`
- `X-Organization-Id: <uuid>`

Staging/production (`AUTH_MODE=OIDC`): browser uses opaque session cookies after OIDC login. Staging acceptance plan: [docs/staging-oidc-acceptance-plan.md](docs/staging-oidc-acceptance-plan.md). Runbook: [docs/staging-oidc-runbook.md](docs/staging-oidc-runbook.md).

`DEV_AUTH_ENABLED` / `AUTH_MODE=DEVELOPMENT` **cannot** be used when `APP_ENV=production` (fail closed).

Staging Playwright (manual, never PR CI):

```bash
cd apps/web && ALLOW_STAGING_E2E=true STAGING_BASE_URL=https://... \
  STAGING_API_BASE_URL=https://... STAGING_TEST_USER=... STAGING_TEST_PASSWORD=... \
  npm run test:e2e:staging
```

## Make targets

| Target                                                            | Purpose                                                |
| ----------------------------------------------------------------- | ------------------------------------------------------ |
| `make setup`                                                      | `npm install`, `uv sync`, copy `.env.example` → `.env` |
| `make db-up` / `db-down`                                          | Start/stop Postgres via `infra/docker-compose.yml`     |
| `make migrate`                                                    | Alembic upgrade head                                   |
| `make dev`                                                        | Print how to run api/web/worker                        |
| `make api` / `web` / `worker`                                     | Run individual processes                               |
| `make format` / `lint` / `typecheck` / `test` / `build` / `clean` | Quality suite                                          |

## Tests

```bash
export PATH="$HOME/.local/bin:$PATH"
make test
```

Or selectively:

```bash
uv run pytest scientific/tests services/api/tests services/worker/tests -q
npm run test
```

API tests use SQLite (UUID-compatible SQLAlchemy types) and do not require Postgres. Integration against Compose Postgres is optional via `DATABASE_URL`.

## Monorepo layout

```
apps/web                 Next.js frontend
services/api             FastAPI + SQLAlchemy + Alembic
services/worker          Background worker scaffold
packages/contracts       Shared Zod contracts
packages/config          Shared env validation
packages/ui              Shared UI placeholder
scientific               Scientific package scaffold
infra                    Docker Compose (Postgres)
docs                     Product and governance docs
```

## Analysis runs (real vs fictional)

Two **explicit** modes (never inferred from names):

| Mode | Behavior |
|------|----------|
| `REAL_ANALYSIS` | Loads a validated `DatasetVersion` and runs staged `hss_scientific` engines |
| `FICTIONAL_DEMO` | Synthetic packaged results only; watermarked; does **not** analyze uploads |

Docs: [real-analysis-walkthrough.md](docs/real-analysis-walkthrough.md), [analysisrun-integration-plan.md](docs/analysisrun-integration-plan.md), [demo-walkthrough.md](docs/demo-walkthrough.md).

## Phase status

Foundation through AnalysisRun↔real pipeline integration and OIDC implementation are in-tree.
Live staging OIDC acceptance against Auth0 is prepared but **not yet executed** pending HTTPS staging deploy
([docs/acceptance/oidc-staging/ACCEPTANCE-RESULTS.md](docs/acceptance/oidc-staging/ACCEPTANCE-RESULTS.md)).
Product outputs remain research-use only — not clinical safety determinations.
