# Decision log

Format: date, decision, rationale, alternatives, unresolved follow-ups.

## 2026-07-14 — Monorepo layout

- **Decision:** Use `apps/web`, `services/api`, `services/worker`, `packages/{contracts,ui,config}`, `scientific`, `infra`, `docs`, `tests`.
- **Rationale:** Clear boundaries between UI, API, jobs, shared contracts, and scientific code.
- **Alternatives:** Single package; polyrepo.
- **Follow-ups:** None for layout.

## 2026-07-14 — npm workspaces + uv

- **Decision:** Use **npm workspaces** for Node (`apps/*`, `packages/*`) and **uv** workspaces for Python (`services/api`, `services/worker`, `scientific`).
- **Rationale:** Root `package.json` / `pyproject.toml` already scaffolded this way; uv is fast for Codespaces; npm avoids introducing pnpm to a Codespaces-first workflow.
- **Alternatives:** pnpm/yarn; poetry/pip-tools.
- **Follow-ups:** Revisit pnpm only if workspace install performance becomes an issue.

## 2026-07-14 — Jobs without Redis

- **Decision:** PostgreSQL-backed jobs first; interface for Temporal later.
- **Rationale:** Fewer moving parts; Codespaces-friendly; adequate for MVP.
- **Alternatives:** Celery+Redis; Temporal immediately.
- **Follow-ups:** Revisit when job volume or orchestration complexity grows.

## 2026-07-14 — Thin-client / Codespaces-first

- **Decision:** Do not require Docker Desktop on developer Macs; support Codespaces/devcontainers with Compose Postgres only.
- **Rationale:** Older Intel Mac as thin client.
- **Follow-ups:** Documented minimum Codespaces size (4 vCPU / 8 GB) in `.devcontainer/devcontainer.json`.

## 2026-07-14 — Claim language

- **Decision:** Research-use decision support only; enforce observed/generated/inferred labels and caveat UX.
- **Follow-ups:** Legal review of wording templates.

## 2026-07-14 — Development auth fail-closed

- **Decision:** `DevelopmentAuthProvider` refuses initialization and settings validation rejects `DEV_AUTH_ENABLED=true` when `APP_ENV=production`.
- **Rationale:** Prevent accidental insecure auth in production; adapter port remains for future IdP.
- **Alternatives:** Feature flag only in gateway; always-on mock.
- **Follow-ups:** Choose external IdP (item 6 below).

## 2026-07-14 — Development DB seed CLI

- **Decision:** Provide `make seed` (`hss_api.cli_seed`) with stable UUIDs for Org A/B and labeled users; refuse when `APP_ENV=production`.
- **Rationale:** Project API routes need memberships for local/Codespaces smoke testing; keeping seed out of migrations avoids production data pollution.
- **Alternatives:** Alembic data migration; auto-seed on API startup.
- **Follow-ups:** Replace with IdP-provisioned identities in production.

## 2026-07-14 — Phase 3 ontology + validation stance

- **Decision:** Store ontology free text as unresolved mappings; reject/flag experiment definitions for missing comparator, bad dose units, negative time points, unsupported species, and bad assay combinations. Unrecognized target IDs are assignable but flagged.
- **Rationale:** Prompt 4 requires typed experiment schema without silently promoting free text to canonical ontology values; blocks bad experimental metadata early.
- **Alternatives:** Hard-fail all unrecognized targets; LLM parsing of free text (deferred).
- **Follow-ups:** Replace fixture target/species recognition with typed ontology adapters.

## 2026-07-14 — Synthesize Bio credentials and Phase 5 provider

- **Decision:** Treat `SYNTHESIZE_API_KEY` as the official credential environment variable (pysynthbio / Synthesize Bio docs). Accept `SYNTHBIO_API_KEY` as an optional alias only. Integration disabled by default; `TRANSCRIPTOMIC_GENERATION_MODE=mock|live` must be explicit; live mode fail-closed without credentials; never silent mock fallback.
- **Rationale:** Product prompt used `SYNTHBIO_API_KEY`; vendor docs use `SYNTHESIZE_API_KEY`. Official name wins; alias avoids breakage.
- **Adapter APIs used:** `pysynthbio.list_models`, `get_example_query`, `predict_query` (+ session `set_synthesize_token`). Self-hosted Arrow / download-URL flows deferred as not needed for MVP wrapping.
- **Alternatives:** Require only the product-prompt name; call undocumented REST fields directly.
- **Follow-ups:** Align `docs/implementation-plan.md` phase numbers (plan Phase 6 vs product prompt Phase 5); reconcile Alembic ordering with Phase 4 evidence migration if both land close together.

## 2026-07-14 — Synthesize Bio credential env name

- **Decision:** Official credential environment variable is **`SYNTHESIZE_API_KEY`** (matches pysynthbio docs). Accept **`SYNTHBIO_API_KEY`** as an optional alias for older product-prompt wording; document the official name in `.env.example` and settings validation. Never log key values.
- **Rationale:** Avoid inventing undocumented API fields; align with upstream SDK auth.
- **Alternatives:** Alias-only; require both names.
- **Follow-ups:** Prefer deprecating the alias once operators standardize on `SYNTHESIZE_API_KEY`.

## 2026-07-14 — Transcriptomic generation fail-closed + mock-explicit

- **Decision:** Integration disabled by default (`TRANSCRIPTOMIC_GENERATION_ENABLED=false`). Mock mode requires explicit `TRANSCRIPTOMIC_GENERATION_MODE=mock`. Live mode without credentials fails closed (settings validation + factory); no silent mock fallback.
- **Rationale:** Permanent integrity rules 18–19; generated data must be unmistakable from observed and from mock fixtures.
- **Follow-ups:** Optional live smoke suite behind secrets in CI (not required for merge).

## 2026-07-14 — Documented pysynthbio call surface only

- **Decision:** Live adapter calls only documented SDK entry points: `list_models`, `get_example_query`, `predict_query(query, model_id=...)`, and `set_synthesize_token` for non-interactive auth. Client timeout via `ThreadPoolExecutor`; do not pass undocumented `poll_*` kwargs.
- **Rationale:** Prompt constraint — do not invent undocumented API fields.
- **Follow-ups:** Revisit if pysynthbio documents async/poll parameters officially.

## Unresolved decisions

1. ~~Node package manager: npm vs pnpm vs yarn~~ → **Resolved: npm.**
2. ~~Python env tool: uv vs poetry vs pip-tools~~ → **Resolved: uv.**
3. Plotly vs alternatives for primary viz.
4. Exact MVP pathway database (Reactome vs other).
5. Hosting target for staging/production (AWS/GCP/Azure).
6. External IdP choice for production auth.
7. Scientific open questions listed in [scientific-methods.md](scientific-methods.md).
8. ~~When to land Phase 2 `/projects` UI + Playwright~~ → Phase 3 landed guided project/candidate UI + minimal Playwright.
9. When to enable live Synthesize Bio smoke tests in CI (needs secret store).
10. Reconciliation of product-prompt phase numbering (Phase 5 = Synthesize adapter) vs `implementation-plan.md` (Phase 6).
