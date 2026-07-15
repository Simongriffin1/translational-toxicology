# Real AnalysisRun walkthrough

Research-use only. Not a clinical safety determination.

## Modes

| Mode | Meaning |
|------|---------|
| `REAL_ANALYSIS` | Executes `hss_scientific` engines on a validated `DatasetVersion` |
| `FICTIONAL_DEMO` | Explicit synthetic packaging (`build_demo_fixture`); watermarks; no uploads analyzed |
| `LEGACY_UNCLASSIFIED` | Ambiguous historical rows; cannot start as real |

## REAL_ANALYSIS flow

1. `make setup && make db-up && make migrate && make seed`
2. `make api` and `make web` (inline pipeline execute is on in development by default).
3. Upload bulk expression + sample metadata via dataset wizard until validation `passed` / `passed_with_flags`.
4. Open **New simulation / analysis run**.
5. Select **REAL_ANALYSIS**.
6. Paste the dataset version UUID; set treatment/comparator group labels; confirm design.
7. Create → start (auto-starts in UI; or use **Start real analysis pipeline**).
8. Inspect stages, QC, DE, pathways, MSP, recommendations, report.
9. Report states `REAL_ANALYSIS`, dataset versions, method/pipeline versions; AI section optional.

## Safeguards

- No silent demo fallback on real runs.
- Observed/generated mixing follows `design` (`observed_only` default).
- Pathway enrichment is not toxicity proof.
- MSP is prioritization only.

## Reproducibility

`GET /projects/{id}/runs/{runId}/reproducibility` returns hashes, stages, configuration snapshot.
Rerun creates a new immutable version with parent linkage.
