# Implementation plan

Phased delivery. Each phase lists objective, scope, exclusions, systems, deliverables, acceptance criteria, tests, risks, dependencies, and rollback.

## Phase 0 — Architecture and rules (complete when docs/rules land)

- **Objective:** Permanent rules and architecture baseline.
- **Scope:** AGENTS.md, `.cursor/rules`, docs listed in architecture prompt.
- **Exclusions:** Application features.
- **Deliverables:** Rules + docs + placeholder directories.
- **Acceptance:** Docs internally consistent; MVP scope clear.
- **Rollback:** Revert docs/rules commits.

## Phase 1 — Repository and development foundation

- **Objective:** Clone → documented commands → minimal working system.
- **Scope:** Monorepo workspace; Next.js scaffold; FastAPI scaffold; scientific package scaffold; worker scaffold; Postgres for remote/dev; contracts; config/env validation; health endpoints; structured logging; request IDs; Codespaces/devcontainer; Makefile targets; GitHub Actions; README; `.env.example`.
- **Exclusions:** Auth, projects, candidates, datasets, simulations, scientific features.
- **Affected:** `apps/web`, `services/api`, `services/worker`, `packages/*`, `scientific`, `infra`, CI, root tooling.
- **Deliverables:** Runnable web+api+worker+db; health UI indicator; CI green paths.
- **Acceptance:** `make setup/dev/lint/typecheck/test/build/clean` documented and working in Codespaces; API live/ready/version; frontend shows API reachability; no Docker Desktop required on Mac.
- **Tests:** Frontend build; API health; env validation; DB connectivity; contracts; worker startup; dev commands.
- **Risks:** Toolchain weight on Intel Mac thin client — mitigate via Codespaces.
- **Dependencies:** Phase 0 docs.
- **Rollback:** Remove scaffolds; keep docs.

## Phase 2 — Authentication, organizations, projects

- **Objective:** Auth scaffolding, org isolation, project CRUD.
- **Scope:** User, Organization, OrganizationMembership, Project, AuditEvent; development auth (blocked in prod); roles; policies; `/projects` UI flows; audit events.
- **Exclusions:** Candidates, datasets, simulations.
- **Affected:** API DB/models/routes, worker (minimal), web routes, contracts, tests.
- **Deliverables:** CRUD + archive; org isolation; Playwright project creation.
- **Acceptance:** Roles enforced; Org A cannot access Org B projects; audit events recorded; UI loading/empty/error.
- **Tests:** Migrations, repos, API, isolation, roles, dev-auth safety, frontend critical path, Playwright, audit.
- **Risks:** Existence leakage via error codes — standardize 404.
- **Dependencies:** Phase 1.
- **Rollback:** Drop Phase 2 migrations; feature-flag routes.

## Phase 3 — Candidates, targets, and experiment schema (Prompt 4)

- **Objective:** Capture therapeutic candidates, target/off-target relationships, and typed experiment definitions within org-isolated projects — without Synthesize Bio or expression analysis.
- **Scope (entities):** `Candidate`, `Target`, `CandidateTarget`, `OffTarget`, `CandidateOffTarget`, `CompoundMetadata`, `BiologicMetadata`, `Indication`, `Tissue`, `CellType`, `Species`, `Perturbation`, `DoseDefinition`, `ExposureDefinition`, `ExperimentDefinition`.
- **Ontology mapping (shared):** `canonical_value`, `source_ontology`, `ontology_id`, `display_label`, `original_user_text`, `mapping_status`, `mapping_confidence`, `reviewer_approval_status`. Free text must not silently become canonical.
- **Candidate fields:** name, internal identifier, modality (extensible enum), development stage, description, intended indication, mechanism summary, route, dosing frequency, expected dose/exposure, structure/sequence reference, intended targets, known/suspected off-targets, notes, evidence status.
- **Target relationships:** identifier + source, relationship type, intended vs off-target, mechanism (agonist/antagonist/inhibitor/degrader/other), confidence, evidence IDs, observed vs inferred.
- **ExperimentDefinition:** organism, species, tissue, cell type, disease state, genotype, perturbation (+ type), dose, exposure, duration, time point, comparator, assay, sequencing type, sample count, replicate info, metadata provenance.
- **Validation (reject/flag):** missing comparator; invalid dose units; negative time points; unsupported species; unrecognized target identifiers; contradictory experiment metadata; unsupported assay combinations.
- **API:** Nested under `/projects/{projectId}/` — candidates, target/off-target assignment, experiment-definitions, unresolved ontology mappings.
- **Frontend:** Guided create/edit candidate, target/off-target assignment, experiment-definition create, unresolved ontology list; loading/empty/error; no LLM parser.
- **Exclusions:** Synthesize Bio; differential expression / pathway analysis; LLM parsers.
- **Affected:** `services/api` (models, alembic `20260714_0002`, schemas, domain validation, repos, routes, policies), `packages/contracts`, `apps/web` guided UI + minimal Playwright, docs.
- **Acceptance:** Two candidates can be registered in a project with intended/off-target links; experiment definitions validate; org isolation 404; audit events for candidate/experiment/ontology actions; unresolved mappings visible.
- **Tests:** schema, unit-conversion, ontology-mapping-state, org isolation, API, audit, migration, frontend unit, Playwright candidate+experiment flow.
- **Risks:** Over-strict ontology blocking data entry — mitigate with unresolved + flag path; curated identifier recognition is deliberately small (fixture, not a biology DB).
- **Dependencies:** Phase 2.
- **Rollback:** Downgrade Alembic to `20260714_0001`; remove Phase 3 routers.

