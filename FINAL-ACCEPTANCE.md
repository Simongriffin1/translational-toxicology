# FINAL-ACCEPTANCE.md — MVP acceptance verification

**Date:** 2026-07-15  
**Environment:** Developer workstation macOS (darwin), Node 22, Python 3.12, uv, npm workspaces  
**Verdict:** **CONDITIONAL PASS** for OIDC authentication phase — production static interactive tokens removed; OIDC Authorization Code + PKCE verified with in-repo fake IdP (API integration). Full browser OIDC against a staging IdP remains an operational follow-up. **Not** a clinical/regulatory readiness pass.

---

## Exact commands and results (executed)

```bash
export PATH="$HOME/.local/bin:$PATH"

uv run pytest scientific/tests services/api/tests services/worker/tests tests/adversarial -q
# Result: 247 passed, 6 warnings

uv run ruff check services/api/src scientific/src services/worker/src tests/adversarial
# Result: All checks passed!

uv run mypy services/api/src/hss_api
# Result: Success — 99 source files

npm run typecheck
# Result: pass

npm run build --workspace=web
# Result: pass

cd apps/web && E2E_ORG_ID=11111111-1111-4111-8111-111111111111 \
  npx playwright test e2e/real-analysis.spec.ts e2e/result-workflow.spec.ts e2e/auth-banner.spec.ts --reporter=line
# Result: passed (includes DEVELOPMENT banner + scientific journeys)
```

OIDC API suite (`test_oidc_flow.py`): login/callback/session, invalid state, replay, open redirect, logout, CSRF, invitation accept/mismatch — **passed** via fake IdP (in-process).

---

## Phase checklist

| Condition | Result |
|-----------|--------|
| OIDC code+PKCE works (fake IdP) | **PASS** |
| Secure server-side sessions | **PASS** |
| Production static interactive tokens disabled | **PASS** |
| DEVELOPMENT auth usable + labeled | **PASS** |
| Local membership authoritative | **PASS** |
| Cross-org isolation intact | **PASS** (existing suite) |
| Invitations auditable | **PASS** (API) |
| Scientific workflows unchanged | **PASS** (Playwright real-analysis/result-workflow) |
| Production fail-closed insecure auth | **PASS** |
| Clean browser OIDC acceptance vs live/staging IdP | **NOT RUN** (API fake covers protocol; staging wiring operational) |
| Docs state limitations | **PASS** |

---

## Failures

None in the automated suite after migration-head and lint/type fixes.

## Unresolved limitations

See [docs/known-limitations.md](docs/known-limitations.md). Staging/production require a real IdP configuration. Legacy static service tokens remain code-present but production-refused. Full Playwright OIDC journey with mounted fake IdP webserver is recommended follow-up.

**Do not commit** unless explicitly instructed.
