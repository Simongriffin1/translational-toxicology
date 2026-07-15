# Architecture — Human Safety Simulator

## 1. Repository structure

```
apps/web                 # Next.js (TypeScript, Tailwind, shadcn/ui, TanStack Query, Zod, Plotly)
services/api             # FastAPI, SQLAlchemy, Alembic, Pydantic
services/worker          # Background jobs (PostgreSQL-backed initially)
packages/contracts       # Shared Zod / JSON Schema / OpenAPI contracts
packages/ui              # Shared React primitives
packages/config          # Env validation and shared config
scientific               # pandas/Polars, NumPy, SciPy, statsmodels, etc.
infra                    # Docker Compose for remote Linux, Codespaces, IaC later
docs                     # Product, architecture, methods, governance
tests                    # Cross-cutting fixtures and contract suites
```

## 2. Runtime architecture

```
Browser → apps/web → services/api → PostgreSQL
                         ↓
                   job enqueue (PG)
                         ↓
                   services/worker → scientific package
                         ↓
                   object storage (local FS / S3) + immutable result rows
External APIs ← typed adapters (Synthesize Bio, Reactome, HGNC, …)
LLM providers ← provider-independent adapter (minimized inputs only)
```

- API is synchronous for CRUD and job submission.
- Expensive analyses are asynchronous.
- Worker interface is swappable for Temporal later; **no Redis in MVP**.

## 3. Local and cloud development

| Context                       | Strategy                                                                        |
| ----------------------------- | ------------------------------------------------------------------------------- |
| Older Intel Mac (thin client) | Use GitHub Codespaces / remote Linux; **do not require Docker Desktop locally** |
| Codespaces                    | Devcontainer with PostgreSQL, API, web, worker                                  |
| Local without Docker          | Python venv + Node + remote/shared Postgres if available                        |
| Idle memory                   | Independent services; start only what is needed                                 |

Setup must not download large datasets or GPU frameworks.

## 4. Database model (core)

Entities (UUID PKs): `User`, `Organization`, `OrganizationMembership`, `Project`, `AuditEvent`.

Phase 3 scientific metadata entities: `Candidate`, `Target`, `CandidateTarget`, `OffTarget`, `CandidateOffTarget`, `CompoundMetadata`, `BiologicMetadata`, `Indication`, `Tissue`, `CellType`, `Species`, `Perturbation`, `DoseDefinition`, `ExposureDefinition`, `ExperimentDefinition` (org isolation via `Project.organization_id`).

Phase 4 evidence/dataset entities: `EvidenceRecord`, `Dataset`, `DatasetVersion`, `DatasetFile`, `Sample`, `SampleMetadata`, `DataTransformation`, `DataQualityIssue`, `FileArtifact`.

Later entities: `ResultArtifact`, `ProvenanceRecord` (jobs already stubbed). Phase 11 adds `AnalysisRun` result packages (immutable completed versions; HTML report sections 1–15).

### AnalysisRun (canonical scientist-facing package)

One orchestration model for product results — not a second production architecture beside `/analyses/*`.

| Mode (immutable) | Behavior |
|------------------|----------|
| `REAL_ANALYSIS` | References validated `DatasetVersion` + metadata; worker runs staged `hss_scientific` engines; never reads fictional fixtures |
| `FICTIONAL_DEMO` | Explicit fixture packaging only; watermarked; does not analyze uploads |
| `LEGACY_UNCLASSIFIED` | Ambiguous historical rows; not presentable as real analysis |

- Stages persisted on `AnalysisRunStage` (status, timestamps, versions, artifact IDs, warnings, failures).
- `/analyses/*` remains an authenticated playground; product deliverables are AnalysisRuns.
- See [analysisrun-state-machine.md](analysisrun-state-machine.md), [analysisrun-integration-plan.md](analysisrun-integration-plan.md).

Projects include organization isolation, indication, development stage, status, archive timestamp, and versioning where appropriate.

## 5. Object-storage model

- Adapters: `LocalFilesystemStorage`, `S3CompatibleStorage`.
- Keys content-addressed by hash where possible.
- Result artifacts immutable; new runs write new objects and new DB versions.

## 6. Background-job model

- Jobs table in PostgreSQL: status, payload, attempts, lease, errors.
- Worker polls / listens with safe retry and idempotent handlers.
- Interface `JobQueue` preserved for Temporal migration.

## 7. Scientific pipeline

Stages (deterministic code): ingest → normalize → QC → contrast → pathway → evidence join → uncertainty → recommendation packing.

LLM stages (non-numerical): parse free text where permitted, evidence summary, hypothesis narrative, criticism, report drafting — **never** statistic calculation.

## 8. Model-adapter architecture

```
ModelPort → SynthesizeBioAdapter | MockSynthesizeBioAdapter
         → LlmProviderAdapter | MockLlmAdapter
```

Each adapter: schema validation, timeouts, safe retries, redacted logs, contract tests. Failures surface as typed errors; no silent mock substitution in production.

## 9. Synthesize Bio integration boundary

- Generated transcriptomic profiles only.
- Results labeled `generated` with model name/version, request version, input hashes, seed, uncertainty.
- Never merge into observed evidence without an explicit comparison view that preserves both labels.

## 10. Observed-versus-generated evidence model

Every evidence asset has `evidence_kind ∈ {observed, generated, inferred}`. UI and API enforce the label. Aggregations cannot strip the label.

## 11. Provenance model

See [data-provenance.md](data-provenance.md). Hash inputs, record processing DAG steps, freeze completed results.

## 12. Audit model

`AuditEvent`: actor, organization, action, target type/ID, timestamp, request ID, safe metadata. No secrets or raw datasets.

## 13. Access-control model

Org membership + roles (`organization_admin`, `scientist`, `reviewer`, `read_only`). Policies centralized; zero cross-org project visibility (including existence inference where feasible via 404).

## 14. LLM orchestration

Provider-independent adapter; structured outputs; typed tools; separate prompts for parse / summarize / hypothesize / criticize / report. Uploaded data opt-in and minimized only.

## 15. Testing strategy

See [testing-strategy.md](testing-strategy.md).

## 16. CI strategy

GitHub Actions: format, lint, TS typecheck, Python typecheck, unit tests, builds, secret scanning, dependency scanning.

## 17. Deployment strategy

See [deployment.md](deployment.md). Containers for API/worker/web; managed Postgres; S3-compatible storage; Codespaces for remote dev.

## 18. Security model

See [security.md](security.md).

## 19. Data governance

Org tenancy; retention configurable; no large datasets in git; content hashes; immutability of completed scientific results.

## 20. Validation ladder

See [validation-plan.md](validation-plan.md).

## 21–24. Phases, MVP, deferred, open questions

See [implementation-plan.md](implementation-plan.md) and [decision-log.md](decision-log.md).
