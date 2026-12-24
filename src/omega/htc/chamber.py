"""Finite, deterministic HTC runner built on the Phoenix recovery benchmark.

This is a local stress harness. It does not provide time dilation, distributed
execution, external-agent orchestration, or production deployment.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from omega.phoenix.benchmark import PhoenixBenchmark


@dataclass(frozen=True)
class HTCResult:
    schema: str
    run_id: str
    seed: int
    requested_cycles: int
    completed_cycles: int
    components_per_cycle: int
    total_components: int
    total_corrupted: int
    total_recovered: int
    all_ledgers_valid: bool
    all_history_preserved: bool
    passed: bool
    cycle_results: tuple[dict[str, Any], ...]
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class HTCBounded:
    """Run a finite series of independent Phoenix recovery cycles."""

    def __init__(
        self,
        workspace: str | Path,
        *,
        seed: int = 42,
        max_cycles: int = 50,
        components_per_cycle: int = 420,
        corrupt_fraction: float = 0.5,
    ) -> None:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise TypeError("seed must be an integer")
        if isinstance(max_cycles, bool) or not isinstance(max_cycles, int):
            raise TypeError("max_cycles must be an integer")
        if not 1 <= max_cycles <= 1000:
            raise ValueError("max_cycles must be in [1, 1000]")
        if isinstance(components_per_cycle, bool) or not isinstance(components_per_cycle, int):
            raise TypeError("components_per_cycle must be an integer")
        if not 1 <= components_per_cycle <= 10000:
            raise ValueError("components_per_cycle must be in [1, 10000]")
        if isinstance(corrupt_fraction, bool) or not isinstance(corrupt_fraction, (int, float)):
            raise TypeError("corrupt_fraction must be numeric")
        if not 0 <= float(corrupt_fraction) <= 1:
            raise ValueError("corrupt_fraction must be in [0, 1]")

        self.workspace = Path(workspace)
        self.seed = seed
        self.max_cycles = max_cycles
        self.components_per_cycle = components_per_cycle
        self.corrupt_fraction = float(corrupt_fraction)

    def run(self) -> HTCResult:
        self.workspace.mkdir(parents=True, exist_ok=True)
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        run_root = self.workspace / f"htc-{run_id}"
        suffix = 1
        while run_root.exists():
            run_root = self.workspace / f"htc-{run_id}-{suffix}"
            suffix += 1
        run_root.mkdir(parents=True, exist_ok=False)

        results: list[dict[str, Any]] = []
        errors: list[str] = []
        all_ledgers_valid = True
        all_history_preserved = True
        total_corrupted = 0
        total_recovered = 0

        for index in range(self.max_cycles):
            benchmark = PhoenixBenchmark(
                run_root / f"cycle-{index + 1:04d}",
                seed=self.seed + index,
                n_components=self.components_per_cycle,
                corrupt_fraction=self.corrupt_fraction,
            )
            try:
                result = benchmark.run()
                cycle = result.to_dict()
                results.append(cycle)
                total_corrupted += result.corrupted_count
                total_recovered += result.recovered_count
                all_ledgers_valid = all_ledgers_valid and result.ledger_valid
                all_history_preserved = (
                    all_history_preserved and result.append_only_history_preserved
                )
                if not result.passed:
                    errors.extend(
                        f"cycle {index + 1}: {error}" for error in result.errors
                    )
            except (OSError, ValueError, TypeError, RuntimeError) as exc:  # record expected cycle failures
                all_ledgers_valid = False
                errors.append(f"cycle {index + 1}: {type(exc).__name__}: {exc}")
                results.append({
                    "cycle": index + 1,
                    "passed": False,
                    "error": f"{type(exc).__name__}: {exc}",
                })

        passed = (
            len(results) == self.max_cycles
            and all_ledgers_valid
            and all_history_preserved
            and not errors
            and all(item.get("passed") is True for item in results)
        )
        return HTCResult(
            schema="omega-htc-bounded/1.0",
            run_id=run_root.name,
            seed=self.seed,
            requested_cycles=self.max_cycles,
            completed_cycles=len(results),
            components_per_cycle=self.components_per_cycle,
            total_components=self.max_cycles * self.components_per_cycle,
            total_corrupted=total_corrupted,
            total_recovered=total_recovered,
            all_ledgers_valid=all_ledgers_valid,
            all_history_preserved=all_history_preserved,
            passed=passed,
            cycle_results=tuple(results),
            errors=tuple(errors),
        )