## Phase 4 — Evidence assets and observed/generated labeling (Prompt 5) ✅

- **Objective:** Register evidence with mandatory claim-nature labels; upload/validate small expression matrices via typed storage; expose validation problems and provenance without running DE.
- **Scope (entities):** `EvidenceRecord`, `Dataset`, `DatasetVersion`, `DatasetFile`, `Sample`, `SampleMetadata`, `DataTransformation`, `DataQualityIssue`, `FileArtifact`.
- **Evidence types:** publication, regulatory_document, public_dataset, internal_experiment, animal_finding, in_vitro_finding, clinical_observation, user_note, model_output, generated_dataset.
- **Claim nature (required on every evidence record):** observed | generated | inferred | external_assertion | user_supplied_claim.
- **File types (MVP):** bulk expression CSV/TSV, sample metadata CSV/TSV, JSON experiment metadata. h5ad: documented stub interface only (no anndata dependency).
- **File security:** extension + MIME validation, size/row/col limits, content hash, safe generated names, path-traversal prevention, CSV formula-injection protection on export, malware-scan hook interface, object-storage abstraction (`LocalFilesystemStorage` + S3 interface), immutable storage, deletion/retention policy hooks.
- **Dataset validation:** unique sample/gene IDs, numeric expression, missingness, inappropriate negatives, duplicated columns/genes, metadata–expression alignment, matrix orientation (inference + confidence shown; never silent guess), encoding, implausible dimensions.
- **Parsers/validators:** primarily in `scientific/src/hss_scientific/ingest/` with adversarial fixtures under `tests/fixtures/adversarial/` and `scientific/tests/`.
- **API:** Nested under `/projects/{projectId}/` — evidence list/create, dataset upload wizard, validation status, problems, sample/gene preview, provenance. Org isolation + audits.
- **Frontend:** evidence list/create, dataset upload wizard, validation status, problems, sample/gene preview, provenance view, observed/generated (claim-nature) badges; loading/empty/error.
- **Exclusions:** Differential expression / pathway analysis; Synthesize Bio live runs.
- **Affected:** `scientific/src/hss_scientific/ingest/`, `services/api` (models/schemas/repos/routes/storage, Alembic `20260714_0004`), `packages/contracts`, `apps/web` evidence + datasets pages, docs/security retention hooks.
- **Acceptance:** Evidence requires claim nature; dataset wizard validates fixtures and surfaces problems/orientation/previews/provenance; org isolation 404; audits without raw matrices; adversarial ingest tests green.
- **Tests:** adversarial ingest, API isolation, migration, audit, frontend contracts + claim badge unit.
- **Dependencies:** Phase 3.
- **Rollback:** Downgrade Alembic to `20260714_0003` (simulations) or `20260714_0002` if removing Phase 5 tables too; remove Phase 4 routers/storage.
- **Status:** MVP complete 2026-07-14.

## Phase 5 — Synthesize Bio transcriptomic-generation provider (Prompt)

