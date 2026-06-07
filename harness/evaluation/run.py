from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from harness.evaluation.runner import run_fixture

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fixtures",
        default=str(Path(__file__).parent / "fixtures" / "basic.json"),
    )
    args = parser.parse_args()
    results = asyncio.run(run_fixture(args.fixtures))
    passed = sum(1 for r in results if r.passed)
    report = {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "cases": [
            {"id": r.case_id, "passed": r.passed, "details": r.details} for r in results
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if passed == len(results) else 1)

if __name__ == "__main__":
    main()