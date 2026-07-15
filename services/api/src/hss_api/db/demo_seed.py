"""Deterministic fictional liver-candidate demo seed (never production by default).

Seeds through repository / scientific APIs — no manual SQL edits.
Rerunnable and deletable via ``seed_demo`` / ``reset_demo``.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_scientific.api import (
    analyze_bulk_rna,
    analyze_pathways_ora,
    prioritize_molecular_safety,
    recommend_next_experiments,
)

from hss_api.config import Settings
from hss_api.db.seed import ORG_A_ID, SCIENTIST_ID, seed_development_data
from hss_api.models import Project
from hss_api.models.enums import (
    AssayType,
    ClaimNature,
    DevelopmentStage,
    DoseUnit,
    EvidenceStatus,
    EvidenceType,
    MappingStatus,
    MechanismAction,
    Modality,
    ObservationStatus,
    PerturbationType,
    ReviewerApprovalStatus,
    SequencingType,
    TargetIdentifierSource,
    TargetRelationshipType,
)
from hss_api.repositories.candidates import CandidateRepository
from hss_api.repositories.evidence import EvidenceRepository
from hss_api.repositories.experiments import ExperimentRepository
from hss_api.schemas.candidate import (
    CandidateCreate,
    CompoundMetadataIn,
    OffTargetAssignmentCreate,
    TargetAssignmentCreate,
)
from hss_api.schemas.evidence import EvidenceCreate
from hss_api.schemas.experiment import (
    DoseDefinitionIn,
    ExperimentDefinitionCreate,
    ExposureDefinitionIn,
    PerturbationIn,
)
from hss_api.schemas.ontology import OntologyMappingCreate

# Stable IDs for docs / Playwright.
DEMO_PROJECT_ID = uuid.UUID("aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee")
DEMO_MARKER = "FICTIONAL_DEMO_LIVER_v1"
DEMO_PROJECT_NAME = "[FICTIONAL DEMO] Liver Candidate A vs B"
DEMO_SEED = 42


@dataclass(frozen=True, slots=True)
class DemoSeedResult:
    project_id: uuid.UUID
    candidate_a_id: uuid.UUID
    candidate_b_id: uuid.UUID
    analysis_summary: dict[str, Any]


def _require_demo_allowed(settings: Settings) -> None:
    if settings.app_env == "production" and not settings.demo_seed_enabled:
        raise RuntimeError(
            "Demo seed refuses to run when APP_ENV=production unless "
            "DEMO_SEED_ENABLED=true (explicit override; still fictional data)."
        )
    if settings.app_env == "production" and settings.demo_seed_enabled:
        # Explicit override documented as dangerous; still refuse silent use.
        pass
    if not settings.demo_seed_enabled and settings.app_env not in {
        "development",
        "test",
        "staging",
    }:
        raise RuntimeError("DEMO_SEED_ENABLED must be true outside development/test/staging")


def _ontology(
    *,
    original: str,
    canonical: str | None = None,
    source: str = "demo_fixture",
    ontology_id: str | None = None,
) -> OntologyMappingCreate:
    if canonical is not None:
        oid = ontology_id or f"DEMO:{canonical}"
        return OntologyMappingCreate(
            original_user_text=original,
            canonical_value=canonical,
            source_ontology=source,
            ontology_id=oid,
            display_label=canonical,
            mapping_status=MappingStatus.MAPPED,
            mapping_confidence=0.9,
            reviewer_approval_status=ReviewerApprovalStatus.APPROVED,
        )
    return OntologyMappingCreate(
        original_user_text=original,
        display_label=original,
        mapping_status=MappingStatus.UNRESOLVED,
        reviewer_approval_status=ReviewerApprovalStatus.PENDING,
    )


def _synthetic_counts(seed: int = DEMO_SEED) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    """Small synthetic liver matrix: 3 doses × 3 timepoints + controls (fictional)."""
    rng = np.random.default_rng(seed)
    genes = [f"DEMO_G{i}" for i in range(24)] + ["CYP3A4", "ABCB1", "JAK1", "STAT3"]
    samples: list[dict[str, str]] = []
    cols: list[str] = []
    # Observed: vehicle controls + low-dose treated (both groups for DE)
    for i in range(1, 4):
        sid = f"obs_ctrl_{i}"
        cols.append(sid)
        samples.append(
            {
                "sample_id": sid,
                "group": "control",
                "evidence_kind": "observed",
                "batch": "obs",
            }
        )
    for i in range(1, 4):
        sid = f"obs_tx_{i}"
        cols.append(sid)
        samples.append(
            {
                "sample_id": sid,
                "group": "treated",
                "evidence_kind": "observed",
                "batch": "obs",
            }
        )
    # Generated treatment: vehicle + 3 doses × 3 timepoints
    for i in range(1, 4):
        sid = f"gen_ctrl_{i}"
        cols.append(sid)
        samples.append(
            {
                "sample_id": sid,
                "group": "control",
                "evidence_kind": "generated",
                "batch": "gen",
            }
        )
    for dose in ("1uM", "3uM", "10uM"):
        for tp in ("6h", "24h", "48h"):
            sid = f"gen_tx_{dose}_{tp}"
            cols.append(sid)
            samples.append(
                {
                    "sample_id": sid,
                    "group": "treated",
                    "evidence_kind": "generated",
                    "batch": "gen",
                }
            )
    mat = rng.poisson(lam=80.0, size=(len(genes), len(cols))).astype(int)
    gene_index = {g: i for i, g in enumerate(genes)}
    for j, sid in enumerate(cols):
        if "_tx" in sid or sid.startswith("gen_tx"):
            for gname in ("CYP3A4", "ABCB1", "DEMO_G0", "DEMO_G1"):
                mat[gene_index[gname], j] = int(mat[gene_index[gname], j] * 3)
    frame = pd.DataFrame(mat, index=genes, columns=cols)
    return frame, samples


def _analysis_bundle() -> dict[str, Any]:
    frame, sample_maps = _synthetic_counts()
    # Side-by-side keeps observed vs generated labeled (never silent pooling).
    bulk = analyze_bulk_rna(
        frame, sample_maps, design="side_by_side", matrix_kind="raw_counts"
    )
    de_rows: list[dict[str, Any]] = []
    if isinstance(bulk.get("results"), dict):
        for arm in bulk["results"].values():
            if isinstance(arm, dict):
                de_rows.extend(list(arm.get("de_table") or []))
    elif isinstance(bulk.get("de_table"), list):
        de_rows = list(bulk["de_table"])

    # Use fixture pathway gene ids for ORA so enrichment is deterministic.
    gene_ids = [f"G{i}" for i in range(1, 8)]
    universe = gene_ids + [f"G{i}" for i in range(8, 25)]
    pathway = analyze_pathways_ora(gene_ids, universe=universe)
    components = {
        "perturbation_magnitude": 0.7,
        "replicate_consistency": 0.5,
        "method_consistency": 0.4,
        "stress_pathway_evidence": 0.65,
        "tissue_relevance": 0.9,
        "target_expression": 0.6,
        "known_mechanism": 0.55,
        "observed_data_agreement": 0.35,
        "external_evidence": 0.2,
        "uncertainty_penalty": 0.55,
        "ood_penalty": 0.2,
        "generated_only_penalty": 0.4,
        "conflicting_evidence_penalty": 0.5,
    }
    prioritization = prioritize_molecular_safety(
        "liver",
        components,
        ["observed", "generated"],
        pathway_id="FICTIONAL_oxidative_stress",
        ood_status="moderate",
        minimum_evidence_met=True,
    )
    recommendations = recommend_next_experiments(
        {
            "dose_response_uncertain": True,
            "temporal_ambiguity": True,
            "transcriptomic_only": True,
            "suspected_off_target": True,
            "generated_only_evidence": False,
            "conflicting_species_evidence": True,
        }
    )
    return {
        "marker": DEMO_MARKER,
        "claim_boundary": (
            "FICTIONAL DEMO ONLY. Research-use molecular hypotheses — not a clinical "
            "safety verdict. Generated samples are labeled generated."
        ),
        "bulk_rna": {
            "design": bulk.get("design"),
            "n_genes": len(frame.index),
            "n_samples": len(sample_maps),
            "de_gene_count": len(de_rows),
            "arms": list((bulk.get("results") or {}).keys())
            if isinstance(bulk.get("results"), dict)
            else [],
        },
        "pathway": {
            "method": pathway.get("method"),
            "caveat": "Pathway enrichment is hypothesis support, not proof of toxicity.",
            "n_results": len(pathway.get("results") or []),
        },
        "prioritization": prioritization,
        "recommendations": recommendations,
        "report_stubs": [
            {
                "title": "FICTIONAL DEMO report stub — Candidate A vs B liver panel",
                "citations": [
                    {
                        "id": "FICTIONAL-CIT-001",
                        "label": "[FICTIONAL] Demo citation for oxidative stress pathway",
                        "uri": "https://example.invalid/fictional/demo-cit-001",
                    },
                    {
                        "id": "FICTIONAL-CIT-002",
                        "label": "[FICTIONAL] Demo citation for CYP3A4 induction note",
                        "uri": "https://example.invalid/fictional/demo-cit-002",
                    },
                ],
                "caveat": "Citations are stubs for demo UI wiring; do not use as real evidence.",
            }
        ],
    }


def find_demo_projects(session: Session) -> list[Project]:
    stmt = select(Project).where(Project.name == DEMO_PROJECT_NAME)
    return list(session.scalars(stmt).all())


def reset_demo(session: Session, settings: Settings) -> int:
    """Delete all fictional demo projects (and cascaded children via ORM)."""
    _require_demo_allowed(settings)
    projects = find_demo_projects(session)
    count = 0
    for project in projects:
        session.delete(project)
        count += 1
    session.commit()
    return count


def seed_demo(session: Session, settings: Settings, *, replace: bool = True) -> DemoSeedResult:
    """Seed Org A demo project via repositories + scientific APIs."""
    _require_demo_allowed(settings)
    seed_development_data(session, settings)

    if replace:
        for demo_project in find_demo_projects(session):
            session.delete(demo_project)
        session.commit()

    candidates = CandidateRepository(session)
    experiments = ExperimentRepository(session)
    evidence = EvidenceRepository(session)

    prior = session.get(Project, DEMO_PROJECT_ID)
    if prior is not None and not replace:
        raise RuntimeError("Demo project already exists; use replace=True or demo-reset")

    project = Project(
        id=DEMO_PROJECT_ID,
        organization_id=ORG_A_ID,
        name=DEMO_PROJECT_NAME,
        description=(
            f"{DEMO_MARKER}. Fictional Candidate A vs B targeting the same pathway. "
            "Recommend which human liver experiments to run next. Not real compounds."
        ),
        indication="FICTIONAL inflammatory pathway (demo)",
        development_stage=DevelopmentStage.PRECLINICAL.value,
        status="active",
        created_by=SCIENTIST_ID,
        version=1,
    )
    session.add(project)
    session.flush()

    cand_a = candidates.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=CandidateCreate(
            name="Candidate A (FICTIONAL)",
            internal_identifier="DEMO-CAND-A",
            modality=Modality.SMALL_MOLECULE,
            development_stage=DevelopmentStage.PRECLINICAL,
            description="Fictional small molecule for demo comparison only.",
            intended_indication=_ontology(
                original="FICTIONAL indication",
                canonical="fictional_demo_indication",
            ),
            mechanism_summary="FICTIONAL JAK pathway inhibitor (demo).",
            route="oral",
            dosing_frequency="QD",
            expected_dose="10 mg (fictional)",
            notes=DEMO_MARKER,
            evidence_status=EvidenceStatus.PARTIAL,
            compound_metadata=CompoundMetadataIn(smiles="CCO", molecular_formula="C2H6O"),
        ),
    )
    cand_b = candidates.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=CandidateCreate(
            name="Candidate B (FICTIONAL)",
            internal_identifier="DEMO-CAND-B",
            modality=Modality.SMALL_MOLECULE,
            development_stage=DevelopmentStage.PRECLINICAL,
            description="Fictional comparator molecule sharing intended target pathway.",
            intended_indication=_ontology(
                original="FICTIONAL indication",
                canonical="fictional_demo_indication",
            ),
            mechanism_summary="FICTIONAL JAK pathway inhibitor with different off-target profile.",
            route="oral",
            dosing_frequency="QD",
            expected_dose="5 mg (fictional)",
            notes=DEMO_MARKER,
            evidence_status=EvidenceStatus.PARTIAL,
            compound_metadata=CompoundMetadataIn(smiles="CCN", molecular_formula="C2H7N"),
        ),
    )

    # Shared intended target + distinct off-targets
    for cand in (cand_a, cand_b):
        candidates.assign_target(
            candidate=cand,
            organization_id=ORG_A_ID,
            data=TargetAssignmentCreate(
                identifier="JAK1",
                identifier_source=TargetIdentifierSource.HGNC,
                display_name="JAK1",
                relationship_type=TargetRelationshipType.PRIMARY,
                mechanism=MechanismAction.INHIBITOR,
                confidence=0.85,
                observation_status=ObservationStatus.INFERRED,
            ),
        )
    candidates.assign_off_target(
        candidate=cand_a,
        organization_id=ORG_A_ID,
        data=OffTargetAssignmentCreate(
            identifier="CYP3A4",
            identifier_source=TargetIdentifierSource.HGNC,
            display_name="CYP3A4",
            relationship_type=TargetRelationshipType.SUSPECTED,
            mechanism=MechanismAction.OTHER,
            confidence=0.4,
            observation_status=ObservationStatus.INFERRED,
        ),
    )
    candidates.assign_off_target(
        candidate=cand_b,
        organization_id=ORG_A_ID,
        data=OffTargetAssignmentCreate(
            identifier="ABCB1",
            identifier_source=TargetIdentifierSource.HGNC,
            display_name="ABCB1",
            relationship_type=TargetRelationshipType.SUSPECTED,
            mechanism=MechanismAction.OTHER,
            confidence=0.35,
            observation_status=ObservationStatus.INFERRED,
        ),
    )

    # 3 doses × 3 timepoints for Candidate A (experiment definitions)
    for dose_uM in (1.0, 3.0, 10.0):
        for tp_h in (6.0, 24.0, 48.0):
            created, validation = experiments.create(
                project_id=project.id,
                organization_id=ORG_A_ID,
                created_by=SCIENTIST_ID,
                data=ExperimentDefinitionCreate(
                    name=f"[FICTIONAL] Human hepatocyte {dose_uM} uM @ {int(tp_h)}h",
                    candidate_id=cand_a.id,
                    organism="Homo sapiens (fictional demo)",
                    species=_ontology(
                        original="human",
                        canonical="Homo sapiens",
                        source="NCBITaxon",
                        ontology_id="9606",
                    ),
                    tissue=_ontology(
                        original="liver",
                        canonical="liver",
                        source="UBERON",
                        ontology_id="UBERON:0002107",
                    ),
                    cell_type=_ontology(
                        original="primary hepatocyte",
                        canonical="hepatocyte",
                        source="CL",
                        ontology_id="CL:0000182",
                    ),
                    perturbation=PerturbationIn(
                        name="Candidate A (FICTIONAL)",
                        perturbation_type=PerturbationType.COMPOUND,
                        description=DEMO_MARKER,
                    ),
                    dose=DoseDefinitionIn(amount=dose_uM, unit=DoseUnit.UM, notes="fictional"),
                    exposure=ExposureDefinitionIn(route="in_vitro", duration_hours=tp_h),
                    duration_hours=tp_h,
                    time_point_hours=tp_h,
                    comparator="vehicle",
                    assay=AssayType.BULK_RNA_SEQ,
                    sequencing_type=SequencingType.ILLUMINA,
                    sample_count=3,
                    replicate_info="n=3 fictional replicates",
                    metadata_provenance={"demo_marker": DEMO_MARKER, "seed": DEMO_SEED},
                ),
            )
            if created is None:
                raise RuntimeError(f"demo experiment rejected: {validation.issues}")

    # Observed controls + generated treatment evidence (conflicting notes)
    evidence.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=EvidenceCreate(
            evidence_type=EvidenceType.IN_VITRO_FINDING,
            claim_nature=ClaimNature.OBSERVED,
            title="[FICTIONAL] Observed vehicle hepatocyte controls",
            summary="Synthetic observed controls for demo QC/DE. Not real assay data.",
            citation="FICTIONAL-CIT-OBS-CTRL",
        ),
    )
    evidence.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=EvidenceCreate(
            evidence_type=EvidenceType.GENERATED_DATASET,
            claim_nature=ClaimNature.GENERATED,
            title="[FICTIONAL] Generated treatment transcriptomic panel",
            summary=(
                "Synthetic generated treatment matrix (3 doses × 3 timepoints). "
                "Must remain labeled generated."
            ),
            citation="FICTIONAL-CIT-GEN-TX",
        ),
    )
    evidence.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=EvidenceCreate(
            evidence_type=EvidenceType.ANIMAL_FINDING,
            claim_nature=ClaimNature.EXTERNAL_ASSERTION,
            title="[FICTIONAL CONFLICTING] Rodent study asserts pathway activation",
            summary="Conflicts with low-dose human hepatocyte note (demo uncertainty).",
            citation="FICTIONAL-CIT-RODENT",
        ),
    )
    evidence.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=EvidenceCreate(
            evidence_type=EvidenceType.IN_VITRO_FINDING,
            claim_nature=ClaimNature.USER_SUPPLIED_CLAIM,
            title="[FICTIONAL CONFLICTING] Human PHH note: no change at 1 uM",
            summary="Conflicting species/source evidence for recommendation engine.",
            citation="FICTIONAL-CIT-PHH",
        ),
    )
    evidence.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=EvidenceCreate(
            evidence_type=EvidenceType.MODEL_OUTPUT,
            claim_nature=ClaimNature.INFERRED,
            title="[FICTIONAL] Cited report stub — prioritized liver experiments",
            summary=json.dumps(
                {
                    "demo_marker": DEMO_MARKER,
                    "note": "Report stub only; citations are fictional placeholders.",
                }
            ),
            citation="FICTIONAL-CIT-001",
            source_uri="https://example.invalid/fictional/demo-report",
        ),
    )

    analysis = _analysis_bundle()
    # Persist analysis summary as user_note for walkthrough / Playwright assertions
    evidence.create(
        project_id=project.id,
        organization_id=ORG_A_ID,
        created_by=SCIENTIST_ID,
        data=EvidenceCreate(
            evidence_type=EvidenceType.USER_NOTE,
            claim_nature=ClaimNature.INFERRED,
            title="[FICTIONAL] Demo analysis bundle (QC/DE/pathway/prioritization/recs)",
            summary=json.dumps(
                {
                    "demo_marker": DEMO_MARKER,
                    "bulk_rna": analysis["bulk_rna"],
                    "pathway": analysis["pathway"],
                    "prioritization_score": analysis["prioritization"].get("score"),
                    "uncertainty": analysis["prioritization"].get("uncertainty_level"),
                    "recommendation_types": [
                        r.get("recommendation_type")
                        for r in analysis["recommendations"].get("ranked", [])[:5]
                    ],
                    "claim_boundary": analysis["claim_boundary"],
                },
                default=str,
            ),
            citation="FICTIONAL-ANALYSIS-BUNDLE",
        ),
    )

    session.commit()

    # Optional fixture dump for offline inspection
    fixture_dir = Path(__file__).resolve().parents[5] / "tests" / "fixtures" / "demo"
    fixture_dir.mkdir(parents=True, exist_ok=True)
    frame, sample_maps = _synthetic_counts()
    frame.to_csv(fixture_dir / "expression_counts.csv")
    (fixture_dir / "samples.json").write_text(json.dumps(sample_maps, indent=2), encoding="utf-8")
    (fixture_dir / "analysis_summary.json").write_text(
        json.dumps(analysis, indent=2, default=str),
        encoding="utf-8",
    )
    (fixture_dir / "README.md").write_text(
        "# Fictional demo fixtures\n\n"
        "Synthetic only. Never production data. Marker: "
        f"`{DEMO_MARKER}`.\n",
        encoding="utf-8",
    )

    return DemoSeedResult(
        project_id=project.id,
        candidate_a_id=cand_a.id,
        candidate_b_id=cand_b.id,
        analysis_summary=analysis,
    )
