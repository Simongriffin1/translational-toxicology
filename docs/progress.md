# Progress

## Status

- **Current phase:** OIDC authentication replaces static-token production auth.
- **Date:** 2026-07-15
- **Prior track:** AnalysisRun real pipeline + Phases 1–16 remain in-tree.

## This phase (OIDC)

- [x] `docs/oidc-authentication-plan.md`
- [x] `AUTH_MODE` + production fail-closed (OIDC required; static interactive refused)
- [x] Migration `20260715_0007` — identities, sessions, challenges, invitations, user status
- [x] OIDC client (discovery, PKCE, JWKS, ID token validation)
- [x] Server-side sessions + CSRF for cookie mutations
- [x] Invitation + membership admin APIs
- [x] Fake OIDC provider for tests
- [x] Frontend login + development banner
- [x] OIDC integration tests (`test_oidc_flow.py`)
- [ ] Full Playwright OIDC journey against live IdP (deferred to staging); CI uses API fake + banner e2e

## Quality notes

Development auth remains explicit and labeled. Production OIDC uses opaque cookies only.
