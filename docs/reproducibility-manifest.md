# Reproducibility manifest

Endpoint: `GET /projects/{projectId}/runs/{runId}/reproducibility`

## Contents

- `run_mode`
- `pipeline_version`, method versions per stage
- `analysis_configuration` (frozen at start)
- `dataset_version_ids`, content hashes of input artifacts
- `output_hashes`, `processing_steps`
- stage list with statuses and timestamps
- `seed` when applicable
- `engines_executed_on_project_data` (must be `true` for successful REAL)
- `fictional_demo` (must be `true` only for FICTIONAL_DEMO)

## Rules

- Completing a run freezes the manifest fields on the row.
- Rerun copies configuration + dataset versions into a new run; does not mutate prior manifests.
- Reports and UI must cite the same manifests as section payloads.
