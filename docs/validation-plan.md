# Validation plan

## Ladder

1. **Synthetic unit / golden** — deterministic fixtures in-repo.
2. **Controlled public benchmark** — when licensed and sized appropriately (not in git if large).
3. **Retrospective concordance** — generated vs observed on held-out studies (expert-designed).
4. **Blinded toxicologist review** — narrative and ranking usefulness.
5. **Prospective experiment utility** — does recommended next experiment reduce uncertainty?

## Pass rules

- Complex models must beat simple baselines on agreed metrics before recommendation use.
- Label integrity (observed/generated/inferred) audited in every release that touches evidence.
- No validation stage grants permission to claim clinical safety.

## Documentation

Each rung records methods, metrics, limitations, and unresolved questions. See [scientific-methods.md](scientific-methods.md) and [decision-log.md](decision-log.md).

## AnalysisRun validation (this phase)

- **REAL_ANALYSIS** must reproduce engine behavior on validated datasets (integration + Playwright upload journey).
- **FICTIONAL_DEMO** must remain labeled and must not be confused with upload analysis.
- No silent demo fallback; no cross-mode artifact mixing.
- Report completeness: refuse “complete” real reports when required stages did not finish.
- AI interpretation failure must not invalidate completed deterministic stages.