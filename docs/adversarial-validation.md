# Adversarial validation (Phase 13)

Thirty adversarial categories probe scientific integrity, tenancy, labeling, and security
failure modes. Catalog: `tests/adversarial/catalog.py`.

## Structure

| Path | Role |
|------|------|
| `tests/adversarial/catalog.py` | Categories 1–30 with failure/expected/pass/residual fields |
| `tests/adversarial/test_ci_safe.py` | CI-safe subset |
| `tests/adversarial/test_heavy.py` | Heavier / linkage suite (`workflow_dispatch`) |
| `tests/adversarial/validation-results.schema.json` | Machine-readable artifact schema |
| `tests/adversarial/generate_results.py` | Writes validation-results JSON |

Each category documents:

1. Failure simulated  
2. Expected behavior  
3. Warning / abstention  
4. Pass criteria  
5. Residual risk  

## Run

```bash
export PATH="$HOME/.local/bin:$PATH"

# CI-safe subset
uv run pytest tests/adversarial/test_ci_safe.py -q

# Generate artifact
uv run python -m tests.adversarial.generate_results --suite ci_safe \
  --out tests/adversarial/artifacts/validation-results.json

# Heavy suite (manual / workflow_dispatch)
uv run pytest tests/adversarial -m adversarial_heavy -q
```

## Policy

- Do **not** weaken tests to pass.
- Fix only genuine product defects required for correct behavior.
- No new product features in this phase beyond the test harness.
- See [known-limitations.md](known-limitations.md).
