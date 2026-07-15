# Data provenance

## Requirements

- Every scientific output records provenance.
- Every model result records: model name, model version, prompt/request version, input hashes, timestamp, random seed (where relevant), processing steps, uncertainty status.
- Completed scientific results are **immutable**; reruns create new versions.
- Observed, generated, and inferred labels are first-class and never silently stripped.

## Artifact identity

- Compute content hashes of inputs and outputs.
- Store artifacts via storage adapters with hash-keyed or versioned paths.
- Database rows reference artifact hashes and run IDs.

## Provenance record (logical schema)

| Field                          | Description                       |
| ------------------------------ | --------------------------------- |
| `run_id`                       | Immutable analysis/model run UUID |
| `parent_run_ids`               | Upstream runs                     |
| `evidence_kind`                | observed / generated / inferred   |
| `method_id` / `method_version` | Documented method                 |
| `model_name` / `model_version` | If model-backed                   |
| `request_or_prompt_version`    | Adapter/prompt version            |
| `input_hashes`                 | Ordered list                      |
| `output_hashes`                | Ordered list                      |
| `seed`                         | Optional                          |
| `processing_steps`             | Structured step list              |
| `uncertainty_status`           | Explicit enum/text                |
| `created_at`                   | Timestamp                         |
| `created_by`                   | Actor                             |

## UI/API contract

User-facing scientific results must expose source, method, caveat, evidence kind, and downloadable supporting table.

## AnalysisRun provenance

- Each run stores immutable `run_mode`, configuration, dataset/metadata version IDs, pipeline/method versions.
- Each stage records input/output artifact IDs, warnings, limitations, and failure category when applicable.
- Reproducibility bundle: [reproducibility-manifest.md](reproducibility-manifest.md).
- Cross-mode artifacts are rejected (fictional outputs must not attach to `REAL_ANALYSIS`; real outputs must not attach to `FICTIONAL_DEMO`).

## Anti-patterns

- Overwriting completed result rows.
- Mixing generated rows into observed tables without kind columns.
- Backfilling fake provenance.
- Silent fallback from real analysis to demo fixtures.
