from pathlib import Path

from omega.demonstrator.demo import run_demo


def test_local_demo_completes_without_external_services(tmp_path: Path):
    result = run_demo(tmp_path / "demo")
    assert result["overall_local_ok"] is True
    assert result["external_services_used"] is False
    assert result["redteam_passed"] is True
