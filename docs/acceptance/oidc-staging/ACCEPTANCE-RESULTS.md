# OIDC staging acceptance results

**Date:** 2026-07-15  
**Git commit / source revision:** `01cf11cc3607380ee99cf945faea9af64fc2f140` (plus local uncommitted staging-acceptance work — record final SHA at deploy)  
**Deployed application version:** *pending deploy*  
**Staging environment identifier:** *not yet provisioned*  
**Provider type:** Auth0 (selected)  
**Issuer (safe):** `https://<tenant>.us.auth0.com/` — *pending tenant creation*

---

## Verdict

**FAIL — live staging not executed**

Reasons:

1. No independently hosted HTTPS staging web/API deployment exists in this repository environment.
2. No Auth0 (or other) staging tenant credentials are available in the agent execution environment.
3. Live browser OIDC login against a real IdP was therefore **not** executed.
4. REAL_ANALYSIS under OIDC session on deployed staging was **not** executed.

This document records preparation, tooling, and remaining gates so a human operator can complete acceptance per [staging-oidc-acceptance-plan.md](../../staging-oidc-acceptance-plan.md) and [staging-oidc-runbook.md](../../staging-oidc-runbook.md).

**Do not claim an unconditional or conditional pass for live OIDC staging until Flows A–G are exercised against HTTPS staging.**

---

## Configuration checklist (pre-deploy)

| Item | Status |
|------|--------|
| Auth0 tenant selected | Planned (Auth0) |
| Discovery URL validated live | Not run |
| Issuer equality | Not run |
| Redirect URI exact match | Not run |
| Post-logout URI exact match | Not run |
| `AUTH_MODE=OIDC` | Required at deploy |
| `SECURE_COOKIES=true` | Required at deploy |
| `AUTH_DEBUG_LOGGING=false` | Required at deploy |
| Fake OIDC disabled (non-fake issuer) | Required at deploy |
| Development auth disabled | Required at deploy |
| Secrets in platform secret manager | Required at deploy |

---

## Test matrix outcomes

| Flow | Result | Notes |
|------|--------|-------|
| A Invitation + first login | **NOT RUN** | Needs staging + Auth0 |
| B Session + app access | **NOT RUN** | Staging e2e suite prepared |
| C REAL_ANALYSIS | **NOT RUN** | Needs staging data plane |
| D Org isolation | **NOT RUN** | |
| E Logout / revocation | **NOT RUN** | |
| F Session expiration | **NOT RUN** | Shortened timeout |
| G Disabled user / membership | **NOT RUN** | |
| H Invalid callback defenses | **PASS (API)** | Covered by `test_oidc_flow.py` fake IdP |
| JWKS retrieval (live) | **NOT RUN** | Fake + code path refresh on unknown kid |
| Key rotation (live) | **NOT RUN** | Conditional item if Auth0 cannot rotate on demand |
| Restart recovery | **NOT RUN** | |
| Cross-browser (2nd engine) | **NOT RUN** | Optional `STAGING_E2E_FIREFOX=true` |
| Log leakage review | **NOT RUN** | |

---

## Exact commands executed in this phase (local / CI-equivalent)

Recorded when quality gates were run (see FINAL-ACCEPTANCE update). Staging command:

```bash
# Not executed — requires live staging secrets
cd apps/web
ALLOW_STAGING_E2E=true \
STAGING_BASE_URL=https://hss-staging-web.example.dev \
STAGING_API_BASE_URL=https://hss-staging-api.example.dev \
STAGING_TEST_USER=*** \
STAGING_TEST_PASSWORD=*** \
npm run test:e2e:staging
```

Guard behavior: refuses missing `ALLOW_STAGING_E2E`, non-HTTPS URLs, and production-looking hosts.

---

## Playwright summary

Staging suite location: `apps/web/e2e-staging/`  
Config: `apps/web/playwright.staging.config.ts`  
Status: **prepared; not executed against live staging**

Existing local Playwright (DEVELOPMENT): see FINAL-ACCEPTANCE.

---

## Known limitations (this evidence pack)

- Live staging OIDC acceptance incomplete until operator deploys and reruns Flows A–G.
- Frontend now sends OIDC session cookies when `AUTH_MODE=OIDC`; DEVELOPMENT path unchanged for CI.
- Live Auth0 signing-key rotation may remain **operationally unverified**.
- Upstream Auth0 logout may not terminate all federated sessions; local logout remains authoritative.

---

## Incident notes

None.

---

## Operator checklist to flip verdict to PASS / CONDITIONAL PASS

1. Deploy staging with secrets from runbook.
2. Validate discovery + `/auth/mode`.
3. Execute Flows A–G in Chromium; optional Firefox.
4. Run `npm run test:e2e:staging` with secret-injected env.
5. Search logs for token leakage.
6. Update this file with outcomes, redacted screenshots, and final verdict.
7. Do **not** declare production readiness solely from this phase.
