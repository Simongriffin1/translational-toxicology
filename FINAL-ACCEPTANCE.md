# FINAL-ACCEPTANCE.md — MVP acceptance verification

**Date:** 2026-07-15  
**Environment:** Developer workstation macOS (darwin), Node 22, Python 3.12, uv, npm workspaces  
**Verdict:** **FAIL for live staging OIDC acceptance** — plan, runbook, frontend OIDC session path, and staging Playwright suite are ready; HTTPS staging + Auth0 tenant journey **not executed**. Prior fake-IdP OIDC implementation remains viable for CI. **Not** a clinical/regulatory readiness pass.

---

## Exact commands and results (executed)

```bash
export PATH="$HOME/.local/bin:$PATH"

uv run ruff check services/api/src scientific/src services/worker/src tests/adversarial
# Result: All checks passed!

uv run mypy services/api/src/hss_api
# Result: Success — 99 source files

npm run typecheck
# Result: pass (web + packages)

npm run test
# Result: pass (web + packages unit tests)

npm run build --workspace=web
# Result: pass

uv run pytest scientific/tests services/api/tests services/worker/tests tests/adversarial -q
# Result: 247 passed, 6 warnings

cd apps/web && E2E_ORG_ID=11111111-1111-4111-8111-111111111111 \
  npx playwright test e2e/real-analysis.spec.ts e2e/result-workflow.spec.ts e2e/auth-banner.spec.ts --reporter=line
# Result: 4 passed

npm run test:e2e:staging
# Result: refused without ALLOW_STAGING_E2E=true (expected guard)

# Live staging browser suite: NOT RUN (no HTTPS staging / Auth0 secrets)
```

OIDC API suite (`test_oidc_flow.py`): covered within the 247 pytest run via fake IdP.

Secret scan: gitleaks not installed locally; CI `gitleaks-action` remains the gate.  
Dependency scan: `pip-audit` reported known `cryptography` advisories (continue-on-error posture in CI); npm audit not re-run this pass.

---

## Phase checklist — staging OIDC acceptance

| Condition | Result |
|-----------|--------|
| Real external staging OIDC provider used | **FAIL** (Auth0 selected; tenant not provisioned here) |
| Deployed app `AUTH_MODE=OIDC` over HTTPS | **FAIL** (templates only; no live deploy) |
| Real browser login | **FAIL** (not executed live) |
| Invitation acceptance | **FAIL** (live); fake-IdP API **PASS** |
| Local organization authorization | **PASS** (existing suite); live staging **NOT RUN** |
| REAL_ANALYSIS under OIDC session | **FAIL** (live); DEVELOPMENT Playwright **PASS** |
| Logout + local session revocation | **FAIL** (live); fake-IdP API **PASS** |
| Session expiration | **FAIL** (live soak not run) |
| Disabled user / membership revocation | **FAIL** (live); covered in implementation tests |
| Cross-organization isolation | **PASS** (existing suite); live staging **NOT RUN** |
| Logs checked for token leakage | **FAIL** (no staging logs) |
| Production-insecure auth fails closed | **PASS** |
| Scientific workflows remain green | **PASS** (pytest + Playwright) |
| Acceptance evidence without secrets | **PASS** (FAIL recorded honestly) |

---

## Defects found and fixed during this phase

1. **Frontend OIDC gap:** UI sent only DEVELOPMENT Bearer headers; OIDC cookie sessions could not drive AnalysisRun in the browser. Fixed with `AuthProvider` + credentialed fetches when `AUTH_MODE=OIDC`.
2. **Auth effect cancel loop:** unstable `auth` object identity stalled project loading in Playwright. Fixed with memoized auth + `useAuthLoadKey` effect deps.

---

## Unresolved limitations

See [docs/known-limitations.md](docs/known-limitations.md) and [docs/acceptance/oidc-staging/ACCEPTANCE-RESULTS.md](docs/acceptance/oidc-staging/ACCEPTANCE-RESULTS.md).

Operator path to pass: [docs/staging-oidc-runbook.md](docs/staging-oidc-runbook.md).

**Do not commit** unless explicitly instructed.
