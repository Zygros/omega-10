from pathlib import Path

from omega.redteam.fixtures import FIXTURE_FUNCS, run_all_fixtures


def test_all_redteam_fixtures_pass(tmp_path: Path):
    results = run_all_fixtures(tmp_path / "redteam")
    assert len(results) >= 18
    assert len(results) == len(FIXTURE_FUNCS)
    assert all(item.test_result == "PASS" for item in results)


def test_redteam_preserves_separate_run_directories(tmp_path: Path):
    first = run_all_fixtures(tmp_path)
    second = run_all_fixtures(tmp_path)
    assert all(item.test_result == "PASS" for item in first + second)
    assert len(list(tmp_path.glob("redteam-*"))) == 2
