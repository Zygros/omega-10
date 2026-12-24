"""Small local integration demonstration; no network or external services."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from omega.htc.chamber import HTCBounded
from omega.phoenix.benchmark import PhoenixBenchmark
from omega.redteam.fixtures import run_all_fixtures


def run_demo(workspace: str | Path) -> dict[str, Any]:
    root = Path(workspace)
    phoenix = PhoenixBenchmark(
        root / "phoenix",
        seed=42,
        n_components=32,
        corrupt_fraction=0.5,
    ).run()
    redteam = run_all_fixtures(root / "redteam")
    htc = HTCBounded(
        root / "htc",
        seed=42,
        max_cycles=2,
        components_per_cycle=32,
        corrupt_fraction=0.5,
    ).run()
    redteam_passed = all(item.test_result == "PASS" for item in redteam)
    return {
        "schema": "omega-local-demo/1.0",
        "phoenix": phoenix.to_dict(),
        "redteam": [item.to_dict() for item in redteam],
        "redteam_passed": redteam_passed,
        "htc": htc.to_dict(),
        "overall_local_ok": phoenix.passed and redteam_passed and htc.passed,
        "external_services_used": False,
    }
