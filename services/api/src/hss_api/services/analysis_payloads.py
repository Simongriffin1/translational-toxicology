"""Normalize hss_scientific.api engine dicts into AnalysisRun section payload shapes."""

from __future__ import annotations

from typing import Any
from uuid import UUID

PATHWAY_SCIENTIFIC_RESTRICTION = (
    "Pathway enrichment is hypothesis support, not proof of toxicity. "
    "Direction is only reported when the method supports it."
)

MSP_CLAIM_BOUNDARY = (
    "This prioritization score is not a clinical toxicity probability "
    "and must not be interpreted as a safety verdict."
)

DE_CAVEAT = "Differential expression is a molecular contrast, not a toxicity finding."
QC_CAVEAT = "QC flags sample quality; it does not measure toxicity."
REC_CAVEAT = "Recommendations do not claim clinical benefit of running an experiment."


def _result_ref(run_id: str, kind: str, item_id: str) -> str:
    return f"result:{run_id}:{kind}:{item_id}"


def _evidence_ref(evidence_id: str) -> str:
    return f"evidence:{evidence_id}"


def flatten_bulk_de_rows(bulk_result: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect de_table rows from single-arm or side_by_side bulk results."""
    rows: list[dict[str, Any]] = []
    if isinstance(bulk_result.get("results"), dict):
        for arm_name, arm in bulk_result["results"].items():
            if not isinstance(arm, dict):
                continue
            for row in arm.get("de_table") or []:
                item = dict(row)
                item["_arm"] = arm_name
                rows.append(item)
        return rows
    return [dict(r) for r in (bulk_result.get("de_table") or [])]


def flatten_bulk_warnings(bulk_result: dict[str, Any]) -> list[str]:
    warnings: list[str] = list(bulk_result.get("warnings") or [])
    if isinstance(bulk_result.get("results"), dict):
        for arm in bulk_result["results"].values():
            if isinstance(arm, dict):
                warnings.extend(str(w) for w in (arm.get("warnings") or []))
    return warnings


def flatten_bulk_limitations(bulk_result: dict[str, Any]) -> list[str]:
    lims: list[str] = list(bulk_result.get("limitations") or [])
    if isinstance(bulk_result.get("results"), dict):
        for arm in bulk_result["results"].values():
            if isinstance(arm, dict):
                lims.extend(str(x) for x in (arm.get("limitations") or []))
    return lims


def flatten_sample_qc(bulk_result: dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(bulk_result.get("sample_qc"), list):
        return list(bulk_result["sample_qc"])
    rows: list[dict[str, Any]] = []
    if isinstance(bulk_result.get("results"), dict):
        for arm in bulk_result["results"].values():
            if isinstance(arm, dict):
                rows.extend(list(arm.get("sample_qc") or []))
    return rows


def flatten_library_sizes(bulk_result: dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(bulk_result.get("library_sizes"), list):
        return list(bulk_result["library_sizes"])
    rows: list[dict[str, Any]] = []
    if isinstance(bulk_result.get("results"), dict):
        for arm in bulk_result["results"].values():
            if isinstance(arm, dict):
                rows.extend(list(arm.get("library_sizes") or []))
    return rows


def bulk_to_qc_payload(
    *,
    run_id: UUID,
    bulk_result: dict[str, Any],
    samples: list[dict[str, str]],
    method_version: str = "bulk-de-v1",
) -> dict[str, Any]:
    rid = str(run_id)
    lib = flatten_library_sizes(bulk_result)
    metrics: list[dict[str, Any]] = []
    if lib:
        sizes = [float(r.get("library_size", 0)) for r in lib]
        median = sorted(sizes)[len(sizes) // 2] if sizes else 0.0
        metrics.append(
            {
                "metric": "library_size_median",
                "value": median,
                "result_id": _result_ref(rid, "qc", "library_size"),
            }
        )
    metrics.append(
        {
            "metric": "n_samples",
            "value": len(samples),
            "result_id": _result_ref(rid, "qc", "n_samples"),
        }
    )
    warnings = flatten_bulk_warnings(bulk_result)
    status = "passed_with_flags" if warnings else "passed"
    return {
        "result_id": _result_ref(rid, "qc", "summary"),
        "method_id": "bulk-qc-v1",
        "method_version": method_version,
        "status": status,
        "metrics": metrics,
        "sample_qc": flatten_sample_qc(bulk_result),
        "library_sizes": lib,
        "claim_nature_by_sample": [
            {
                "sample_id": s["sample_id"],
                "claim_nature": s.get("evidence_kind", "observed"),
            }
            for s in samples
        ],
        "warnings": warnings,
        "limitations": flatten_bulk_limitations(bulk_result),
        "caveat": QC_CAVEAT,
        "evidence_refs": [_evidence_ref(f"dataset-sample-{s['sample_id']}") for s in samples[:8]],
    }


def bulk_to_expression_payload(
    *,
    run_id: UUID,
    bulk_result: dict[str, Any],
    design: str,
    samples: list[dict[str, str]],
    method_version: str = "bulk-de-v1",
) -> dict[str, Any]:
    rid = str(run_id)
    de_rows = flatten_bulk_de_rows(bulk_result)
    # Prefer observed claim nature when any sample is observed.
    natures = {s.get("evidence_kind", "observed") for s in samples}
    default_nature = "observed" if "observed" in natures else next(iter(natures), "observed")
    genes: list[dict[str, Any]] = []
    for row in de_rows:
        gene = str(row.get("gene", ""))
        genes.append(
            {
                "gene_id": gene,
                "log2_fc": row.get("log2_fold_change"),
                "p_value": row.get("p_value"),
                "adj_p_value": row.get("p_adj"),
                "claim_nature": default_nature,
                "arm": row.get("_arm"),
                "result_id": _result_ref(rid, "expression", gene or "unknown"),
            }
        )
    return {
        "result_id": _result_ref(rid, "expression", "de_table"),
        "method_id": "bulk-de-v1",
        "method_version": method_version,
        "design": design,
        "genes": genes,
        "warnings": flatten_bulk_warnings(bulk_result),
        "limitations": flatten_bulk_limitations(bulk_result),
        "caveat": DE_CAVEAT,
        "evidence_refs": [_evidence_ref("bulk-rna-engine")],
        "engines_executed_on_project_data": True,
    }


def pathway_to_payload(
    *,
    run_id: UUID,
    pathway_result: dict[str, Any],
) -> dict[str, Any]:
    rid = str(run_id)
    rows_out: list[dict[str, Any]] = []
    for item in pathway_result.get("results") or []:
        pid = str(item.get("pathway_id", ""))
        rows_out.append(
            {
                "pathway_id": pid,
                "pathway_name": item.get("pathway_name"),
                "p_value": item.get("adjusted_p_value", item.get("raw_p_value")),
                "raw_p_value": item.get("raw_p_value"),
                "adjusted_p_value": item.get("adjusted_p_value"),
                "overlap": item.get("n_overlap"),
                "direction": item.get("direction"),
                "evidence_classification": item.get("evidence_classification"),
                "result_id": _result_ref(rid, "pathways", pid or "unknown"),
            }
        )
    method = str(pathway_result.get("method") or "ora")
    return {
        "result_id": _result_ref(rid, "pathways", method),
        "method_id": f"pathway-{method}-v1",
        "method_version": str(pathway_result.get("config_version") or "pathway-v1"),
        "rows": rows_out,
        "scientific_restriction": PATHWAY_SCIENTIFIC_RESTRICTION,
        "caveat": PATHWAY_SCIENTIFIC_RESTRICTION,
        "limitations": list(pathway_result.get("limitations") or []),
        "provenance": pathway_result.get("provenance"),
        "evidence_refs": [_evidence_ref("pathway-engine")],
    }


def msp_to_payload(
    *,
    run_id: UUID,
    msp_result: dict[str, Any],
    tissue_id: str,
) -> dict[str, Any]:
    rid = str(run_id)
    claim = str(msp_result.get("claim_boundary") or MSP_CLAIM_BOUNDARY)
    return {
        "result_id": _result_ref(rid, "safety", "msp"),
        "method_id": "msp-v1",
        "method_version": str(msp_result.get("config_version") or "msp-v1"),
        "tissue_id": tissue_id,
        "score": msp_result.get("score"),
        "abstained": msp_result.get("abstained"),
        "abstention_reason": msp_result.get("abstention_reason"),
        "interpretation": msp_result.get("interpretation"),
        "components": {
            c["name"]: c.get("value")
            for c in (msp_result.get("contributions") or [])
            if isinstance(c, dict) and "name" in c
        },
        "contributions": msp_result.get("contributions"),
        "evidence_kinds": msp_result.get("evidence_kinds"),
        "weights_provisional": msp_result.get("weights_provisional"),
        "uncertainty_level": msp_result.get("uncertainty_level"),
        "caveat": claim,
        "claim_boundary": claim,
        "limitations": list(msp_result.get("limitations") or []),
        "evidence_refs": [_evidence_ref("msp-engine")],
    }


def recommendations_to_payload(
    *,
    run_id: UUID,
    rec_result: dict[str, Any],
) -> dict[str, Any]:
    rid = str(run_id)
    ranked: list[dict[str, Any]] = []
    for idx, item in enumerate(rec_result.get("ranked") or [], start=1):
        ranked.append(
            {
                "rank": idx,
                "experiment": item.get("recommendation_type"),
                "recommendation_type": item.get("recommendation_type"),
                "priority_score": item.get("priority_score"),
                "rationale": item.get("rationale"),
                "scientific_question": item.get("scientific_question"),
                "rule_match": item.get("rule_match"),
                "result_id": _result_ref(rid, "recommendations", f"rank-{idx}"),
                "evidence_refs": [_evidence_ref("recommendation-engine")],
            }
        )
    return {
        "result_id": _result_ref(rid, "recommendations", "ranked"),
        "method_id": "exp-rec-v1",
        "method_version": str(rec_result.get("config_version") or "exp-rec-v1"),
        "ranked": ranked,
        "deprioritized": rec_result.get("deprioritized"),
        "abstained": rec_result.get("abstained"),
        "abstention_reason": rec_result.get("abstention_reason"),
        "caveat": REC_CAVEAT,
        "limitations": list(rec_result.get("limitations") or []),
        "evidence_refs": [_evidence_ref("recommendation-engine")],
    }


def critic_envelope_to_payload(
    *,
    run_id: UUID,
    critic_envelope: dict[str, Any],
) -> dict[str, Any]:
    """Map ScientificCriticAgent envelope / result dict into run critic_payload."""
    rid = str(run_id)
    raw_result = critic_envelope.get("result")
    result: dict[str, Any]
    if isinstance(raw_result, dict):
        result = raw_result
    elif isinstance(critic_envelope, dict):
        result = critic_envelope
    else:
        result = {}
    notes_raw = result.get("notes") or result.get("critiques") or []
    notes: list[dict[str, Any]] = []
    if isinstance(notes_raw, list):
        for i, note in enumerate(notes_raw):
            if isinstance(note, dict):
                notes.append(
                    {
                        "severity": note.get("severity") or note.get("severity_level") or "info",
                        "text": note.get("text") or note.get("message") or str(note),
                        "result_id": _result_ref(rid, "critic", f"note-{i + 1}"),
                    }
                )
            else:
                notes.append(
                    {
                        "severity": "info",
                        "text": str(note),
                        "result_id": _result_ref(rid, "critic", f"note-{i + 1}"),
                    }
                )
    return {
        "result_id": _result_ref(rid, "critic", "notes"),
        "method_id": "scientific-critic-v1",
        "notes": notes,
        "claim_natures": ["inferred"],
        "envelope": {
            k: critic_envelope.get(k)
            for k in ("status", "provider_mode", "model_name", "model_version")
            if k in critic_envelope
        },
    }


def derive_msp_components(
    *,
    de_rows: list[dict[str, Any]],
    pathway_result: dict[str, Any],
    samples: list[dict[str, str]],
    overrides: dict[str, float | None] | None = None,
) -> dict[str, float | None]:
    """Transparent DE/pathway-derived MSP components (not clinical risk estimates)."""
    abs_effects = [abs(float(r.get("log2_fold_change") or 0.0)) for r in de_rows]
    mean_abs = sum(abs_effects) / len(abs_effects) if abs_effects else 0.0
    # Soft clip into [0, 1] for scoring inputs.
    perturbation = min(1.0, mean_abs / 2.0)
    n_treated = sum(1 for s in samples if s.get("group") == "treated")
    n_control = sum(1 for s in samples if s.get("group") == "control")
    min_n = min(n_treated, n_control)
    replicate = 0.3 if min_n <= 1 else (0.6 if min_n == 2 else 0.8)
    pathway_hits = pathway_result.get("results") or []
    stress = 0.0
    if pathway_hits:
        best = min(float(p.get("adjusted_p_value") or 1.0) for p in pathway_hits)
        stress = max(0.0, min(1.0, 1.0 - best))
    kinds = {s.get("evidence_kind", "observed") for s in samples}
    generated_only = 1.0 if kinds == {"generated"} else 0.0
    components: dict[str, float | None] = {
        "perturbation_magnitude": perturbation,
        "replicate_consistency": replicate,
        "method_consistency": 0.5,
        "stress_pathway_evidence": stress,
        "tissue_relevance": 0.5,
        "target_expression": None,
        "known_mechanism": None,
        "observed_data_agreement": 0.5 if "observed" in kinds else None,
        "external_evidence": None,
        "uncertainty_penalty": 0.4 if min_n < 3 else 0.2,
        "ood_penalty": 0.1,
        "generated_only_penalty": generated_only,
        "conflicting_evidence_penalty": 0.0,
    }
    if overrides:
        for key, value in overrides.items():
            components[key] = value
    return components


def evidence_composition_from_samples(samples: list[dict[str, str]]) -> dict[str, Any]:
    observed_n = sum(1 for s in samples if s.get("evidence_kind", "observed") == "observed")
    generated_n = sum(1 for s in samples if s.get("evidence_kind") == "generated")
    inferred_n = sum(1 for s in samples if s.get("evidence_kind") == "inferred")
    labels = sorted({s.get("evidence_kind", "observed") for s in samples})
    return {
        "observed_n": observed_n,
        "generated_n": generated_n,
        "inferred_n": inferred_n,
        "labels": labels,
    }
