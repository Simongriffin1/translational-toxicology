"""Differential expression baseline (bulk-de-v1)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from hss_scientific.bulk_rna.types import BulkRnaArtifacts, BulkRnaConfig
from hss_scientific.stats_utils import benjamini_hochberg
from hss_scientific.types import ExpressionMatrixKind


def prepare_expression_matrix(
    counts: pd.DataFrame,
    matrix_kind: ExpressionMatrixKind,
) -> pd.DataFrame:
    if matrix_kind == ExpressionMatrixKind.RAW_COUNTS:
        lib = counts.sum(axis=0)
        cpm = counts.divide(lib, axis=1) * 1e6
        return pd.DataFrame(np.log2(cpm + 1.0), index=counts.index, columns=counts.columns)
    return counts.astype(float)


def welch_ttest_gene(
    treated: np.ndarray,
    control: np.ndarray,
) -> tuple[float, float, float, float, float]:
    """Return log2FC, t-stat, raw p, Cohen's d, and CI half-width."""
    mean_t = float(np.mean(treated))
    mean_c = float(np.mean(control))
    log2fc = mean_t - mean_c
    n_t = len(treated)
    n_c = len(control)
    var_t = float(np.var(treated, ddof=1)) if n_t > 1 else 0.0
    var_c = float(np.var(control, ddof=1)) if n_c > 1 else 0.0
    se = np.sqrt(var_t / n_t + var_c / n_c) if n_t > 0 and n_c > 0 else np.nan
    if se == 0.0 or not np.isfinite(se):
        t_stat = 0.0
        p_value = 1.0
        ci_half = 0.0
    else:
        t_stat = log2fc / se
        df_num = (var_t / n_t + var_c / n_c) ** 2
        df_den = 0.0
        if n_t > 1 and var_t > 0:
            df_den += (var_t / n_t) ** 2 / (n_t - 1)
        if n_c > 1 and var_c > 0:
            df_den += (var_c / n_c) ** 2 / (n_c - 1)
        df = df_num / df_den if df_den > 0 else max(n_t + n_c - 2, 1)
        p_value = float(2.0 * stats.t.sf(abs(t_stat), df))
        t_crit = float(stats.t.ppf(0.975, df))
        ci_half = t_crit * se

    pooled_var = 0.0
    total_df = 0
    if n_t > 1:
        pooled_var += var_t * (n_t - 1)
        total_df += n_t - 1
    if n_c > 1:
        pooled_var += var_c * (n_c - 1)
        total_df += n_c - 1
    pooled_sd = np.sqrt(pooled_var / total_df) if total_df > 0 else 1.0
    cohens_d = log2fc / pooled_sd if pooled_sd > 0 else 0.0

    return log2fc, float(t_stat), p_value, float(cohens_d), float(ci_half)


def run_differential_expression(
    artifacts: BulkRnaArtifacts,
    cfg: BulkRnaConfig,
) -> pd.DataFrame:
    expr = prepare_expression_matrix(artifacts.counts, artifacts.matrix_kind)
    treated_ids = [s.sample_id for s in artifacts.samples if s.group == cfg.treated_group]
    control_ids = [s.sample_id for s in artifacts.samples if s.group == cfg.control_group]

    rows: list[dict[str, float | str]] = []
    for gene in expr.index:
        treated = expr.loc[gene, treated_ids].to_numpy(dtype=float)
        control = expr.loc[gene, control_ids].to_numpy(dtype=float)
        log2fc, t_stat, p_value, cohens_d, ci_half = welch_ttest_gene(treated, control)
        rows.append(
            {
                "gene": str(gene),
                "log2_fold_change": log2fc,
                "t_statistic": t_stat,
                "p_value": p_value,
                "cohens_d": cohens_d,
                "ci_half_width": ci_half,
            }
        )

    de = pd.DataFrame(rows)
    p_adj = benjamini_hochberg(de["p_value"].to_numpy(dtype=float))
    de["p_adj"] = p_adj
    de = de.sort_values(
        by=["p_adj", "p_value", "gene"],
        ascending=[True, True, True],
    ).reset_index(drop=True)
    return de


def build_volcano(de_table: pd.DataFrame) -> pd.DataFrame:
    neg_log = -np.log10(np.clip(de_table["p_value"].to_numpy(dtype=float), 1e-300, 1.0))
    return pd.DataFrame(
        {
            "gene": de_table["gene"],
            "log2_fold_change": de_table["log2_fold_change"],
            "neg_log10_p": neg_log,
            "p_adj": de_table["p_adj"],
        }
    )


def build_effect_sizes(de_table: pd.DataFrame) -> pd.DataFrame:
    return de_table[["gene", "cohens_d", "log2_fold_change", "ci_half_width"]].copy()


def build_pca(expr: pd.DataFrame, sample_ids: list[str]) -> pd.DataFrame:
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    mat = expr.loc[:, sample_ids].T.to_numpy(dtype=float)
    if mat.shape[0] < 2:
        return pd.DataFrame({"sample_id": sample_ids, "pc1": 0.0, "pc2": 0.0})
    scaled = StandardScaler().fit_transform(mat)
    n_comp = min(2, scaled.shape[0], scaled.shape[1])
    comps = PCA(n_components=n_comp).fit_transform(scaled)
    data: dict[str, object] = {"sample_id": sample_ids}
    data["pc1"] = comps[:, 0]
    data["pc2"] = comps[:, 1] if n_comp > 1 else 0.0
    return pd.DataFrame(data)
