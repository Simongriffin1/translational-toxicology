"""Golden prompt version snapshot tests."""

from __future__ import annotations

from hss_scientific.llm.prompts import (
    ALL_PROMPT_MODULES,
    GOLDEN_PROMPT_VERSIONS,
    PROMPT_VERSION_DECISION_REPORT,
    PROMPT_VERSION_EVIDENCE_SUMMARIZER,
    PROMPT_VERSION_PROTOCOL_PARSER,
    PROMPT_VERSION_SAFETY_HYPOTHESIS,
    PROMPT_VERSION_SCIENTIFIC_CRITIC,
)


def test_golden_prompt_versions_locked() -> None:
    assert GOLDEN_PROMPT_VERSIONS == {
        "protocol_parser": PROMPT_VERSION_PROTOCOL_PARSER,
        "evidence_summarizer": PROMPT_VERSION_EVIDENCE_SUMMARIZER,
        "safety_hypothesis_generator": PROMPT_VERSION_SAFETY_HYPOTHESIS,
        "scientific_critic": PROMPT_VERSION_SCIENTIFIC_CRITIC,
        "decision_report_writer": PROMPT_VERSION_DECISION_REPORT,
    }
    # Explicit version strings — bump intentionally when prompts change.
    assert PROMPT_VERSION_PROTOCOL_PARSER == "protocol_parser@v1"
    assert PROMPT_VERSION_EVIDENCE_SUMMARIZER == "evidence_summarizer@v1"
    assert PROMPT_VERSION_SAFETY_HYPOTHESIS == "safety_hypothesis_generator@v1"
    assert PROMPT_VERSION_SCIENTIFIC_CRITIC == "scientific_critic@v1"
    assert PROMPT_VERSION_DECISION_REPORT == "decision_report_writer@v1"


def test_prompt_modules_are_specialized_and_restricted() -> None:
    names = {m.agent_name for m in ALL_PROMPT_MODULES}
    assert names == set(GOLDEN_PROMPT_VERSIONS)
    for module in ALL_PROMPT_MODULES:
        assert module.version == GOLDEN_PROMPT_VERSIONS[module.agent_name]
        assert "JSON" in module.system or "schema" in module.system.lower()
        # No unrestricted general chat prompt.
        assert "general assistant" not in module.system.lower()
        assert "unrestricted" not in module.system.lower()


def test_prompt_system_texts_forbid_stats_and_clinical_claims() -> None:
    joined = " ".join(m.system.lower() for m in ALL_PROMPT_MODULES)
    assert "do not calculate statistics" in joined or "never" in joined
    # Critic / report modules enforce claim boundaries.
    critic = next(m for m in ALL_PROMPT_MODULES if m.agent_name == "scientific_critic")
    assert "enrichment" in critic.system.lower()
    assert "clinical" in critic.system.lower()
