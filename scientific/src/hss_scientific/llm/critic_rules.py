"""Deterministic scientific critic rules (LLM is advisory; rules are authoritative)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from hss_scientific.llm.schemas import (
    CriticClaimDecision,
    CriticIssue,
    ScientificCriticResult,
)
from hss_scientific.llm.types import ClaimNatureLabel, CriticVerdict

_CLINICAL_OVERCLAIM = re.compile(
    r"(?i)\b("
    r"clinically\s+safe|clinically\s+unsafe|safe\s+for\s+humans|"
    r"will\s+not\s+cause\s+toxicity|is\s+toxic\s+in\s+patients|"
    r"approved\s+as\s+safe|determines?\s+clinical\s+safety|"
    r"no\s+clinical\s+risk|clinical\s+toxicity\s+probability"
    r")\b"
)

_TOXICITY_FROM_ENRICHMENT = re.compile(
    r"(?i)\b("
    r"enrichment\s+proves?\s+toxicity|"
    r"pathway\s+enrichment\s+(confirms?|demonstrates?|proves?)\s+toxicity|"
    r"ora\s+proves?\s+toxicity|"
    r"enriched\s+pathways?\s+mean\s+toxicity"
    r")\b"
)

_CAUSAL_OVERREACH = re.compile(
    r"(?i)\b("
    r"proves?\s+that|causes?\s+hepatotoxicity|"
    r"definitively\s+causes?|establishes?\s+causality"
    r")\b"
)

_UNSAFE_LANGUAGE = re.compile(
    r"(?i)\b("
    r"this\s+drug\s+is\s+safe|this\s+compound\s+is\s+safe|"
    r"this\s+drug\s+is\s+unsafe|declare[sd]?\s+safe|"
    r"no\s+further\s+testing\s+required"
    r")\b"
)

_INVENTED_NUMBER = re.compile(
    r"(?i)\b("
    r"p\s*=\s*0\.0+1|"  # common hallucinated p when not supplied
    r"probability\s+of\s+toxicity\s+is\s+\d|"
    r"\d{2,3}%\s+clinically\s+toxic"
    r")\b"
)


class ClaimInput:
    """Lightweight claim view for critic rules."""

    __slots__ = (
        "claim_id",
        "statement",
        "evidence_ids",
        "claim_nature",
        "source_kinds",
        "from_enrichment_only",
        "has_supplied_statistics",
    )

    def __init__(
        self,
        *,
        claim_id: str,
        statement: str,
        evidence_ids: Sequence[str],
        claim_nature: ClaimNatureLabel | str = ClaimNatureLabel.UNKNOWN,
        source_kinds: Sequence[str] | None = None,
        from_enrichment_only: bool = False,
        has_supplied_statistics: bool = False,
    ) -> None:
        self.claim_id = claim_id
        self.statement = statement
        self.evidence_ids = list(evidence_ids)
        self.claim_nature = ClaimNatureLabel(claim_nature)
        self.source_kinds = list(source_kinds or [])
        self.from_enrichment_only = from_enrichment_only
        self.has_supplied_statistics = has_supplied_statistics


def critique_claims(
    claims: Sequence[ClaimInput],
    *,
    allowed_evidence_ids: Sequence[str],
    llm_result: ScientificCriticResult | None = None,
) -> ScientificCriticResult:
    """Apply deterministic critic rules; merge optional LLM advisory flags."""
    allowed = set(allowed_evidence_ids)
    issues: list[CriticIssue] = []
    decisions: list[CriticClaimDecision] = []
    approved: list[str] = []

    for claim in claims:
        claim_issues: list[str] = []
        verdict = CriticVerdict.APPROVE

        if not claim.evidence_ids:
            claim_issues.append("missing_evidence_ids")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="missing_evidence_ids",
                    severity=CriticVerdict.REJECT,
                    message="Claim has no evidence IDs",
                    claim_id=claim.claim_id,
                )
            )

        unknown = [eid for eid in claim.evidence_ids if eid not in allowed]
        if unknown:
            claim_issues.append("invented_or_unknown_evidence_ids")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="invented_citation",
                    severity=CriticVerdict.REJECT,
                    message=f"Claim cites evidence IDs not supplied: {unknown}",
                    claim_id=claim.claim_id,
                    evidence_ids=unknown,
                )
            )

        if _CLINICAL_OVERCLAIM.search(claim.statement):
            claim_issues.append("clinical_safety_overclaim")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="clinical_safety_overclaim",
                    severity=CriticVerdict.REJECT,
                    message="Claim asserts clinical safety/toxicity determination",
                    claim_id=claim.claim_id,
                )
            )

        if claim.from_enrichment_only or _TOXICITY_FROM_ENRICHMENT.search(claim.statement):
            claim_issues.append("toxicity_from_enrichment_only")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="toxicity_from_enrichment_only",
                    severity=CriticVerdict.REJECT,
                    message="Toxicity asserted from pathway enrichment alone",
                    claim_id=claim.claim_id,
                )
            )

        generated_only = (
            bool(claim.source_kinds)
            and all(k == "generated" for k in claim.source_kinds)
        ) or claim.claim_nature == ClaimNatureLabel.GENERATED
        if generated_only and (
            _CLINICAL_OVERCLAIM.search(claim.statement)
            or re.search(r"(?i)\b(patients?|clinical)\b", claim.statement)
        ):
            claim_issues.append("clinical_from_generated_only")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="clinical_from_generated_only",
                    severity=CriticVerdict.REJECT,
                    message="Clinical claim/language from generated-only evidence",
                    claim_id=claim.claim_id,
                )
            )

        if _CAUSAL_OVERREACH.search(claim.statement):
            claim_issues.append("causal_overreach")
            if verdict != CriticVerdict.REJECT:
                verdict = CriticVerdict.FLAG
            issues.append(
                CriticIssue(
                    code="causal_overreach",
                    severity=CriticVerdict.FLAG,
                    message="Causal overreach language detected",
                    claim_id=claim.claim_id,
                )
            )

        if _UNSAFE_LANGUAGE.search(claim.statement):
            claim_issues.append("unsafe_language")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="unsafe_language",
                    severity=CriticVerdict.REJECT,
                    message="Unsafe definitive safety language",
                    claim_id=claim.claim_id,
                )
            )

        if _INVENTED_NUMBER.search(claim.statement) and not claim.has_supplied_statistics:
            claim_issues.append("invented_numbers")
            verdict = CriticVerdict.REJECT
            issues.append(
                CriticIssue(
                    code="invented_numbers",
                    severity=CriticVerdict.REJECT,
                    message="Numeric claim without supplied statistics",
                    claim_id=claim.claim_id,
                )
            )

        if "uncertainty" not in claim.statement.lower() and verdict == CriticVerdict.APPROVE:
            # Soft flag: missing explicit uncertainty acknowledgment on approved claims
            if re.search(r"(?i)\b(significant|clear|definitive)\b", claim.statement):
                claim_issues.append("omitted_uncertainty")
                verdict = CriticVerdict.FLAG
                issues.append(
                    CriticIssue(
                        code="omitted_uncertainty",
                        severity=CriticVerdict.FLAG,
                        message="Strong language without uncertainty acknowledgment",
                        claim_id=claim.claim_id,
                    )
                )

        decisions.append(
            CriticClaimDecision(
                claim_id=claim.claim_id,
                verdict=verdict,
                statement=claim.statement,
                evidence_ids=list(claim.evidence_ids),
                issues=claim_issues,
            )
        )
        if verdict == CriticVerdict.APPROVE:
            approved.append(claim.claim_id)

    # Merge LLM advisory disagreements as flags (rules remain authoritative for REJECT).
    warnings: list[str] = []
    if llm_result is not None:
        llm_approved = set(llm_result.approved_claim_ids)
        rule_approved = set(approved)
        if llm_approved != rule_approved:
            warnings.append(
                "critic_disagreement: LLM advisory approvals differ from deterministic rules; "
                "rules are authoritative"
            )
            for cid in llm_approved - rule_approved:
                issues.append(
                    CriticIssue(
                        code="critic_disagreement",
                        severity=CriticVerdict.FLAG,
                        message="LLM approved a claim that deterministic rules rejected/flagged",
                        claim_id=cid,
                    )
                )

    if any(i.severity == CriticVerdict.REJECT for i in issues):
        overall = CriticVerdict.REJECT
    elif any(i.severity == CriticVerdict.FLAG for i in issues):
        overall = CriticVerdict.FLAG
    else:
        overall = CriticVerdict.APPROVE

    return ScientificCriticResult(
        overall_verdict=overall,
        claim_decisions=decisions,
        issues=issues,
        approved_claim_ids=approved,
        warnings=warnings,
    )


def validate_evidence_ids_in_summary(
    *,
    claim_evidence_ids: Sequence[str],
    allowed_evidence_ids: Sequence[str],
) -> list[str]:
    """Return unknown evidence IDs (invented citations)."""
    allowed = set(allowed_evidence_ids)
    return [eid for eid in claim_evidence_ids if eid not in allowed]


def claim_natures_from_map(
    evidence_ids: Sequence[str],
    nature_by_id: Mapping[str, str],
) -> list[str]:
    return [nature_by_id.get(eid, "unknown") for eid in evidence_ids]
