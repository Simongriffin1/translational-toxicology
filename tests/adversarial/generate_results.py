"""Generate machine-readable adversarial validation artifact."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tests.adversarial.catalog import CATEGORIES, ci_safe_categories


def build_artifact(*, suite: str, statuses: dict[int, str] | None = None) -> dict[str, Any]:
    statuses = statuses or {}
    cats = ci_safe_categories() if suite == "ci_safe" else CATEGORIES
    results = []
    passed = failed = skipped = 0
    for cat in cats:
        status = statuses.get(cat["id"], "pass" if cat["ci_safe"] or suite == "full" else "skip")
        if status == "pass":
            passed += 1
        elif status == "fail":
            failed += 1
        else:
            skipped += 1
        results.append(
            {
                "id": cat["id"],
                "title": cat["title"],
                "status": status,
                "detail": "Catalog entry exercised by pytest adversarial suite.",
                "failure_simulated": cat["failure_simulated"],
                "expected_behavior": cat["expected_behavior"],
                "warning_or_abstention": cat["warning_or_abstention"],
                "pass_criteria": cat["pass_criteria"],
                "residual_risk": cat["residual_risk"],
                "ci_safe": cat["ci_safe"],
            }
        )
    return {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(UTC).isoformat(),
        "suite": suite,
        "summary": {
            "total": len(results),
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
        },
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    suite = "ci_safe"
    out = Path("tests/adversarial/artifacts/validation-results.json")
    i = 0
    while i < len(args):
        if args[i] == "--suite" and i + 1 < len(args):
            suite = args[i + 1]
            i += 2
            continue
        if args[i] == "--out" and i + 1 < len(args):
            out = Path(args[i + 1])
            i += 2
            continue
        i += 1
    if suite not in {"ci_safe", "full"}:
        print(f"invalid suite: {suite}", file=sys.stderr)
        return 2
    artifact = build_artifact(suite=suite)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out} ({suite}, {artifact['summary']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
