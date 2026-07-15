# AnalysisRun ↔ real scientific pipeline — integration plan

**Date:** 2026-07-14  
**Status:** Implemented (CONNECT ANALYSISRUN) — see migration `20260714_0006`, services under `hss_api/services/analysis_*.py`, worker job `analysis_pipeline`.  
**Canonical architecture decision:** Extend `AnalysisRun` as the only scientist-facing result package. Orchestrate existing `hss_scientific.api` engines via the worker. Keep `/analyses/*` as an authenticated playground. Keep `FICTIONAL_DEMO` as an explicit, fail-closed mode.

---

## 1. How an uploaded dataset currently enters the system

1. Client creates dataset wizard: `POST /projects/{id}/datasets/wizard`.
2. Files upload: `POST …/datasets/{id}/versions/{vid}/files` with kind (`bulk_expression`, `sample_metadata`, …).
3. `hss_scientific.ingest.pipeline.validate_upload` → extension/MIME/limits/hash → parse → orientation inference + validation.
4. Bytes stored via filesystem/S3 adapter under `org/{org_id}/artifacts/{hash…}/…`.
5. `FileArtifact` + `DatasetFile` rows attached to immutable `DatasetVersion`.
6. Validation status persisted; quality issues listed. Preview samples/genes stored in provenance JSON.

## 2. Dataset files and versions

| Entity | Role |
|--------|------|
| `Dataset` | Org/project-scoped container; claim nature |
| `DatasetVersion` | Immutable version; validation status; orientation |
| `DatasetFile` | Kind → `FileArtifact` |
| `FileArtifact` | `storage_key`, `content_hash` |
| `Sample` / `SampleMetadata` | Sample IDs / KV (often incomplete for DE groups) |

**Gap:** There is no loader that rehydrates `DatasetVersion` bytes into a `pd.DataFrame` + DE sample maps (`group`, `evidence_kind`, `batch`).

## 3. How real analyses are currently launched

`POST /projects/{id}/analyses/{bulk-rna|pathways/*|prioritization|recommendations}`  

- Sync; request body matrices/lists.  
- Calls `hss_scientific.api.*`.  
- **Does not** read dataset versions or write `AnalysisRun`.

## 4. How AnalysisRun is currently created

`POST /projects/{id}/runs` → `AnalysisRunRepository.create`:

- `use_demo_fixture=true` + succeeded/partial → `build_demo_fixture` (fictional).  
- `use_demo_fixture=false` + succeeded/partial → **422 fail-closed**.  
- empty/failed/pending → terminal/pending without engines.  
- Never enqueues worker jobs.

## 5. Which AnalysisRun outputs are fixtures

All scientific section payloads when `use_demo_fixture=true`: QC, expression, pathways, MSP, recommendations, critic, tables, report HTML. Marked with `fictional_demo` / `engines_executed_on_project_data=false`.

## 6. Which outputs already come from real persisted artifacts

None on AnalysisRun today. Demo seed stores an engine summary as a `USER_NOTE` evidence record (not an AnalysisRun). Transient `/analyses/*` responses are not persisted.

## 7. Database entity overlaps / conflicts

| Conflict | Resolution |
|----------|------------|
| Ephemeral `/analyses/*` vs AnalysisRun | Keep playground; product results = AnalysisRun only |
| Fixture payload shapes ≠ engine dicts | Adapter normalizing engine → run section schema |
| `SimulationRun` vs AnalysisRun naming | Distinct; UI labels clarified |
| Seed analysis ≠ AnalysisRun | Seed may create demo-mode runs optionally later |

## 8. Reusable execution paths

- `analyze_bulk_rna`, pathway, MSP, recommendations in `hss_scientific.api`
- Object storage adapters; ingest parsers
- `Job` claim/lease pattern (extend beyond transcriptomic)
- Run immutability + rerun versioning
- Report HTML shell (adapt to engine-shaped + mode banners)
- Org isolation via `require_project`

## 9. Fixtures that must remain for demonstration

`build_demo_fixture`, Playwright result-workflow, liver demo fiction labels, `RunMode.FICTIONAL_DEMO`. Never used by `REAL_ANALYSIS`.

## 10. Required migrations

`20260714_0006_analysisrun_real_pipeline.py`:

- `run_mode` (`REAL_ANALYSIS` \| `FICTIONAL_DEMO` \| `LEGACY_UNCLASSIFIED`)
- `analysis_configuration` JSON (immutable after start)
- `pipeline_version`, method version stamps (if not already sufficient)
- `job_id` (nullable FK to `jobs`)
- `stage_state` JSON or child table `analysis_run_stages`
- Backfill: `use` records with `reproducibility.fictional_demo` / fixture steps → `FICTIONAL_DEMO`; others → `LEGACY_UNCLASSIFIED`

Prefer child table `analysis_run_stages` for clear stage timestamps.

## 11. Required API changes

Typed endpoints:

- preview/validate configuration  
- create (mode explicit)  
- start  
- cancel (queued / safe)  
- status + stages  
- section getters (existing, authz)  
- report (reject incomplete real / wrong mode)  
- rerun from stored config  
- reproducibility manifest  

## 12. Required worker changes

New `job_type=analysis_pipeline`:

- Load config + dataset versions  
- Stage orchestration with idempotency guards  
- No demo fallback  
- Retries only for I/O/transient; not for invalid design  
- Correlation / request IDs  
- Org scoping

## 13. Required frontend changes

- Mode selector: Real vs Fictional (explicit)  
- Dataset version + metadata selection  
- Treatment / comparator / design preview + confirm  
- Stage progress UI  
- Demo watermark styling distinct from real  
- No shared “succeeded with GENE_A” implication for real mode  

## 14. Required report changes

- Mode banner / watermark for fiction  
- Exact dataset/metadata/config versions  
- Method & pipeline versions  
- Stage failures  
- Deterministic vs AI sections  
- Claim traces  
- Refuse “complete” real report if required stages incomplete  

## 15. Required tests

Unit: mode, config, design, stages, immutability, ownership, no demo fallback, no cross-mode mix.  
Integration: upload→run→stages→report; AI fail preserves stats; worker restart; cancel; timeout; org isolation.  
Golden: existing bulk fixtures through AnalysisRun path.  
Playwright: full real-run journey + fiction labeling + fail no fixture bleed.

## 16. Migration and rollback risks

- Misclassifying legacy rows as real → mitigated by `LEGACY_UNCLASSIFIED`.  
- Payload shape change → dual-read adapters during transition.  
- Worker not running → runs stuck in `running` (timeouts + docs).  
- Rollback: reverse migration drops new columns/tables; fictional path still works.

---

## Canonical run architecture

```
Upload → DatasetVersion (validated, immutable)
     → AnalysisConfiguration (design matrix params)
     → AnalysisRun(mode=REAL_ANALYSIS, status=pending)
     → Start → Job(analysis_pipeline)
     → Stages 1…N write artifacts into run payloads + AnalysisRunStage rows
     → Immutable terminal status
     → Report from persisted payloads only
```

`FICTIONAL_DEMO` bypasses dataset loading; only `build_demo_fixture`; watermarked.

---

## Implementation order

1. Migration + enums (`RunMode`, stage names).  
2. Dataset→DataFrame loader + config validation.  
3. Pipeline orchestrator + worker handler.  
4. API start/status/preview.  
5. Normalize payloads + report/mode rules.  
6. Frontend confirmation + progress.  
7. Tests + Playwright + docs.
