# REVIEW.md — Human Safety Simulator (independent multi-role review)

**Date:** 2026-07-14  
**Scope:** Full repository tree (docs, migrations, `scientific/`, `services/api`, `services/worker`, `apps/web`, adversarial tests, CI, infra). No application code was edited during this review.  
**Roles:** principal SWE, computational biologist, biostatistician, pharmaceutical toxicologist, security, privacy, model-risk, product.

**22 dimensions covered:** scientific validity; statistical correctness; pseudoreplication / generated replicates; observed vs generated labeling; pathway claim boundaries; prioritization semantics; recommendation integrity; invented calculations/citations; undocumented thresholds; provenance / immutability; LLM privacy & governance; silent mock/fixture fallback; org isolation & authz; secrets & env defaults; security hardening; privacy/retention; architecture & async; typing / exceptions; testing / CI / migrations; product MVP completeness; claim-language risk; ops readiness.

---

## A. Executive verdict: **approve with corrections**

The MVP is scientifically oriented and useful: claim boundaries are repeatedly encoded; org isolation is server-side with tests; Synthesize/LLM adapters refuse silent mock fallback in live mode; bulk DE designs fail closed on observed/generated mixing; critic rules and privacy matrix guards exist.

**Do not** treat the AnalysisRun / report scientist path as a real analysis of linked datasets until blockers in **B** are fixed. Org isolation and production mock-fallback gates for external providers look intact enough that this is **not** a reject. It **is** blocked for any non-demo release of result packages that look like user-data science.

---

## B. Blocking findings

### B1. AnalysisRun “succeeded/partial” always materializes invented demo science (fixture substitution)

| Field | Detail |
|-------|--------|
| **Severity** | **Blocker** — invented calculations + misleading provenance for the primary scientist workflow |
| **Files** | `services/api/src/hss_api/repositories/analysis_runs.py` (`create`, fixture branch); `services/api/src/hss_api/services/analysis_report.py` (`build_demo_fixture`); `services/api/src/hss_api/schemas/analysis_run.py` (`use_demo_fixture: bool = True`); `apps/web` simulations/new page |
| **Reproduction** | 1. `POST /projects/{id}/runs` with `{"outcome":"succeeded","use_demo_fixture":false,"candidate_ids":[],"dataset_version_ids":[]}`. 2. Inspect JSON: expression payload still contains hardcoded `GENE_A` stats from `build_demo_fixture`. 3. Confirm branch: `if use_demo_fixture or outcome in {"succeeded", "partial"}:` — `use_demo_fixture=False` does **not** prevent fixture application for succeeded/partial. |
| **Why it matters** | Permanent rules forbid inventing biological claims/statistics and require real method provenance. Users can treat fixture DE/pathway/MSP as analysis of their inputs. |
| **Concrete repair** | Fixtures apply **only** when `use_demo_fixture=true`. Non-fixture succeeded must fail closed until a real pipeline completes, or run engines on linked datasets. Stamp large fictional/demo markers when fixtures used. Default `use_demo_fixture` to `false`. |
| **Required regression test** | API: `use_demo_fixture=false` + `outcome=succeeded` must not contain `build_demo_fixture` genes; must 422/pending or use real pipeline output. |

### B2. Scientist “new run” UX claims packaging of linked inputs but ignores them

| Field | Detail |
|-------|--------|
| **Severity** | **Blocker** (product + claim integrity; tied to B1) |
| **Files** | `apps/web/src/app/projects/[projectId]/simulations/new/page.tsx`; report templates in `analysis_report.py` |
| **Reproduction** | Open `/projects/{id}/simulations/new` → Create analysis run → Expression / Report show DE rows despite empty dataset links. |
| **Why it matters** | Detaching gene-level p-values from sources while implying linked packaging is unsupported scientific claiming. |
| **Concrete repair** | Require fixture flag for demo packaging; banner “FICTIONAL DEMO FIXTURE — not derived from project data”; require datasets for non-fixture; wire form fields. |
| **Required regression test** | API/UI: fixture runs surface fictional banner; non-fixture without datasets returns 422. |

### B3. Production has no authentication provider (cannot safely deploy APP_ENV=production)

| Field | Detail |
|-------|--------|
| **Severity** | **Blocker for production release** (staging/demo MVP may proceed with documented limitation) |
| **Files** | `services/api/src/hss_api/auth/deps.py`; `docs/known-limitations.md` |
| **Reproduction** | `APP_ENV=production`, `DEV_AUTH_ENABLED=false` → authenticated routes fail: “No production authentication provider configured”. |
| **Why it matters** | Threat model assumes authenticated org isolation; production undeployable without workarounds. |
| **Concrete repair** | Ship OIDC/IdP adapter for production; keep DevelopmentAuthProvider fail-closed in production. |
| **Required regression test** | Production settings + stub IdP authenticate; DevelopmentAuthProvider still refuses when `APP_ENV=production`. |

---

## C. Non-blocking findings

