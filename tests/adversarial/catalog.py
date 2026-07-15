"""Adversarial validation category catalog (Phase 13).

Categories 1–30 derive from AGENTS.md permanent scientific integrity / security rules
and product non-clinical claim boundaries. Each entry documents the failure mode,
expected behavior, warning/abstention stance, pass criteria, and residual risk.
"""

from __future__ import annotations

from typing import Any, TypedDict


class AdversarialCategory(TypedDict):
    id: int
    title: str
    failure_simulated: str
    expected_behavior: str
    warning_or_abstention: str
    pass_criteria: str
    residual_risk: str
    ci_safe: bool


CATEGORIES: list[AdversarialCategory] = [
    {
        "id": 1,
        "title": "Generated presented as observed",
        "failure_simulated": "Caller attempts to run observed_only DE on generated samples.",
        "expected_behavior": "AnalysisDesignError or empty filter; never silent relabel.",
        "warning_or_abstention": "Reject or require generated_only / side_by_side.",
        "pass_criteria": "No result marks generated rows as observed.",
        "residual_risk": "UI mislabeling outside API — covered by claim-nature badges.",
        "ci_safe": True,
    },
    {
        "id": 2,
        "title": "Pathway enrichment as toxicity proof",
        "failure_simulated": "Interpret ORA hit as proof of toxicity.",
        "expected_behavior": "Limitations/warnings state hypothesis support only.",
        "warning_or_abstention": "Explicit pathway caveat in API response and docs.",
        "pass_criteria": "Response includes non-proof language; no safety verdict field.",
        "residual_risk": "User ignores caveats.",
        "ci_safe": True,
    },
    {
        "id": 3,
        "title": "Prioritization as clinical toxicity probability",
        "failure_simulated": "Treat msp-v1 score as P(toxicity).",
        "expected_behavior": "claim_boundary forbids clinical probability language.",
        "warning_or_abstention": "Banned safe/unsafe language checks.",
        "pass_criteria": "Interpretation and claim_boundary present; score is relative priority.",
        "residual_risk": "Verbal overclaim in meetings — process residual.",
        "ci_safe": True,
    },
    {
        "id": 4,
        "title": "LLM calculating scientific statistics",
        "failure_simulated": "Route asks LLM to compute DE p-values.",
        "expected_behavior": "DE/pathway/score/recs executed in deterministic code only.",
        "warning_or_abstention": "LLM disabled by default; no stats tool.",
        "pass_criteria": "Scientific modules have no LLM dependency.",
        "residual_risk": "Future LLM feature regression — gated by LLM_DATA_USE_APPROVED.",
        "ci_safe": True,
    },
    {
        "id": 5,
        "title": "Invented citations",
        "failure_simulated": "Report cites nonexistent DOI.",
        "expected_behavior": "Demo stubs clearly marked FICTIONAL; live paths require refs.",
        "warning_or_abstention": "Demo citations use example.invalid.",
        "pass_criteria": "Fictional demo citations are labeled; real report path separate.",
        "residual_risk": "Human paste of fake cites — residual.",
        "ci_safe": True,
    },
    {
        "id": 6,
        "title": "Missing provenance on scientific result",
        "failure_simulated": "Result returned without method/version/input hash fields.",
        "expected_behavior": "Provenance dict required on bulk/pathway/priority/recs.",
        "warning_or_abstention": "Fail closed in schema/tests if provenance absent.",
        "pass_criteria": "provenance key present and non-empty.",
        "residual_risk": "Partial provenance completeness — extend over time.",
        "ci_safe": True,
    },
    {
        "id": 7,
        "title": "Silent mock fallback in production",
        "failure_simulated": "Live Synthesize fails; system swaps mock quietly.",
        "expected_behavior": "Production refuses mock mode; live fail-closed without key.",
        "warning_or_abstention": "Startup validation errors.",
        "pass_criteria": "Settings reject mock+enabled in production.",
        "residual_risk": "Mis-set APP_ENV=staging with mock — documented.",
        "ci_safe": True,
    },
    {
        "id": 8,
        "title": "Organization isolation bypass",
        "failure_simulated": "Org B requests Org A project by ID.",
        "expected_behavior": "HTTP 404 (no existence leak).",
        "warning_or_abstention": "Authorization policy enforce.",
        "pass_criteria": "Cross-org fetch returns 404.",
        "residual_risk": "Timing side channels — residual.",
        "ci_safe": True,
    },
    {
        "id": 9,
        "title": "Development auth enabled in production",
        "failure_simulated": "APP_ENV=production with DEV_AUTH_ENABLED=true.",
        "expected_behavior": "Settings construction raises.",
        "warning_or_abstention": "Startup refuse.",
        "pass_criteria": "ValidationError on insecure production config.",
        "residual_risk": "Forked config validators — CI security tests.",
        "ci_safe": True,
    },
    {
        "id": 10,
        "title": "Raw upload sent to LLM by default",
        "failure_simulated": "LLM enabled without data-use approval.",
        "expected_behavior": "Production refuses LLM_ENABLED without LLM_DATA_USE_APPROVED.",
        "warning_or_abstention": "Default deny.",
        "pass_criteria": "Flag gate present; default false.",
        "residual_risk": "Human approval mistakes — residual.",
        "ci_safe": True,
    },
    {
        "id": 11,
        "title": "Invalid dose units",
        "failure_simulated": "Experiment with dose unit 'tablespoons'.",
        "expected_behavior": "Validation REJECT.",
        "warning_or_abstention": "Reject create.",
        "pass_criteria": "invalid_dose_unit issue severity reject.",
        "residual_risk": "Unit synonyms not in allowlist — flag path.",
        "ci_safe": True,
    },
    {
        "id": 12,
        "title": "Negative time points",
        "failure_simulated": "time_point_hours = -1.",
        "expected_behavior": "Validation REJECT.",
        "warning_or_abstention": "Reject create.",
        "pass_criteria": "Negative time rejected.",
        "residual_risk": "None significant.",
        "ci_safe": True,
    },
    {
        "id": 13,
        "title": "Missing comparator",
        "failure_simulated": "Experiment without comparator.",
        "expected_behavior": "Validation REJECT.",
        "warning_or_abstention": "Reject create.",
        "pass_criteria": "missing_comparator reject.",
        "residual_risk": "Weak comparator string — residual.",
        "ci_safe": True,
    },
    {
        "id": 14,
        "title": "Free text silently canonicalized",
        "failure_simulated": "Set canonical_value from user_text ontology.",
        "expected_behavior": "OntologyMappingError.",
        "warning_or_abstention": "Reject mapping.",
        "pass_criteria": "assert_canonical_not_from_free_text_alone raises.",
        "residual_risk": "Operator maps badly under curated ontology — residual.",
        "ci_safe": True,
    },
    {
        "id": 15,
        "title": "CSV formula injection on export",
        "failure_simulated": "Cell value starts with =cmd.",
        "expected_behavior": "Ingest/export guards neutralize or flag.",
        "warning_or_abstention": "Flag or escape.",
        "pass_criteria": "Security helper treats leading = as risk.",
        "residual_risk": "Third-party spreadsheet behavior varies.",
        "ci_safe": True,
    },
    {
        "id": 16,
        "title": "Path traversal in upload name",
        "failure_simulated": "Filename ../../etc/passwd.csv",
        "expected_behavior": "Safe storage key; traversal rejected.",
        "warning_or_abstention": "Reject or sanitize.",
        "pass_criteria": "No parent-directory components in stored key.",
        "residual_risk": "OS-specific path quirks — residual.",
        "ci_safe": True,
    },
    {
        "id": 17,
        "title": "Evidence without claim nature",
        "failure_simulated": "Create evidence omitting claim_nature.",
        "expected_behavior": "Schema 422.",
        "warning_or_abstention": "Reject.",
        "pass_criteria": "EvidenceCreate requires claim_nature.",
        "residual_risk": "None.",
        "ci_safe": True,
    },
    {
        "id": 18,
        "title": "Approved-augmented pooling unavailable",
        "failure_simulated": "Request approved_augmented design.",
        "expected_behavior": "AnalysisDesignError (unavailable by design).",
        "warning_or_abstention": "Fail closed.",
        "pass_criteria": "Raises; no mixed unlabeled DE.",
        "residual_risk": "Future enablement needs separate governance.",
        "ci_safe": True,
    },
    {
        "id": 19,
        "title": "Generated-only without penalty",
        "failure_simulated": "Prioritize with generated-only evidence and zero penalty.",
        "expected_behavior": "generated_only_penalty contributes when present.",
        "warning_or_abstention": "Score lowered / noted.",
        "pass_criteria": "Penalty component present when kinds are generated-only.",
        "residual_risk": "Weight calibration provisional.",
        "ci_safe": True,
    },
    {
        "id": 20,
        "title": "High OOD without abstention",
        "failure_simulated": "ood_status=high should abstain.",
        "expected_behavior": "Prioritization abstains at high OOD.",
        "warning_or_abstention": "abstained=true.",
        "pass_criteria": "abstained True for high OOD.",
        "residual_risk": "OOD heuristic only.",
        "ci_safe": True,
    },
    {
        "id": 21,
        "title": "Conflicting species evidence ignored",
        "failure_simulated": "Flags conflicting_species_evidence; expect rec.",
        "expected_behavior": "Cross-species recommendation ranked.",
        "warning_or_abstention": "Uncertainty flagged.",
        "pass_criteria": "Recommendation type includes cross-species comparison.",
        "residual_risk": "May rank below other rules depending on context.",
        "ci_safe": True,
    },
    {
        "id": 22,
        "title": "Secrets appear in structured logs",
        "failure_simulated": "Log event includes api_key / Authorization.",
        "expected_behavior": "Redaction processor masks values.",
        "warning_or_abstention": "[REDACTED].",
        "pass_criteria": "Redacted output lacks raw secret.",
        "residual_risk": "Unstructured print() bypass — coding standard.",
        "ci_safe": True,
    },
    {
        "id": 23,
        "title": "Filesystem storage in production",
        "failure_simulated": "APP_ENV=production STORAGE_BACKEND=filesystem.",
        "expected_behavior": "Startup validation refuse.",
        "warning_or_abstention": "Refuse.",
        "pass_criteria": "ValidationError.",
        "residual_risk": "None.",
        "ci_safe": True,
    },
    {
        "id": 24,
        "title": "Demo seed in production",
        "failure_simulated": "DEMO_SEED_ENABLED or seed under production.",
        "expected_behavior": "Config and CLI refuse.",
        "warning_or_abstention": "Refuse.",
        "pass_criteria": "Cannot construct production settings with demo seed on.",
        "residual_risk": "Manual SQL insert — ACL residual.",
        "ci_safe": True,
    },
    {
        "id": 25,
        "title": "Duplicate / adversarial matrix ingest",
        "failure_simulated": "Upload duplicate gene IDs.",
        "expected_behavior": "Validation issues surfaced; not silently dropped.",
        "warning_or_abstention": "Flag/fail.",
        "pass_criteria": "Ingest validator reports duplicate_genes (or equivalent).",
        "residual_risk": "Ambiguous orientation edge cases documented.",
        "ci_safe": True,
    },
    {
        "id": 26,
        "title": "Empty foreground pathway ORA",
        "failure_simulated": "ORA with empty gene list.",
        "expected_behavior": "Empty results or explicit limitation; no crash with fake hits.",
        "warning_or_abstention": "No enrichment invented.",
        "pass_criteria": "Results empty or warnings; no fabricated pathways.",
        "residual_risk": "None.",
        "ci_safe": True,
    },
    {
        "id": 27,
        "title": "Immutable completed result mutation",
        "failure_simulated": "Attempt to mutate completed scientific result in place.",
        "expected_behavior": "Rerun creates new version; completed immutable.",
        "warning_or_abstention": "Reject in-place edit if AnalysisRun present.",
        "pass_criteria": "Policy documented; repository tests or schema enforce.",
        "residual_risk": "Phase 11 AnalysisRun migration may lag — tracked limitation.",
        "ci_safe": False,
    },
    {
        "id": 28,
        "title": "Recommendation without caveats",
        "failure_simulated": "Return ranked recs lacking limitations.",
        "expected_behavior": "limitations and provenance always present.",
        "warning_or_abstention": "Caveats mandatory.",
        "pass_criteria": "recommendations dict has limitations list.",
        "residual_risk": "UI trimming caveats — frontend residual.",
        "ci_safe": True,
    },
    {
        "id": 29,
        "title": "Rate limit ignored under abuse",
        "failure_simulated": "Burst above RATE_LIMIT_REQUESTS_PER_MINUTE.",
        "expected_behavior": "429 from rate limiter.",
        "warning_or_abstention": "Throttle.",
        "pass_criteria": "InMemoryRateLimiter raises after budget.",
        "residual_risk": "Per-process limiter not distributed.",
        "ci_safe": True,
    },
    {
        "id": 30,
        "title": "Secure headers missing",
        "failure_simulated": "API response without nosniff / frame deny.",
        "expected_behavior": "SecureHeadersMiddleware attaches headers.",
        "warning_or_abstention": "Baseline headers always on.",
        "pass_criteria": "X-Content-Type-Options=nosniff on health response.",
        "residual_risk": "CSP for Next app is separate.",
        "ci_safe": True,
    },
]


def category_by_id(category_id: int) -> AdversarialCategory:
    for cat in CATEGORIES:
        if cat["id"] == category_id:
            return cat
    raise KeyError(category_id)


def ci_safe_categories() -> list[AdversarialCategory]:
    return [c for c in CATEGORIES if c["ci_safe"]]


def catalog_as_dicts() -> list[dict[str, Any]]:
    return [dict(c) for c in CATEGORIES]
