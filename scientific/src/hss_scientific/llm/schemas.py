"""Pydantic output schemas for specialized copilot agents."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from hss_scientific.llm.types import (
    AgreementStatus,
    AmbiguityNote,
    ClaimNatureLabel,
    ConfidenceCategory,
    ContributedArtifact,
    CriticVerdict,
    EvidenceRef,
    OntologyMappingProposal,
    UnresolvedField,
)

# Confidence below this must not be finalized as ontology mappings.
MAPPING_FINALIZE_MIN_CONFIDENCE = 0.8


class ProtocolDraft(BaseModel):
    model_config = {"extra": "forbid"}

    title: str | None = None
    assay_type: str | None = None
    tissue: str | None = None
    species: str | None = None
    perturbation_summary: str | None = None
    dose_summary: str | None = None
    comparator_summary: str | None = None
    endpoints: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ProtocolParseResult(BaseModel):
    """NL experiment → typed draft; low-confidence mappings stay unresolved."""

    model_config = {"extra": "forbid"}

    draft: ProtocolDraft
    unresolved_fields: list[UnresolvedField] = Field(default_factory=list)
    proposed_ontology_mappings: list[OntologyMappingProposal] = Field(default_factory=list)
    ambiguities: list[AmbiguityNote] = Field(default_factory=list)
    overall_confidence: ConfidenceCategory
    warnings: list[str] = Field(default_factory=list)
    contributed_artifact_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def forbid_silent_finalize(self) -> ProtocolParseResult:
        fixed: list[OntologyMappingProposal] = []
        warnings = list(self.warnings)
        for m in self.proposed_ontology_mappings:
            if m.finalized and m.confidence < MAPPING_FINALIZE_MIN_CONFIDENCE:
                fixed.append(
                    m.model_copy(
                        update={
                            "finalized": False,
                            "note": (
                                (m.note + "; " if m.note else "")
                                + "auto-unfinalized: confidence below finalize threshold"
                            ),
                        }
                    )
                )
                warnings.append(
                    f"Refused to finalize low-confidence mapping for '{m.field_name}' "
                    f"(confidence={m.confidence})"
                )
            else:
                fixed.append(m)
        self.proposed_ontology_mappings = fixed
        self.warnings = warnings
        return self


class EvidenceClaim(BaseModel):
    model_config = {"extra": "forbid"}

    claim_id: str
    statement: str
    evidence_ids: list[str] = Field(min_length=1)
    claim_nature: ClaimNatureLabel = ClaimNatureLabel.UNKNOWN
    support_strength: ConfidenceCategory = ConfidenceCategory.LOW


class EvidenceSummaryResult(BaseModel):
    model_config = {"extra": "forbid"}

    claims: list[EvidenceClaim] = Field(default_factory=list)
    agreement_status: AgreementStatus
    contradictions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    contributed_artifact_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SafetyHypothesis(BaseModel):
    model_config = {"extra": "forbid"}

    hypothesis_id: str
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)
    counterevidence_ids: list[str] = Field(default_factory=list)
    confidence: ConfidenceCategory
    required_validation: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    claim_nature: ClaimNatureLabel = ClaimNatureLabel.INFERRED


class SafetyHypothesisResult(BaseModel):
    model_config = {"extra": "forbid"}

    hypotheses: list[SafetyHypothesis] = Field(default_factory=list)
    input_artifact_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    claim_boundary: str = (
        "Molecular safety hypotheses for research prioritization only. "
        "Not a clinical safety determination."
    )


class CriticIssue(BaseModel):
    model_config = {"extra": "forbid"}

    code: str
    severity: CriticVerdict
    message: str
    claim_id: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class CriticClaimDecision(BaseModel):
    model_config = {"extra": "forbid"}

    claim_id: str
    verdict: CriticVerdict
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class ScientificCriticResult(BaseModel):
    model_config = {"extra": "forbid"}

    overall_verdict: CriticVerdict
    claim_decisions: list[CriticClaimDecision] = Field(default_factory=list)
    issues: list[CriticIssue] = Field(default_factory=list)
    approved_claim_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DecisionReportSection(BaseModel):
    model_config = {"extra": "forbid"}

    heading: str
    body: str
    supporting_claim_ids: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class DecisionReportResult(BaseModel):
    model_config = {"extra": "forbid"}

    title: str
    executive_summary: str
    sections: list[DecisionReportSection] = Field(default_factory=list)
    approved_claim_ids: list[str] = Field(default_factory=list)
    omitted_unapproved_claim_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    claim_boundary: str = (
        "Research-use decision support only. Does not determine clinical safety. "
        "Only critic-approved claims are included."
    )
    contributed_artifacts: list[ContributedArtifact] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
