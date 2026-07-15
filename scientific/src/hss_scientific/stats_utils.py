"""Transparent multiple-testing helpers."""

from __future__ import annotations

import numpy as np
from statsmodels.stats.multitest import multipletests


def benjamini_hochberg(p_values: np.ndarray) -> np.ndarray:
    if p_values.size == 0:
        return np.asarray([], dtype=float)
    cleaned = np.where(np.isfinite(p_values), p_values, 1.0)
    cleaned = np.clip(cleaned, 0.0, 1.0)
    _reject, adjusted, _a, _b = multipletests(cleaned, method="fdr_bh")
    return np.asarray(adjusted, dtype=float)
