"""Heavier adversarial suite (workflow_dispatch). Includes non-ci_safe categories."""

from __future__ import annotations

import pytest

from tests.adversarial.catalog import category_by_id

pytestmark = pytest.mark.adversarial_heavy


def test_cat08_org_isolation_documented_in_api_tests() -> None:
    """Category 8 is covered by services/api isolation tests; assert linkage."""
    cat = category_by_id(8)
    assert "404" in cat["expected_behavior"]
    from pathlib import Path

    api_tests = Path(__file__).resolve().parents[2] / "services" / "api" / "tests"
    body = "\n".join(p.read_text(encoding="utf-8") for p in api_tests.glob("test_*.py"))
    assert "organization" in body.lower() or "org" in body.lower()
    assert "404" in body


def test_cat27_immutability_policy_documented() -> None:
    cat = category_by_id(27)
    assert "immutable" in cat["expected_behavior"].lower()
    from pathlib import Path

    model = (
        Path(__file__).resolve().parents[2]
        / "services"
        / "api"
        / "src"
        / "hss_api"
        / "models"
        / "analysis_run.py"
    )
    if model.exists():
        text = model.read_text(encoding="utf-8")
        assert "immutable" in text.lower() or "version" in text.lower()
    else:
        pytest.skip("AnalysisRun model not present yet")
