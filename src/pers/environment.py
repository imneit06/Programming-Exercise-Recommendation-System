"""Local P01 compatibility evidence using synthetic input only."""

from datetime import datetime, timezone
import hashlib
import importlib
from importlib import metadata
import os
from pathlib import Path
import platform
import subprocess
import tempfile


def environment_report(project_root: Path) -> dict[str, object]:
    # Single-thread settings are only for this compatibility smoke, not a research policy.
    for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[name] = "1"
    for name in ("numpy", "scipy", "implicit", "duckdb", "httpx", "yaml", "fastapi"):
        importlib.import_module(name)

    import duckdb
    import httpx
    import numpy as np
    from implicit.cpu.bpr import BayesianPersonalizedRanking
    from scipy.sparse import csr_matrix
    from threadpoolctl import threadpool_limits
    import yaml

    interactions = csr_matrix(
        np.array([[1, 1, 0, 0], [0, 1, 1, 0], [1, 0, 0, 1]], dtype=np.float32)
    )
    model = BayesianPersonalizedRanking(
        factors=8, iterations=10, num_threads=1, random_state=42,
        verify_negative_samples=True,
    )
    with threadpool_limits(limits=1):
        model.fit(interactions, show_progress=False)
        scores = model.user_factors @ model.item_factors.T
    if scores.shape != (3, 4) or not np.isfinite(scores).all():
        raise RuntimeError("BPR CPU returned invalid scores")

    with tempfile.TemporaryDirectory(prefix="pers-smoke-") as directory:
        parquet_path = Path(directory) / "synthetic.parquet"
        with duckdb.connect() as connection:
            connection.sql("SELECT 1 AS synthetic_id").write_parquet(str(parquet_path))
            rows = connection.read_parquet(str(parquet_path)).fetchall()
        if rows != [(1,)]:
            raise RuntimeError("Parquet round trip failed")
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"synthetic": True}))) as client:
        response = client.get("https://synthetic.invalid/check")
        if response.json() != {"synthetic": True}:
            raise RuntimeError("HTTPX mock transport failed")
    if yaml.safe_load(yaml.safe_dump({"synthetic": True})) != {"synthetic": True}:
        raise RuntimeError("YAML round trip failed")

    def git_output(*args: str) -> str | None:
        result = subprocess.run(["git", *args], cwd=project_root, capture_output=True, text=True, check=False)
        return result.stdout.strip() if result.returncode == 0 else None

    lockfile = project_root / "uv.lock"
    checksums = {}
    for directory, patterns in (("src", ("*.py",)), ("tests", ("*.py",)), ("configs", ("*.yaml",))):
        for pattern in patterns:
            for path in sorted((project_root / directory).rglob(pattern)):
                checksums[path.relative_to(project_root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "schema_version": "0.1",
        "evidence_type": "synthetic_environment_smoke",
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "runtime": {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine()},
        "dependencies": dict(sorted((dist.metadata["Name"], dist.version) for dist in metadata.distributions())),
        "provenance": {
            "code_revision": git_output("rev-parse", "HEAD"),
            "working_tree_dirty": bool(git_output("status", "--porcelain")),
            "lockfile_sha256": hashlib.sha256(lockfile.read_bytes()).hexdigest(),
            "source_checksums": checksums,
        },
        "checks": {
            "bpr_cpu": {"status": "PASS", "backend": "implicit.cpu.bpr.BayesianPersonalizedRanking", "users": 3, "items": 4, "positives": 6, "factors": 8, "iterations": 10, "seed": 42, "threads": 1, "finite_scores": True},
            "parquet_round_trip": {"status": "PASS"},
            "httpx_mock_transport": {"status": "PASS"},
            "yaml_round_trip": {"status": "PASS"},
        },
        "research_gate": "PENDING",
        "limitations": ["Synthetic compatibility evidence only; no Codeforces data or ranking metrics.", "No temporal feasibility or scientific Gate PASS is inferred."],
    }
