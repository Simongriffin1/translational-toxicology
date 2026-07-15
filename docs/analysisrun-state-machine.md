# AnalysisRun state machine

## Statuses

`pending` → `queued` / `running` → terminal: `succeeded` | `partial` | `failed` | `canceled`

Terminal rows are **immutable**. Rerun creates a new row (`version++`, `parent_run_id`).

## Modes (immutable)

- `REAL_ANALYSIS` — dataset-backed pipeline only.
- `FICTIONAL_DEMO` — fixture packaging only.
- `LEGACY_UNCLASSIFIED` — cannot execute as real.

## Stages (REAL_ANALYSIS)

1. INPUT_VALIDATION  
2. ARTIFACT_LOADING  
3. GENE_IDENTIFIER_VALIDATION  
4. SAMPLE_METADATA_VALIDATION  
5. QC  
6. DESIGN_MATRIX_VALIDATION  
7. DIFFERENTIAL_EXPRESSION  
8. PATHWAY_ANALYSIS  
9. MSP_PRIORITIZATION  
10. EXPERIMENT_RECOMMENDATION  
11. AI_INTERPRETATION (optional; failure → `partial`)  
12. REPORT_ASSEMBLY  
13. COMPLETE  

Each stage stores status, times, method/pipeline versions, warnings, limitations, failure fields.

## Cancellation

`cancel_requested` checked between stages. Invalid scientific input fails closed without retry.
