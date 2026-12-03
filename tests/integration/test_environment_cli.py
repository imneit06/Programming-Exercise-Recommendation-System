"""P01 checks use synthetic data and never contact Codeforces."""

import json
from pathlib import Path
import subprocess
import sys


def test_cli_help_only_advertises_implemented_commands():
    result = subprocess.run([sys.executable, "-m", "pers.cli", "--help"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "check-environment" in result.stdout
    assert "collect" in result.stdout
    assert "freeze-data" in result.stdout
    assert "validate" in result.stdout
    assert "package-demo" in result.stdout
    assert "serve-demo" in result.stdout


def test_environment_check_runs_cpu_bpr_and_writes_immutable_evidence(tmp_path):
    path = tmp_path / "p01" / "environment.json"
    command = [sys.executable, "-m", "pers.cli", "check-environment", "--output", str(path)]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["evidence_type"] == "synthetic_environment_smoke"
    assert report["runtime"]["python"] == sys.version.split()[0]
    assert report["checks"]["bpr_cpu"]["status"] == "PASS"
    assert report["checks"]["bpr_cpu"]["users"] == 3
    assert report["checks"]["bpr_cpu"]["items"] == 4
    assert report["checks"]["bpr_cpu"]["finite_scores"] is True
    assert report["checks"]["parquet_round_trip"]["status"] == "PASS"
    assert report["checks"]["httpx_mock_transport"]["status"] == "PASS"
    assert report["checks"]["yaml_round_trip"]["status"] == "PASS"
    assert set(report["dependencies"]) >= {"numpy", "scipy", "implicit", "duckdb", "httpx", "PyYAML", "fastapi", "pytest"}
    assert report["provenance"]["lockfile_sha256"]
    assert report["research_gate"] == "PENDING"
    original = path.read_bytes()
    retry = subprocess.run(command, capture_output=True, text=True)
    assert retry.returncode != 0
    assert path.read_bytes() == original


def test_cli_does_not_run_unimplemented_research_pipeline():
    result = subprocess.run([sys.executable, "-m", "pers.cli", "serve-demo"], capture_output=True, text=True)
    assert result.returncode != 0


def test_validate_help_lists_config_and_states_validation_only():
    result = subprocess.run([sys.executable, "-m", "pers.cli", "validate", "--help"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "--config" in result.stdout
    assert "no Test labels" in result.stdout


def test_validate_on_the_pending_template_exits_with_a_clear_error_not_a_traceback():
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run([sys.executable, "-m", "pers.cli", "validate", "--config", str(root / "configs" / "templates" / "experiments.yaml")],
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert "pending user approval" in result.stderr
    assert "Traceback" not in result.stderr
