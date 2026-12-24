from pathlib import Path

import pytest

from omega.htc.chamber import HTCBounded, HTCResult


def test_htc_runs_finite_recovery_cycles_and_preserves_evidence(tmp_path: Path):
    result = HTCBounded(
        tmp_path / "htc",
        seed=42,
        max_cycles=3,
        components_per_cycle=16,
        corrupt_fraction=0.5,
    ).run()

    assert isinstance(result, HTCResult)
    assert result.passed is True
    assert result.completed_cycles == result.requested_cycles == 3
    assert result.total_components == 48
    assert result.total_corrupted == result.total_recovered == 24
    assert result.all_ledgers_valid is True
    assert result.all_history_preserved is True
    assert len(result.cycle_results) == 3


def test_htc_rejects_unbounded_or_invalid_cycle_counts(tmp_path: Path):
    with pytest.raises(ValueError, match="max_cycles"):
        HTCBounded(tmp_path, max_cycles=0)
    with pytest.raises(ValueError, match="max_cycles"):
        HTCBounded(tmp_path, max_cycles=1001)
    with pytest.raises(TypeError, match="seed"):
        HTCBounded(tmp_path, seed=True)


def test_htc_appends_distinct_run_directories(tmp_path: Path):
    first = HTCBounded(tmp_path, max_cycles=1, components_per_cycle=2).run()
    second = HTCBounded(tmp_path, max_cycles=1, components_per_cycle=2).run()

    assert first.passed and second.passed
    assert first.run_id != second.run_id
    assert (tmp_path / first.run_id).is_dir()
    assert (tmp_path / second.run_id).is_dir()
