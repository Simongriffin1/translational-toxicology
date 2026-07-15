# Progress

## Status

- **Current phase:** Live staging OIDC acceptance and authentication soak.
- **Date:** 2026-07-15
- **Prior track:** OIDC implementation + AnalysisRun real pipeline remain in-tree.

## This phase (staging OIDC acceptance)

- [x] `docs/staging-oidc-acceptance-plan.md` (Auth0 selected; criteria locked)
- [x] `docs/staging-oidc-runbook.md`
- [x] Frontend OIDC session cookie path (`AuthProvider` + credentialed API fetches)
- [x] Staging Playwright suite `apps/web/e2e-staging/` + `npm run test:e2e:staging`
- [x] Staging env template OIDC fields (`infra/staging/env.staging.example`)
- [x] Acceptance evidence scaffold `docs/acceptance/oidc-staging/`
- [ ] Deploy HTTPS staging + Auth0 tenant (operator)
- [ ] Execute live Flows A–G; update ACCEPTANCE-RESULTS verdict

## Prior phase (OIDC implementation)

- [x] `docs/oidc-authentication-plan.md`
- [x] `AUTH_MODE` + production fail-closed
- [x] Migration `20260715_0007`
- [x] OIDC client + sessions + invitations
- [x] Fake OIDC provider for tests
- [x] OIDC integration tests (`test_oidc_flow.py`)

## Quality notes

Live staging acceptance is **blocked** until a real HTTPS deploy and Auth0 tenant exist.
Do not claim production readiness from this phase alone.
