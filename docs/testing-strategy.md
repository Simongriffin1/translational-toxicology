# Testing strategy

## Layers

| Layer         | Location                       | Purpose                          |
| ------------- | ------------------------------ | -------------------------------- |
| Unit          | packages, scientific, services | Pure logic, policies, validators |
| Contract      | adapters, packages/contracts   | Schema and adapter behavior      |
| API           | services/api                   | HTTP + authz + org isolation     |
| Worker        | services/worker                | Startup, job handling            |
| Frontend unit | apps/web                       | Components and hooks             |
| E2E           | Playwright                     | Critical user flows              |
| Golden        | scientific                     | Deterministic scientific outputs |
| Migration     | services/api                   | Schema upgrades                  |

## Mandates

- Strict TypeScript and Python typing.
- No `any`, no broad exception swallowing, no silent fallbacks.
- External adapters: mock + schema + timeout + retry + contract tests.
- Scientific behavior: unit + deterministic fixture + golden + limitations.
- Features: loading/empty/error coverage where UI exists; authorization tests.
- Org isolation security test: Org A cannot access Org B projects.

## Fixtures

Small synthetic data only under `tests/fixtures` and package-local fixtures. No large biological datasets in git.

## AnalysisRun integration coverage

| Layer | Focus |
|-------|--------|
| Unit | Run-mode validation; design/configuration validation; stage transitions; immutability; no demo fallback; cross-mode artifact guards |
| Integration | Upload → validate → REAL run → QC/DE/pathway/MSP/recs/report; failed QC stops downstream; AI failure preserves deterministic stages |
| Golden | Existing scientific fixtures through real engines; no GENE_A-style fiction markers in REAL outputs |
| Auth / OIDC | Fake IdP integration (`test_oidc_flow.py`); production refuse matrix; CSRF; invitation rules |
| Playwright (CI/local) | `e2e/auth-banner.spec.ts`; `e2e/real-analysis.spec.ts`; `e2e/result-workflow.spec.ts` |
| Playwright (staging, manual) | `e2e-staging/oidc-smoke.spec.ts` via `npm run test:e2e:staging` — requires `ALLOW_STAGING_E2E=true`, HTTPS staging URLs, secrets from env; never PR CI |

## Local / CI commands

Prefer Makefile targets: `make lint`, `make typecheck`, `make test`, `make build`.

```bash
cd apps/web && E2E_ORG_ID=11111111-1111-4111-8111-111111111111 npx playwright test e2e/real-analysis.spec.ts e2e/result-workflow.spec.ts
```

Staging OIDC (manual only):

```bash
cd apps/web && ALLOW_STAGING_E2E=true STAGING_BASE_URL=https://... STAGING_API_BASE_URL=https://... \
  STAGING_TEST_USER=... STAGING_TEST_PASSWORD=... npm run test:e2e:staging
```

Plan and evidence: [staging-oidc-acceptance-plan.md](staging-oidc-acceptance-plan.md), [acceptance/oidc-staging/ACCEPTANCE-RESULTS.md](acceptance/oidc-staging/ACCEPTANCE-RESULTS.md).