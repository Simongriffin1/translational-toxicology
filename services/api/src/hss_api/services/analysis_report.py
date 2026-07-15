"""Deterministic demo fixtures and HTML research report (sections 1–15) for AnalysisRun."""

from __future__ import annotations

import hashlib
import html
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

CLAIM_BOUNDARY = (
    "Research-use molecular hypotheses and prioritization only. "
    "Not a clinical toxicity probability, safety verdict, or proof of toxicity. "
    "Outputs require experimental validation. Generated data is never presented as observed."
)

PIPELINE_VERSION = "hss-pipeline-v1"

# Report sections 1–15 (product Phase 11).
REPORT_SECTION_TITLES: tuple[str, ...] = (
    "Claim boundary and intended use",
    "Run overview",
    "Candidates and targets",
    "Experiment definition",
    "Data sources and provenance",
    "Observed versus generated composition",
    "Quality control",
    "Differential expression",
    "Pathway enrichment",
    "Molecular safety prioritization",
    "Experiment recommendations",
    "Uncertainty and caveats",
    "Scientific critic notes",
    "Reproducibility",
    "Evidence and result ID appendix",
)

SECTION_KEYS = (
    "qc",
    "expression",
    "pathways",
    "safety",
    "recommendations",
    "critic",
)


def _result_ref(run_id: str, kind: str, item_id: str) -> str:
    return f"result:{run_id}:{kind}:{item_id}"


def _evidence_ref(evidence_id: str) -> str:
    return f"evidence:{evidence_id}"