1. Pathway API hard-wired to `LocalFixturePathwayProvider` — badge required in UI.
2. ORA gene universe is caller-supplied; assayed-gene background not validated.
3. Pseudoreplication: generated draws treated as independent columns in Welch; documented but easy to misuse.
4. Ranked enrichment: docs vs Mann–Whitney on scores.
5. Undocumented thresholds (pathway size, MSP uncertainty, privacy heuristics).
6. MSP contribution display vs score renormalization.
7. RunNav label “Safety” → prefer “Prioritization / MSP.”
8. Staging softer than production refuse rules for demo seed.
9. Broad `except Exception` in adapters (mostly mapped).
10. Weak adversarial assertion with `or True` tautology (if still present).
11. CI dependency audits `continue-on-error: true`.
12. Migrations tested primarily on SQLite.
13. Alembic phase naming: `0003` before `0004` chronologically confusing.
14. Retention/deletion and malware scan residual hooks.
15. `.env.example` LLM field completeness.
16. Expensive analyses sync on API.
17. Scientist role includes admin audit/models read (privilege concentration).
18. Empty Git history (no commit trail yet).

---

## D. Missing tests

| Gap | Suggested test |
|-----|----------------|
| B1 fixture vs real run | See B1 |
| Linked dataset → DE golden | Upload → non-fixture → genes match pipeline |
| Pathway universe ⊄ assayed genes | Warning/reject |
| Generated-only small-N flag | Abstention/warning |
| Postgres alembic in CI | Compose job |
| Copilot nested matrix privacy E2E | Nested counts → 422 |
| Cross-org run CSV download | Isolation |
| Remove tautologies in adversarial | Fix `or True` |

---

## E. Scientific claims to soften

| Current | Soften to |
|---------|-----------|
| RunNav “Safety” | “Molecular prioritization (MSP)” |
| Create-run “packages linked inputs” | Explicit demo fixture until real pipeline |
| Fixture processing_steps listing DE/ORA | “Demo packaging — engines not executed on project data” |
| Pathway UI without fixture badge | Always show fixture/local provider |
| MSP chrome | Provisional `msp-v1` — review priority only |
| EIV “decisive” | Heuristic rank; not Bayesian EVPI |

---

## F. Architecture decisions to revisit

1. Dual surfaces: ephemeral `/analyses/*` (real engines) vs `/runs` (demo packaging) — unify.
2. `TRANSCRIPTOMIC_INLINE_EXECUTE` default true — prefer worker-only.
3. Pathway provider hard-coded fixture — use factory/mode.
4. MSP components client-supplied — prefer server-derived with audited overrides.
5. Close async gap for large-matrix DE.
6. In-process rate limiting before multi-instance staging.

---

## G. Security findings

| Finding | Severity | Notes |
|---------|----------|-------|
| Cross-org → 404 via `require_project` | Strength | Broad coverage |
| Production refuse DEV_AUTH / filesystem / mocks / demo / DEBUG / sqlite | Strength | |
| Live providers fail-closed; no silent mock | Strength | |
| No production IdP | Blocker for prod | B3 |
| Staging not under full production refuse | Medium | |
| LLM matrix privacy guard | Strength | |
| Audit + log redaction | Strength | |
| Upload path traversal / MIME / CSV formula | Strength | |
| Malware scan no-op; CSRF not wired | Residual | Documented |
| Gitleaks in CI | Strength | |
| Dependency audit soft-fail | Low/Medium | |

No verified cross-org leak in repositories reviewed.

---

## H. Prioritized repair plan

| Priority | Item |
|----------|------|
| P0 | Fix AnalysisRun fixture gate (B1) |
| P0 | Relabel / constrain scientist new-run UX (B2) |
| P0 | Regression tests fixture vs non-fixture |
| P1 | Wire real pipeline into AnalysisRun **or** enforce demo-only chrome |
| P1 | Pathway provider badge; soften “Safety” nav |
| P2 | Universe validation; generated-replicate warnings; versioned thresholds; fix adversarial tautologies; Postgres migration job |
| P3 | Production IdP (B3); distributed rate limit; malware scan; deletion purge |

---

## I. Final release criteria

**Internal / research demo** when:

- [ ] B1 fixed (fixtures only under explicit demo mode)
- [ ] B2 fixed (UI/report cannot imply linked-dataset derivation for fixtures)
- [ ] Claim boundaries remain; “Safety” nav renamed or subtitled
- [ ] Org-isolation suite green
- [ ] Live Synthesize/LLM fail-closed; production refuses mocks; privacy guard rejects matrices
- [ ] Adversarial CI-safe green without tautologies
- [ ] Quality gates green; demo seed refused in production; fictional markers on demo

**Multi-tenant staging with real data** additionally:

- [ ] Real IdP (B3); `DEV_AUTH_ENABLED=false`; S3 storage
- [ ] AnalysisRun runs real engines **or** technically enforced demo-only
- [ ] Staging refuses mocks/demo seed without audited break-glass
- [ ] Async worker for large DE

**Clinical/regulatory safety determination:** never under current doctrine.
