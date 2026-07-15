"""Versioned prompt modules for specialized scientific copilot agents.

Prompts are minimized and specialized. There is no unrestricted general chat prompt.
"""

from __future__ import annotations

from dataclasses import dataclass

# Prompt versions — bump when template text changes; golden tests lock these.
PROMPT_VERSION_PROTOCOL_PARSER = "protocol_parser@v1"
PROMPT_VERSION_EVIDENCE_SUMMARIZER = "evidence_summarizer@v1"
PROMPT_VERSION_SAFETY_HYPOTHESIS = "safety_hypothesis_generator@v1"
PROMPT_VERSION_SCIENTIFIC_CRITIC = "scientific_critic@v1"
PROMPT_VERSION_DECISION_REPORT = "decision_report_writer@v1"

GOLDEN_PROMPT_VERSIONS: dict[str, str] = {
    "protocol_parser": PROMPT_VERSION_PROTOCOL_PARSER,
    "evidence_summarizer": PROMPT_VERSION_EVIDENCE_SUMMARIZER,
    "safety_hypothesis_generator": PROMPT_VERSION_SAFETY_HYPOTHESIS,
    "scientific_critic": PROMPT_VERSION_SCIENTIFIC_CRITIC,
    "decision_report_writer": PROMPT_VERSION_DECISION_REPORT,
}


@dataclass(frozen=True, slots=True)
class PromptModule:
    agent_name: str
    version: str
    system: str
    user_template: str

    def render_user(self, **kwargs: str) -> str:
        return self.user_template.format(**kwargs)


PROTOCOL_PARSER = PromptModule(
    agent_name="protocol_parser",
    version=PROMPT_VERSION_PROTOCOL_PARSER,
    system=(
        "You are a protocol parser for translational toxicology research planning. "
        "Convert natural-language experiment descriptions into a typed draft schema. "
        "Do not invent numeric results. Do not calculate statistics. "
        "Mark ambiguities and unresolved fields. "
        "Propose ontology mappings with confidence; never finalize mappings with "
        "confidence below 0.8. Output JSON matching the provided schema only."
    ),
    user_template=(
        "Parse this experiment description into a typed draft.\n"
        "artifact_ids={artifact_ids}\n"
        "description:\n{description}"
    ),
)

EVIDENCE_SUMMARIZER = PromptModule(
    agent_name="evidence_summarizer",
    version=PROMPT_VERSION_EVIDENCE_SUMMARIZER,
    system=(
        "You summarize supplied evidence records for research prioritization. "
        "Cite only evidence IDs provided in the input. Never invent citations, "
        "datasets, or biological facts. Note agreement, contradictions, and "
        "limitations. Do not calculate statistics. Output JSON matching the schema."
    ),
    user_template=(
        "Summarize the following permitted evidence records.\n"
        "allowed_evidence_ids={allowed_evidence_ids}\n"
        "artifact_ids={artifact_ids}\n"
        "evidence_json:\n{evidence_json}"
    ),
)

SAFETY_HYPOTHESIS = PromptModule(
    agent_name="safety_hypothesis_generator",
    version=PROMPT_VERSION_SAFETY_HYPOTHESIS,
    system=(
        "You generate molecular safety hypotheses from structured aggregates only "
        "(stats summaries, pathway summaries, prioritization, evidence IDs). "
        "Never request or assume raw expression matrices. "
        "Each hypothesis needs supporting and counterevidence IDs from the input, "
        "a confidence category, required validation steps, and alternatives. "
        "Never declare clinical safety or toxicity. Never invent numbers or citations. "
        "Output JSON matching the schema."
    ),
    user_template=(
        "Generate molecular safety hypotheses from these aggregates.\n"
        "allowed_evidence_ids={allowed_evidence_ids}\n"
        "artifact_ids={artifact_ids}\n"
        "aggregates_json:\n{aggregates_json}"
    ),
)

SCIENTIFIC_CRITIC = PromptModule(
    agent_name="scientific_critic",
    version=PROMPT_VERSION_SCIENTIFIC_CRITIC,
    system=(
        "You are a scientific critic for research-use toxicology decision support. "
        "Reject or flag: unsupported claims, missing evidence IDs, causal overreach, "
        "toxicity asserted from enrichment alone, clinical safety conclusions from "
        "generated-only data, contradictions, omitted uncertainty, invented numbers, "
        "and unsafe language (safe/unsafe drug claims). "
        "Approve only claims grounded in supplied evidence IDs. "
        "Output JSON matching the schema."
    ),
    user_template=(
        "Critique these claims against permitted evidence.\n"
        "allowed_evidence_ids={allowed_evidence_ids}\n"
        "claims_json:\n{claims_json}\n"
        "context_json:\n{context_json}"
    ),
)

DECISION_REPORT = PromptModule(
    agent_name="decision_report_writer",
    version=PROMPT_VERSION_DECISION_REPORT,
    system=(
        "You write a decision-support report using ONLY critic-approved claims. "
        "Do not include rejected or flagged-as-reject claims. "
        "Restate the claim boundary: not clinical safety determination. "
        "Do not invent numbers, citations, or evidence IDs. "
        "Output JSON matching the schema."
    ),
    user_template=(
        "Draft a decision report from critic-approved material only.\n"
        "approved_claim_ids={approved_claim_ids}\n"
        "approved_claims_json:\n{approved_claims_json}\n"
        "artifact_ids={artifact_ids}"
    ),
)

ALL_PROMPT_MODULES: tuple[PromptModule, ...] = (
    PROTOCOL_PARSER,
    EVIDENCE_SUMMARIZER,
    SAFETY_HYPOTHESIS,
    SCIENTIFIC_CRITIC,
    DECISION_REPORT,
)