def build_demo_fixture(
    *,
    run_id: UUID,
    candidate_ids: list[str],
    experiment_definition_id: str | None,
    dataset_version_ids: list[str],
    simulation_run_id: str | None,
    model_name: str | None,
    model_version: str | None,
    include_generated: bool = True,
) -> dict[str, Any]:
    """Build deterministic section payloads + tables for a completed demo run."""
    rid = str(run_id)
    observed_evidence = "ev-observed-demo-001"
    generated_evidence = "ev-generated-demo-002"
    composition = {
        "observed_n": 4 if not include_generated else 2,
        "generated_n": 2 if include_generated else 0,
        "inferred_n": 0,
        "labels": ["observed", "generated"] if include_generated else ["observed"],
    }
    if include_generated:
        warnings = [
            "FICTIONAL DEMO FIXTURE — not derived from project uploaded data. "
            "Demo packaging only; scientific engines were not executed on linked datasets.",
            "Generated samples are model-estimated profiles and must not be treated as measured data.",
        ]
        uncertainty = "moderate"
    else:
        warnings = [
            "FICTIONAL DEMO FIXTURE — not derived from project uploaded data. "
            "Demo packaging only; scientific engines were not executed on linked datasets.",
        ]
        uncertainty = "low"

    qc_metrics: list[dict[str, Any]] = [
        {
            "metric": "library_size_median",
            "value": 1_200_000,
            "result_id": _result_ref(rid, "qc", "library_size"),
        },
        {
            "metric": "detected_genes_median",
            "value": 12_400,
            "result_id": _result_ref(rid, "qc", "detected_genes"),
        },
    ]
    qc: dict[str, Any] = {
        "result_id": _result_ref(rid, "qc", "summary"),
        "method_id": "bulk-qc-v1",
        "method_version": "bulk-de-v1",
        "status": "passed_with_flags" if include_generated else "passed",
        "metrics": qc_metrics,
        "claim_nature_by_sample": (
            [
                {"sample_id": "obs_c1", "claim_nature": "observed"},
                {"sample_id": "obs_t1", "claim_nature": "observed"},
                {"sample_id": "gen_c1", "claim_nature": "generated"},
                {"sample_id": "gen_t1", "claim_nature": "generated"},
            ]
            if include_generated
            else [
                {"sample_id": "obs_c1", "claim_nature": "observed"},
                {"sample_id": "obs_t1", "claim_nature": "observed"},
            ]
        ),
        "caveat": "QC flags sample quality; it does not measure toxicity.",
        "evidence_refs": [_evidence_ref(observed_evidence)]
        + ([_evidence_ref(generated_evidence)] if include_generated else []),
    }

    expression_genes: list[dict[str, Any]] = [
        {
            "gene_id": "GENE_A",
            "log2_fc": 1.8,
            "p_value": 0.001,
            "adj_p_value": 0.01,
            "claim_nature": "observed",
            "result_id": _result_ref(rid, "expression", "GENE_A"),
        },
        {
            "gene_id": "GENE_B",
            "log2_fc": -0.9,
            "p_value": 0.02,
            "adj_p_value": 0.08,
            "claim_nature": "observed",
            "result_id": _result_ref(rid, "expression", "GENE_B"),
        },
        {
            "gene_id": "GENE_C",
            "log2_fc": 0.4,
            "p_value": 0.3,
            "adj_p_value": 0.5,
            "claim_nature": "generated" if include_generated else "observed",
            "result_id": _result_ref(rid, "expression", "GENE_C"),
        },
    ]
    expression: dict[str, Any] = {
        "result_id": _result_ref(rid, "expression", "de_table"),
        "method_id": "bulk-de-v1",
        "method_version": "bulk-de-v1",
        "design": "side_by_side" if include_generated else "observed_only",
        "genes": expression_genes,
        "caveat": "Differential expression is a molecular contrast, not a toxicity finding.",
        "evidence_refs": [_evidence_ref(observed_evidence)],
    }

    pathway_rows: list[dict[str, Any]] = [
        {
            "pathway_id": "PW:LIVER_STRESS",
            "pathway_name": "Liver stress response (fixture)",
            "p_value": 0.004,
            "overlap": 3,
            "result_id": _result_ref(rid, "pathways", "PW:LIVER_STRESS"),
        },
        {
            "pathway_id": "PW:XENOBIOTIC",
            "pathway_name": "Xenobiotic metabolism (fixture)",
            "p_value": 0.03,
            "overlap": 2,
            "result_id": _result_ref(rid, "pathways", "PW:XENOBIOTIC"),
        },
    ]
    pathways: dict[str, Any] = {
        "result_id": _result_ref(rid, "pathways", "ora"),
        "method_id": "pathway-ora-v1",
        "method_version": "pathway-ora-v1",
        "rows": pathway_rows,
        "caveat": (
            "Pathway enrichment is hypothesis support, not proof of toxicity. "
            "Direction is only reported when the method supports it."
        ),
        "evidence_refs": [_evidence_ref(observed_evidence)],
    }

    safety: dict[str, Any] = {
        "result_id": _result_ref(rid, "safety", "msp"),
        "method_id": "msp-v1",
        "method_version": "msp-v1",
        "tissue_id": "liver",
        "score": 0.62,
        "abstained": False,
        "interpretation": (
            "Higher molecular safety-prioritization score means higher priority for "
            "expert review — not greater toxicity or clinical risk."
        ),
        "components": {
            "perturbation_magnitude": 0.7,
            "replicate_consistency": 0.6,
            "uncertainty_penalty": 0.3,
        },
        "evidence_kinds": composition["labels"],
        "caveat": "Prioritization score is not a clinical toxicity probability.",
        "evidence_refs": [_evidence_ref(observed_evidence)]
        + ([_evidence_ref(generated_evidence)] if include_generated else []),
    }

    recommendation_ranked: list[dict[str, Any]] = [
        {
            "rank": 1,
            "experiment": "human_hepatocyte_dose_response_rna",
            "rationale": "Reduce dose-response uncertainty for liver transcriptomic liability.",
            "result_id": _result_ref(rid, "recommendations", "rank-1"),
            "evidence_refs": [_evidence_ref(observed_evidence)],
        },
        {
            "rank": 2,
            "experiment": "off_target_panel_liver",
            "rationale": "Clarify suspected off-target contribution before interpreting pathways.",
            "result_id": _result_ref(rid, "recommendations", "rank-2"),
            "evidence_refs": [_evidence_ref(observed_evidence)],
        },
    ]
    recommendations: dict[str, Any] = {
        "result_id": _result_ref(rid, "recommendations", "ranked"),
        "method_id": "exp-rec-v1",
        "method_version": "exp-rec-v1",
        "ranked": recommendation_ranked,
        "abstained": False,
        "caveat": "Recommendations do not claim clinical benefit of running an experiment.",
    }

    critic: dict[str, Any] = {
        "result_id": _result_ref(rid, "critic", "notes"),
        "method_id": "scientific-critic-v1",
        "notes": [
            {
                "severity": "high",
                "text": "Do not interpret pathway enrichment as toxicity proof.",
                "result_id": _result_ref(rid, "critic", "note-1"),
            },
            {
                "severity": "high",
                "text": (
                    "Generated samples remain labeled generated; do not pool with "
                    "observed without an explicit side-by-side design."
                    if include_generated
                    else "Observed-only design: confirm comparator and dose units before DE re-run."
                ),
                "result_id": _result_ref(rid, "critic", "note-2"),
            },
        ],
        "caveat": "Critic notes are structured heuristics, not LLM-calculated statistics.",
    }

    tables: dict[str, list[dict[str, Any]]] = {
        "expression": [
            {
                "gene_id": g["gene_id"],
                "log2_fc": g["log2_fc"],
                "p_value": g["p_value"],
                "adj_p_value": g["adj_p_value"],
                "claim_nature": g["claim_nature"],
                "result_id": g["result_id"],
            }
            for g in expression_genes
        ],
        "pathways": [
            {
                "pathway_id": r["pathway_id"],
                "pathway_name": r["pathway_name"],
                "p_value": r["p_value"],
                "overlap": r["overlap"],
                "result_id": r["result_id"],
            }
            for r in pathway_rows
        ],
        "safety": [
            {
                "tissue_id": safety["tissue_id"],
                "score": safety["score"],
                "method_id": safety["method_id"],
                "result_id": safety["result_id"],
                "interpretation": safety["interpretation"],
            }
        ],
        "recommendations": [
            {
                "rank": r["rank"],
                "experiment": r["experiment"],
                "rationale": r["rationale"],
                "result_id": r["result_id"],
            }
            for r in recommendation_ranked
        ],
        "qc": [
            {
                "metric": m["metric"],
                "value": m["value"],
                "result_id": m["result_id"],
            }
            for m in qc_metrics
        ],
    }

    payload_blob = f"{rid}|{composition}|{expression}|{pathways}|{safety}"
    out_hash = hashlib.sha256(payload_blob.encode()).hexdigest()
    input_blob = (
        f"c={','.join(candidate_ids)}|e={experiment_definition_id}|"
        f"d={','.join(dataset_version_ids)}|s={simulation_run_id}"
    )
    in_hash = hashlib.sha256(input_blob.encode()).hexdigest()

    return {
        "evidence_composition": composition,
        "uncertainty_status": uncertainty,
        "warnings": warnings,
        "qc_payload": qc,
        "expression_payload": expression,
        "pathway_payload": pathways,
        "safety_payload": safety,
        "recommendations_payload": recommendations,
        "critic_payload": critic,
        "table_artifacts": tables,
        "input_hashes": [in_hash],
        "output_hashes": [out_hash],
        "processing_steps": [
            "demo_fixture_packaging",
            "not_executed_on_project_datasets",
            "report_packaging",
        ],
        "seed": 42,
        "reproducibility": {
            "pipeline_version": PIPELINE_VERSION,
            "model_name": model_name,
            "model_version": model_version,
            "fixture": "phase11-demo-v1",
            "deterministic": True,
            "engines_executed_on_project_data": False,
            "fictional_demo": True,
        },
        "model_name": model_name or "hss-demo-analysis",
        "model_version": model_version or "demo-v1",
        "pipeline_version": PIPELINE_VERSION,
    }


