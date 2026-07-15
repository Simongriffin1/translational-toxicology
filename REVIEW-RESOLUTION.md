# REVIEW-RESOLUTION.md

Resolutions for blocking findings in [REVIEW.md](REVIEW.md). Non-blocking items deferred unless noted.

## B1 — AnalysisRun invented demo science without explicit fixture flag

| Field | Detail |
|-------|--------|
| **Original finding** | `use_demo_fixture=false` still applied `build_demo_fixture` when `outcome in {succeeded, partial}` |
| **Root cause** | Create branch used `if use_demo_fixture or outcome in {"succeeded", "partial"}` |
| **Files changed** | `services/api/src/hss_api/repositories/analysis_runs.py`, `schemas/analysis_run.py`, `routes/runs.py`, `services/analysis_report.py`, `packages/contracts/src/runs.ts`, related tests |
| **Test added** | `test_non_fixture_succeeded_does_not_invent_demo_genes` |
| **Evidence** | Non-fixture succeeded → HTTP 422; fixture path stamps `FICTIONAL DEMO FIXTURE`, `engines_executed_on_project_data=false`, processing steps exclude claimed DE/ORA engines; `229` pytest green after fix |
| **Remaining limitations** | Real AnalysisRun pipeline still not wired to project datasets; explicit demo fixture or `/analyses/*` required |
| **Residual risk** | User confusion if UI defaults remount without reading the amber banner |

## B2 — New-run UX implied linked packaging while ignoring datasets

| Field | Detail |
|-------|--------|
| **Original finding** | Page subtitle claimed packaging linked inputs; always sent empty IDs + fixture |
| **Root cause** | Demo packaging shipped without explicit labeling or opt-in copy |
| **Files changed** | `apps/web/.../simulations/new/page.tsx`, RunNav label, report fixture warnings |
| **Test added** | Covered via B1 API assertions on warnings/reproducibility; UI checkbox `use-demo-fixture` + banner `demo-fixture-banner` |
| **Evidence** | UI shows FICTIONAL DEMO FIXTURE banner; checkbox required for fixture; defaults contract `use_demo_fixture=false` |
| **Remaining limitations** | Form still does not wire real candidate/dataset pickers for non-demo runs |
| **Residual risk** | Operator skips banner |

## B3 — No production authentication provider

| Field | Detail |
|-------|--------|
| **Original finding** | `APP_ENV=production` had no AuthPort except hard failure |
| **Root cause** | Only DevelopmentAuthProvider existed |
| **Files changed** | `auth/static_token.py`, `auth/deps.py`, `config.py`, `.env.example`, auth/config/security tests |
| **Test added** | `test_static_token_provider_authenticates`, `test_production_accepts_static_token_auth`, security matrix updates |
| **Evidence** | Production Settings accept `AUTH_PROVIDER=static_token` + tokens + S3 + refuse development auth; static tokens authenticate to membership |
| **Remaining limitations** | Not full OIDC; static tokens are an interim adapter — must rotate/store as secrets |
| **Residual risk** | Weak token hygiene if operators embed long-lived tokens poorly |

## Non-blocking addressed while fixing

- RunNav “Safety” → “Prioritization (MSP)”
- Adversarial / pathway `or True` tautologies removed
- Fixture processing_steps no longer claim executed DE/ORA on project data

## Quality suite after resolutions

```text
uv run pytest scientific/tests services/api/tests services/worker/tests tests/adversarial -q
# 229 passed

uv run mypy services/api/src/hss_api  # Success
npm run test && npm run typecheck && npm run build --workspace=web  # pass
```

(Ruff unused-import on runs.py fixed after suite.)