- **Objective:** Typed transcriptomic generation adapter (mock-first) with async jobs, provenance, and fail-closed live credentials.
- **Scope:** `TranscriptomicGenerationProvider`; Mock + SynthesizeBio providers; feature flags; DB entities (ModelProvider, ModelVersion, SimulationRequest/Run, ProviderJob, artifacts); worker job status machine; simulation UI; contracts/tests. Official env: `SYNTHESIZE_API_KEY`.
- **Exclusions:** Differential expression / pathway analysis on generated matrices; silent mock fallback; inventing undocumented pysynthbio fields.
- **Dependencies:** Phase 4 storage/evidence baseline.
- **Rollback:** Downgrade Alembic past `20260714_0003`; disable feature flags.

## Phase 6 — Async scientific baseline pipeline (DE / QC / pathway)

- **Objective:** Job-backed QC + simple DE + pathway enrichment on fixtures / generated matrices.
- **Scope:** Worker pipeline, golden tests, result immutability.
- **Exclusions:** LLM stats; PyMC; presenting generated as observed.
- **Dependencies:** Phase 5 provider + Phase 4 evidence.

## Phase 7 — Experiment recommendation baseline

- **Objective:** Transparent prioritization of next liver experiments with full caveats.
- **Scope:** Simple scoring baselines; downloadable tables.
- **Exclusions:** Clinical risk probabilities.
- **Dependencies:** Phases 5–6.

## Phase 8 — LLM reporting (minimized)

- **Objective:** Structured narrative from permitted aggregates only.
- **Dependencies:** Phase 7 + governance controls.

## Phase 11 — Scientist-facing result workflow ✅

- **Objective:** Complete UI + API workflow from project overview through immutable analysis result packages and HTML research reports.
- **Scope:** `AnalysisRun` entity (Alembic `20260714_0005`); CRUD/list/rerun; section payloads; CSV table downloads; HTML report sections 1–15 with evidence/result ID citations; org isolation; `/admin/models` + `/admin/audit`; Next.js routes with loading/empty/error.
- **Exclusions:** Blocking PDF generation; clinical claim language; silent mock substitution.
- **Acceptance:** Scientists can open a run summary with provenance/uncertainty/composition badges; section pages download CSVs; report has 15 sections; reruns version without mutating prior completed rows; cross-org 404.
- **Tests:** report provenance; missing evidence / empty / failed / partial; generated-data labeling; table downloads; authorization; Playwright complete-result journey.
- **Status:** MVP complete 2026-07-14.

## Smallest credible MVP

Phases **1–2 + 3–5 + 7 + 11** with mocked external biology adapters, synthetic fixtures, transparent experiment ranks, and scientist result packages. Live Synthesize Bio and LLM reporting can follow once isolation, provenance, and baselines work.

## Deferred

Redis/Temporal, Scanpy/AnnData, PyMC, full multi-tissue panels, training models in-repo, large public dataset hosting in git, Docker Desktop dependency, clinical claim language.

## Phase 12 — Liver candidate demo ✅

- Fictional Candidate A vs B; `make demo-seed` / `make demo-reset`; APP_ENV / DEMO_SEED_ENABLED guards.
- Docs: `docs/demo-walkthrough.md`; Playwright `e2e/liver-demo.spec.ts`.

## Phase 13 — Adversarial validation ✅

- `tests/adversarial/` categories 1–30; CI-safe + heavy workflow; results schema/artifact.
- Docs: `docs/adversarial-validation.md`, `docs/known-limitations.md`.

## Phase 14 — Security/privacy hardening ✅

- Docs: threat/privacy/IR/retention; secure headers; rate limit; production config refuse; log redaction; deletion hooks; security regression tests.
- No HIPAA/GxP/SOC2 claims.

## Phase 15 — Observability & deployment ✅

- Metrics/error abstractions; worker timings; readiness drain; staging architecture + runbooks; production refuse integrated with Phase 14.

## Phase 16 — AnalysisRun ↔ real scientific pipeline ✅

- **Status:** Implemented 2026-07-15.

## Phase 17 — OIDC authentication ✅

- **Objective:** Replace static-token production auth with OIDC Authorization Code + PKCE and server-side sessions; preserve DEVELOPMENT auth.
- **Scope:** `AUTH_MODE`, migration `20260715_0007`, OIDC client, sessions, invitations, membership admin, fake IdP tests, fail-closed production Settings, login UI + banner.
- **Exclusions:** S3, live Synthesize, new deploys, compliance claims, scientific behavior changes.
- **Status:** Implemented 2026-07-15 (CI fake OIDC; staging IdP wiring is operational config).