def rows_to_csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    headers: list[str] = []
    for row in rows:
        for key in row:
            if key not in headers:
                headers.append(key)

    def cell(value: Any) -> str:
        text = "" if value is None else str(value)
        if any(c in text for c in (",", '"', "\n", "\r")):
            return '"' + text.replace('"', '""') + '"'
        # CSV formula-injection guard
        if text and text[0] in ("=", "+", "-", "@"):
            return "'" + text
        return text

    lines = [",".join(headers)]
    for row in rows:
        lines.append(",".join(cell(row.get(h)) for h in headers))
    return "\n".join(lines) + "\n"


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _claim_line(*, text: str, refs: list[str]) -> str:
    ref_html = ", ".join(f"<code>{_esc(r)}</code>" for r in refs) if refs else "<em>missing evidence</em>"
    return f"<p>{_esc(text)} <span class=\"refs\">[{ref_html}]</span></p>"


def generate_report_html(run: Any, *, missing_evidence_ok: bool = False) -> str:
    """Render sections 1–15. Every scientific claim must cite evidence or result IDs."""
    run_id = str(run.id)
    generated_at = datetime.now(timezone.utc).isoformat()
    composition = run.evidence_composition or {}
    warnings = run.warnings or []
    run_mode = str(getattr(run, "run_mode", "") or "")
    repro = getattr(run, "reproducibility", None) or {}
    fictional = run_mode == "FICTIONAL_DEMO" or repro.get("fictional_demo") is True
    dataset_ids = [str(d) for d in (getattr(run, "dataset_version_ids", None) or [])]

    def section_block(number: int, body: str) -> str:
        title = REPORT_SECTION_TITLES[number - 1]
        return (
            f'<section id="section-{number}" aria-labelledby="h-{number}">'
            f"<h2 id=\"h-{number}\">{number}. {_esc(title)}</h2>{body}</section>"
        )

    if fictional:
        mode_banner = (
            '<p class="fiction-watermark" role="status">'
            "FICTIONAL DEMO — not derived from project uploaded data. "
            "Synthetic packaging only; scientific engines were not executed "
            "on linked datasets."
            "</p>"
        )
    elif run_mode == "REAL_ANALYSIS":
        mode_banner = (
            '<p class="real-banner" role="status">'
            f"REAL ANALYSIS — dataset version id(s): "
            f"{_esc(', '.join(dataset_ids) if dataset_ids else 'none')}."
            "</p>"
        )
    elif run_mode == "LEGACY_UNCLASSIFIED":
        mode_banner = (
            '<p class="legacy-banner" role="status">'
            "LEGACY UNCLASSIFIED — mode was not recorded at create time; "
            "do not assume engines ran on project data."
            "</p>"
        )
    else:
        mode_banner = ""

    s1 = _claim_line(
        text=CLAIM_BOUNDARY,
        refs=[_result_ref(run_id, "meta", "claim_boundary")],
    )

    s2 = "".join(
        [
            _claim_line(
                text=f"Analysis run status: {run.status}; version {run.version}.",
                refs=[_result_ref(run_id, "meta", "status")],
            ),
            _claim_line(
                text=(
                    f"Model: {run.model_name or 'n/a'} "
                    f"version {run.model_version or 'n/a'}; "
                    f"pipeline {run.pipeline_version}."
                ),
                refs=[_result_ref(run_id, "meta", "model")],
            ),
            _claim_line(
                text=f"Uncertainty status: {run.uncertainty_status}.",
                refs=[_result_ref(run_id, "meta", "uncertainty")],
            ),
        ]
    )

    cand_ids = [str(c) for c in (run.candidate_ids or [])]
    if cand_ids:
        s3 = "".join(
            _claim_line(
                text=f"Candidate linked: {cid}.",
                refs=[_result_ref(run_id, "candidate", cid)],
            )
            for cid in cand_ids
        )
    else:
        s3 = _claim_line(
            text="No candidates linked to this run.",
            refs=[_result_ref(run_id, "candidate", "none")],
        )

    if run.experiment_definition_id:
        s4 = _claim_line(
            text=f"Experiment definition {run.experiment_definition_id}.",
            refs=[_result_ref(run_id, "experiment", str(run.experiment_definition_id))],
        )
    else:
        s4 = _claim_line(
            text="No experiment definition linked.",
            refs=[_result_ref(run_id, "experiment", "none")],
        )

    ds_ids = [str(d) for d in (run.dataset_version_ids or [])]
    sim = str(run.simulation_run_id) if run.simulation_run_id else None
    source_parts: list[str] = []
    if ds_ids:
        source_parts.append("datasets: " + ", ".join(ds_ids))
    if sim:
        source_parts.append(f"simulation: {sim}")
    if not source_parts:
        source_parts.append("no dataset or simulation linked")
    s5 = _claim_line(
        text="Data sources — " + "; ".join(source_parts) + ".",
        refs=[_result_ref(run_id, "data_source", h) for h in (run.input_hashes or ["none"])],
    )

    s6 = _claim_line(
        text=(
            f"Composition observed_n={composition.get('observed_n', 0)}, "
            f"generated_n={composition.get('generated_n', 0)}, "
            f"inferred_n={composition.get('inferred_n', 0)}. "
            "Generated profiles are labeled generated and are not observed subjects."
        ),
        refs=[_result_ref(run_id, "composition", "summary")],
    )

    qc = run.qc_payload or {}
    if qc:
        s7 = _claim_line(
            text=f"QC status {qc.get('status')}; method {qc.get('method_id')}. {qc.get('caveat', '')}",
            refs=[str(qc.get("result_id", _result_ref(run_id, "qc", "missing")))]
            + [str(r) for r in qc.get("evidence_refs", [])],
        )
    else:
        s7 = _claim_line(
            text="QC section not available for this run."
            + ("" if missing_evidence_ok else " Missing evidence for QC claims."),
            refs=[_result_ref(run_id, "qc", "unavailable")],
        )

    expr = run.expression_payload or {}
    if expr and expr.get("genes"):
        gene_bits = []
        for g in expr["genes"][:5]:
            gene_bits.append(
                _claim_line(
                    text=(
                        f"Gene {g.get('gene_id')}: log2FC={g.get('log2_fc')} "
                        f"adj_p={g.get('adj_p_value')} claim_nature={g.get('claim_nature')}."
                    ),
                    refs=[str(g.get("result_id")), *[str(r) for r in expr.get("evidence_refs", [])]],
                )
            )
        s8 = "".join(gene_bits) + _claim_line(
            text=str(expr.get("caveat", "")),
            refs=[str(expr.get("result_id"))],
        )
    else:
        s8 = _claim_line(
            text="Expression / DE results not available.",
            refs=[_result_ref(run_id, "expression", "unavailable")],
        )

    pw = run.pathway_payload or {}
    if pw and pw.get("rows"):
        bits = []
        for row in pw["rows"]:
            bits.append(
                _claim_line(
                    text=(
                        f"Pathway {row.get('pathway_name')} ({row.get('pathway_id')}) "
                        f"p={row.get('p_value')}."
                    ),
                    refs=[str(row.get("result_id")), *[str(r) for r in pw.get("evidence_refs", [])]],
                )
            )
        s9 = "".join(bits) + _claim_line(
            text=str(pw.get("caveat", "")),
            refs=[str(pw.get("result_id"))],
        )
    else:
        s9 = _claim_line(
            text="Pathway results not available.",
            refs=[_result_ref(run_id, "pathways", "unavailable")],
        )

    safety = run.safety_payload or {}
    if safety:
        s10 = _claim_line(
            text=(
                f"Molecular safety-prioritization score={safety.get('score')} "
                f"(tissue={safety.get('tissue_id')}). {safety.get('interpretation', '')} "
                f"{safety.get('caveat', '')}"
            ),
            refs=[str(safety.get("result_id")), *[str(r) for r in safety.get("evidence_refs", [])]],
        )
    else:
        s10 = _claim_line(
            text="Safety prioritization not available.",
            refs=[_result_ref(run_id, "safety", "unavailable")],
        )

    rec = run.recommendations_payload or {}
    if rec and rec.get("ranked"):
        bits = []
        for item in rec["ranked"]:
            bits.append(
                _claim_line(
                    text=f"Rank {item.get('rank')}: {item.get('experiment')} — {item.get('rationale')}",
                    refs=[
                        str(item.get("result_id")),
                        *[str(r) for r in item.get("evidence_refs", [])],
                    ],
                )
            )
        s11 = "".join(bits) + _claim_line(
            text=str(rec.get("caveat", "")),
            refs=[str(rec.get("result_id"))],
        )
    else:
        s11 = _claim_line(
            text="Recommendations not available.",
            refs=[_result_ref(run_id, "recommendations", "unavailable")],
        )

    warn_bits = [
        _claim_line(text=f"Warning: {w}", refs=[_result_ref(run_id, "warning", str(i))])
        for i, w in enumerate(warnings)
    ]
    s12 = "".join(warn_bits) or _claim_line(
        text=f"Uncertainty status recorded as {run.uncertainty_status}; no additional warnings.",
        refs=[_result_ref(run_id, "meta", "uncertainty")],
    )

    critic = run.critic_payload or {}
    if critic and critic.get("notes"):
        s13 = "".join(
            _claim_line(
                text=f"[{n.get('severity')}] {n.get('text')}",
                refs=[str(n.get("result_id"))],
            )
            for n in critic["notes"]
        )
    else:
        s13 = _claim_line(
            text="No critic notes recorded.",
            refs=[_result_ref(run_id, "critic", "none")],
        )

    repro = run.reproducibility or {}
    s14 = "".join(
        [
            _claim_line(
                text=f"Input hashes: {', '.join(str(h) for h in (run.input_hashes or [])) or 'none'}.",
                refs=[_result_ref(run_id, "repro", "input_hashes")],
            ),
            _claim_line(
                text=f"Output hashes: {', '.join(str(h) for h in (run.output_hashes or [])) or 'none'}.",
                refs=[_result_ref(run_id, "repro", "output_hashes")],
            ),
            _claim_line(
                text=(
                    f"Processing steps: {', '.join(str(s) for s in (run.processing_steps or [])) or 'none'}. "
                    f"Seed={run.seed}. Repro metadata={repro}."
                ),
                refs=[_result_ref(run_id, "repro", "steps")],
            ),
        ]
    )

    appendix_refs: list[str] = [_result_ref(run_id, "meta", "run")]
    for payload in (qc, expr, pw, safety, rec, critic):
        if isinstance(payload, dict) and payload.get("result_id"):
            appendix_refs.append(str(payload["result_id"]))
        if isinstance(payload, dict):
            for er in payload.get("evidence_refs", []) or []:
                appendix_refs.append(str(er))
    s15 = _claim_line(
        text="Appendix of evidence and result identifiers for this immutable run package.",
        refs=appendix_refs,
    )

    bodies = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15]
    sections_html = "".join(section_block(i + 1, bodies[i]) for i in range(15))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>HSS Analysis Report { _esc(run_id) }</title>
  <style>
    body {{ font-family: Georgia, 'Times New Roman', serif; margin: 2rem; color: #111; line-height: 1.45; }}
    h1 {{ font-size: 1.5rem; }}
    h2 {{ font-size: 1.15rem; margin-top: 1.5rem; border-bottom: 1px solid #ccc; }}
    code {{ font-size: 0.85em; background: #f4f4f4; padding: 0.1em 0.3em; }}
    .refs {{ color: #444; font-size: 0.9em; }}
    .boundary {{ background: #fff8e6; border: 1px solid #e6c200; padding: 0.75rem; }}
    .meta {{ color: #555; font-size: 0.9rem; }}
    .fiction-watermark {{
      background: #fff0f0; border: 2px dashed #b00020; color: #7a0015;
      padding: 0.75rem; font-weight: bold; text-transform: uppercase;
    }}
    .real-banner {{
      background: #eef7f1; border: 1px solid #2e7d4f; color: #1b4332;
      padding: 0.75rem;
    }}
    .legacy-banner {{
      background: #f4f4f4; border: 1px solid #888; color: #333; padding: 0.75rem;
    }}
  </style>
</head>
<body>
  <header>
    <h1>Human Safety Simulator — Research Report</h1>
    {mode_banner}
    <p class="boundary">{_esc(CLAIM_BOUNDARY)}</p>
    <p class="meta">Run <code>{_esc(run_id)}</code> · mode <code>{_esc(run_mode or 'unspecified')}</code> · generated { _esc(generated_at) } · PDF optional (not required)</p>
  </header>
  <main>
    {sections_html}
  </main>
</body>
</html>
"""
