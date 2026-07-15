"""Small deterministic fixtures for mock transcriptomic generation."""

from __future__ import annotations

from typing import Any

# Deliberately small; not a biological gene panel.
MOCK_GENE_ORDER: tuple[str, ...] = tuple(f"MOCK_G{i}" for i in range(1, 9))


def mock_example_query(model_id: str) -> dict[str, Any]:
    """Return example queries matching documented field names only."""
    if model_id in {"gem-1-bulk", "gem-1-sc"}:
        strategy = "mean estimation" if model_id == "gem-1-sc" else "sample generation"
        return {
            "example_query": {
                "sampling_strategy": strategy,
                "inputs": [
                    {
                        "metadata": {
                            "sex": "female",
                            "sample_type": "primary tissue",
                            "tissue_ontology_id": "UBERON:0002107",
                        },
                        "num_samples": 2,
                    }
                ],
                "deterministic_latents": True,
                "seed": 42,
            }
        }
    if model_id.endswith("_reference-conditioning"):
        return {
            "example_query": {
                "sampling_strategy": "mean estimation",
                "conditioning": ["biological", "technical"],
                "inputs": [
                    {
                        "counts": [10 * i for i in range(1, len(MOCK_GENE_ORDER) + 1)],
                        "metadata": {
                            "perturbation_ontology_id": "CHEMBL25",
                            "perturbation_type": "compound",
                            "perturbation_time": "24 hours",
                            "perturbation_dose": "10 um",
                        },
                        "num_samples": 1,
                    }
                ],
                "fixed_total_count": False,
                "deterministic_latents": True,
                "seed": 7,
            }
        }
    if model_id.endswith("_predict-metadata"):
        return {
            "example_query": {
                "inputs": [
                    {"counts": [5 * i for i in range(1, len(MOCK_GENE_ORDER) + 1)]},
                ],
                "seed": 11,
            }
        }
    raise KeyError(model_id)
