# Model governance

## Scope

Covers statistical models, external generative biology models (e.g. Synthesize Bio), and LLMs used for reporting/assistance.

## Rules

- LLMs never calculate scientific statistics.
- Uploaded data is not sent to an LLM by default.
- LLMs receive only minimized, aggregated, explicitly permitted information.
- Complex models require outperformance vs simple baselines before recommendation use.
- Prefer transparent baselines.

## Transcriptomic generation (Synthesize Bio)

Typed adapter: `TranscriptomicGenerationProvider` in `scientific/src/hss_scientific/transcriptomic/`.

| Flag / credential                   | Behavior                                               |
| ----------------------------------- | ------------------------------------------------------ |
| `TRANSCRIPTOMIC_GENERATION_ENABLED` | Default `false` (integration off)                      |
| `TRANSCRIPTOMIC_GENERATION_MODE`    | `disabled` \| `mock` \| `live` — mock must be explicit |
| `SYNTHESIZE_API_KEY`                | **Official** credential env name (never log)           |
| `SYNTHBIO_API_KEY`                  | Optional alias only; prefer `SYNTHESIZE_API_KEY`       |

Live mode fails closed if credentials are absent — never silently substitutes mock data into production responses. Mock outputs are always labeled `MOCK` / `generated` and must never be described as Synthesize Bio API results.

### Documented `pysynthbio` APIs used

- `list_models()`
- `get_example_query(model_id=...)`
- `predict_query(query, model_id=...)`
- `set_synthesize_token(token=..., use_keyring=False)` for non-interactive auth (env `SYNTHESIZE_API_KEY` also supported by the SDK)

### Deferred / not used

Call shapes not relied on in our adapter (to avoid inventing undocumented fields): `poll_*` kwargs on `predict_query`, Arrow streaming / `return_download_url` workflows, and other undocumented response side channels. Client-side timeouts use `ThreadPoolExecutor` around the documented `predict_query` call.

Provenance recorded per run: model ID, package version, request hash, seed / sampling strategy / conditioning / `deterministic_latents` when present, immutable raw provider artifact, and evidence kind `generated`.

## Model card requirements

For each model in production paths:

| Field                            | Required                      |
| -------------------------------- | ----------------------------- |
| Name / version                   | Yes                           |
| Intended use                     | Yes                           |
| Out-of-scope uses                | Yes                           |
| Training data summary (if known) | Best effort; never invent     |
| Evaluation / baseline comparison | Yes before recommendation use |
| Limitations                      | Yes                           |
| Uncertainty reporting            | Yes                           |

## LLM scientific copilot

Typed adapter: `LLMProvider` in `scientific/src/hss_scientific/llm/`.

| Flag / credential        | Behavior                                               |
| ------------------------ | ------------------------------------------------------ |
| `LLM_ENABLED`            | Default `false` (AI off)                               |
| `LLM_MODE`               | `disabled` \| `mock` \| `live` — mock must be explicit |
| `LLM_API_KEY`            | **Official** credential env name (never log)           |
| `OPENAI_API_KEY`         | Optional alias only; prefer `LLM_API_KEY`              |
| `LLM_BASE_URL`           | OpenAI-compatible HTTP base URL                        |
| `LLM_MODEL`              | Model name for live calls                              |
| `LLM_DATA_USE_APPROVED`  | Required `true` when `LLM_ENABLED` in production       |

Live mode fails closed if credentials are absent — never silently substitutes mock data. Mock outputs are always labeled `MOCK` and must never be described as production AI results. Production refuses `LLM_MODE=mock`.

### Role of the LLM

- Orchestrator / writer only — **never** a scientific calculator.
- Receives minimized, aggregated, explicitly permitted inputs only.
- Raw uploaded expression matrices are rejected by a privacy guard before any provider call.
- Untrusted evidence text is sanitized for prompt-injection patterns.
- Internal artifact IDs that contributed to a prompt are recorded on agent results.

### Specialized agents (separate versioned prompts)

| Agent                         | Prompt version constant                      | Output schema              |
| ----------------------------- | -------------------------------------------- | -------------------------- |
| `protocol_parser`             | `protocol_parser@v1`                         | `ProtocolParseResult`      |
| `evidence_summarizer`         | `evidence_summarizer@v1`                     | `EvidenceSummaryResult`    |
| `safety_hypothesis_generator` | `safety_hypothesis_generator@v1`             | `SafetyHypothesisResult`   |
| `scientific_critic`           | `scientific_critic@v1`                       | `ScientificCriticResult`   |
| `decision_report_writer`      | `decision_report_writer@v1`                  | `DecisionReportResult`     |

There is no unrestricted general chat prompt. Golden prompt snapshot tests lock versions in `scientific/tests/test_llm_prompts.py`.

### Critic authority

Deterministic `critic_rules` are authoritative for reject/flag decisions (invented citations, clinical overclaim, toxicity-from-enrichment-only, clinical-from-generated-only, invented numbers, unsafe language). The LLM critic is advisory; disagreements are recorded. Decision reports may include **only** critic-approved claims.

### API surface

Thin org-isolated routes under `/projects/{id}/copilot/*` requiring `copilot:run` (or read for future GET). Audited; no raw matrices in audit metadata.

### AnalysisRun AI stage

`AI_INTERPRETATION` runs only after deterministic scientific stages succeed. It receives approved aggregates/result summaries from the run package — never raw matrices. An AI failure yields partial success / interpretation-failure without clearing QC/DE/pathway/MSP/recommendation artifacts.

## LLM prompt governance

- Version every prompt/request template.
- Separate prompts: parsing, evidence summary, hypothesis generation, criticism, reporting.
- Structured outputs with schema validation.
- Provider-independent adapter with mocks and contract tests.

## Failure policy

Production integration failures must surface typed errors. Never silently swap mocks into production responses.

## Change control

Method and model changes update [scientific-methods.md](scientific-methods.md), fixtures, and golden tests before enablement.
