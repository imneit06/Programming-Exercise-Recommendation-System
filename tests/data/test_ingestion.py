"""Synthetic API fixtures; no test contacts Codeforces."""

import gzip
import hashlib
import json
from pathlib import Path

import httpx
import pytest
import yaml

from pers.data.ingestion import Collector, PilotConfig


class Clock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def submission(number, kind="PRACTICE"):
    return {
        "id": number, "creationTimeSeconds": 1700000000 + number,
        "problem": {"contestId": 100, "index": "A", "tags": ["math"]},
        "author": {"participantType": kind, "members": [{"handle": "fixture"}],
                   "teamId": 17, "ghost": False},
        "verdict": "OK", "programmingLanguage": "Python 3",
    }


def setup_collector(tmp_path, handler, **overrides):
    values = dict(
        run_id="fixture", output_root=tmp_path / "raw", seed=42,
        sample_size=10, sampling_contest_id=2000, page_size=4, overlap=1,
        min_interval_seconds=2.1, max_attempts=3, timeout_seconds=5,
        max_pages_per_scan=10, max_scans=3, max_requests=100,
        max_elapsed_seconds=1000,
    )
    values.update(overrides)
    config = PilotConfig(**values)
    clock = Clock()
    client = httpx.Client(transport=httpx.MockTransport(handler))
    collector = Collector(config, client=client, monotonic=clock.monotonic, sleep=clock.sleep)
    return collector, clock


def ok(result):
    return httpx.Response(200, json={"status": "OK", "result": result})


def test_approved_300_user_sample_is_not_truncated_and_resumes_same_cohort(tmp_path):
    population=[{'handle':f'fixture_{i:04}'} for i in range(400)]
    collector,_=setup_collector(tmp_path,lambda request:ok(population),
                                sample_size=300,max_requests=2500,max_elapsed_seconds=5400)
    selected=collector._sample()
    assert len(selected)==len(set(selected))==300
    assert set(selected)<={r['handle'] for r in population}
    resumed,_=setup_collector(tmp_path,lambda request:pytest.fail('sample must use checkpoint'),
                              sample_size=300,max_requests=2500,max_elapsed_seconds=5400)
    assert resumed._sample()==selected


def test_checkpoint_replace_retries_transient_windows_lock_without_network(tmp_path,monkeypatch):
    collector,clock=setup_collector(tmp_path,lambda request:pytest.fail('unexpected network'))
    original=Path.replace
    locked=True
    def replace(path,target):
        nonlocal locked
        if path==collector.checkpoint_path.with_suffix('.tmp') and locked:
            locked=False
            error=PermissionError('fixture Windows sharing conflict');error.winerror=5
            raise error
        return original(path,target)
    monkeypatch.setattr(Path,'replace',replace)
    collector.checkpoint['errors'].append({'message':'new checkpoint state'})
    collector._save()
    assert json.loads(collector.checkpoint_path.read_text())['errors']==[{'message':'new checkpoint state'}]
    assert clock.now>0 and not collector.checkpoint['requests']


def test_persistent_checkpoint_lock_preserves_previous_checkpoint_and_stops(tmp_path,monkeypatch):
    collector,clock=setup_collector(tmp_path,lambda request:pytest.fail('unexpected network'))
    before=collector.checkpoint_path.read_bytes()
    def replace(path,target):
        error=PermissionError('fixture persistent Windows sharing conflict');error.winerror=5
        raise error
    monkeypatch.setattr(Path,'replace',replace)
    collector.checkpoint['errors'].append({'message':'unpublished state'})
    with pytest.raises(PermissionError):collector._save()
    assert collector.checkpoint_path.read_bytes()==before
    assert json.loads(collector.checkpoint_path.with_suffix('.tmp').read_text())['errors']==[{'message':'unpublished state'}]
    assert 0<clock.now<2


def test_failed_payload_retries_through_shared_limiter(tmp_path):
    calls = []
    responses = [
        httpx.Response(200, json={"status": "FAILED", "comment": "Call limit exceeded"}),
        httpx.Response(503, text="temporary unavailable"), ok([]),
    ]
    collector, clock = setup_collector(tmp_path, lambda request: (
        calls.append(clock.now) or responses.pop(0)))
    result = collector.request("user.rating", {"handle": "fixture"})
    assert result == []
    assert len(calls) == 3
    assert all(b - a >= 2.1 for a, b in zip(calls, calls[1:]))
    records = collector.checkpoint["requests"]
    assert [r["outcome"] for r in records] == ["api_failed", "http_error", "ok"]
    for record in records:
        path = collector.run_dir / record["raw_path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
        assert record["received_at"].endswith("Z")
        assert record["params"] == {"handle": "fixture"}


def test_resume_overlap_deduplicates_ids(tmp_path):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise KeyboardInterrupt()
        offset = int(request.url.params["from"]) - 1
        return ok([submission(n, "CONTESTANT" if n == 6 else "PRACTICE")
                   for n in range(6, 0, -1)][offset:offset + 4])

    collector, _ = setup_collector(tmp_path, handler)
    with pytest.raises(KeyboardInterrupt):
        collector.scan_user("fixture")
    old_files = {p: p.read_bytes() for p in collector.run_dir.glob("responses/*.gz")}
    resumed, _ = setup_collector(tmp_path, handler)
    history = resumed.scan_user("fixture")
    assert history["status"] == "complete"
    assert history["observed_ids"] == [6, 5, 4, 3, 2, 1]
    assert history["verified_ids"] == [6, 5, 4, 3, 2, 1]
    assert history["restart_count"] == 1
    assert all(path.read_bytes() == body for path, body in old_files.items())
    raw = [json.loads(gzip.decompress(p.read_bytes())) for p in old_files]
    assert raw[0]["result"][0]["author"]["participantType"] == "CONTESTANT"
    assert raw[0]["result"][0]["author"]["teamId"] == 17


def test_shifted_offsets_require_boundary_check(tmp_path):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        # A large insertion after every head page defeats a naive saved offset.
        ids = [10, 9, 8, 7] if request.url.params["from"] == "1" else [20, 19]
        return ok([submission(n) for n in ids])

    collector, _ = setup_collector(tmp_path, handler, max_scans=2)
    result = collector.scan_user("fixture")
    assert result["status"] == "partial"
    assert result["verified_ids"] == []
    assert "page_boundary_mismatch" in result["warnings"]
    assert calls <= 4


def test_changed_full_scans_need_two_consecutive_equal_scans(tmp_path):
    scan = 0

    def handler(request):
        nonlocal scan
        offset = int(request.url.params["from"]) - 1
        if offset == 0:
            scan += 1
        ids = [6, 5, 4, 3, 2, 1] if scan == 1 else [7, 6, 5, 4, 3, 2, 1]
        return ok([submission(n) for n in ids[offset:offset + 4]])

    collector, _ = setup_collector(tmp_path, handler)
    result = collector.scan_user("fixture")
    assert scan == 3
    assert result["status"] == "complete"
    assert result["verified_ids"] == [7, 6, 5, 4, 3, 2, 1]
    assert "scan_changed" in result["warnings"]


def test_empty_continuation_cannot_hide_missing_overlap_or_tail(tmp_path):
    def handler(request):
        ids = [6, 5, 4, 3] if request.url.params["from"] == "1" else []
        return ok([submission(n) for n in ids])

    collector, _ = setup_collector(tmp_path, handler)
    result = collector.scan_user("fixture")
    assert result["status"] == "partial"
    assert "page_boundary_mismatch" in result["warnings"]
    assert result["verified_ids"] == []


@pytest.mark.parametrize("damage", ["corrupt", "missing"])
def test_resume_validates_raw_from_already_completed_users(tmp_path, damage):
    collector, _ = setup_collector(tmp_path, lambda request: ok([]))
    assert collector.scan_user("already_done")["status"] == "complete"
    record = collector.checkpoint["requests"][0]
    path = collector.run_dir / record["raw_path"]
    if damage == "corrupt":
        path.write_bytes(b"tampered")
    else:
        path.unlink()
    resumed, _ = setup_collector(tmp_path, lambda request: pytest.fail("must check before network"))
    with pytest.raises(ValueError, match="raw"):
        resumed.run()
    assert not list(resumed.run_dir.glob("manifest-*.json"))


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="not JSON"),
    httpx.Response(200, json={"status": "FAILED", "comment": "handle: User not found"}),
    httpx.Response(403, text="forbidden"),
])
def test_failed_responses_are_preserved_and_never_cached_as_success(tmp_path, response):
    calls = []
    collector, _ = setup_collector(tmp_path, lambda request: calls.append(request) or response)
    with pytest.raises(RuntimeError):
        collector.request("user.rating", {"handle": "fixture"})
    assert 1 <= len(calls) <= 3
    assert not collector.checkpoint["cache"]
    assert len(collector.checkpoint["requests"]) == len(calls)
    assert all(r["outcome"] != "ok" for r in collector.checkpoint["requests"])


def test_success_cache_is_checksum_checked_and_status_pages_are_fresh(tmp_path):
    calls = []
    collector, _ = setup_collector(tmp_path, lambda request: calls.append(request) or ok([]))
    collector.request("contest.list", {"gym": "false"}, cache=True)
    collector.request("contest.list", {"gym": "false"}, cache=True)
    assert len(calls) == 1
    collector.request("user.status", {"handle": "fixture", "from": 1, "count": 4})
    collector.request("user.status", {"handle": "fixture", "from": 1, "count": 4})
    assert len(calls) == 3
    record = collector.checkpoint["requests"][0]
    (collector.run_dir / record["raw_path"]).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        collector.request("contest.list", {"gym": "false"}, cache=True)


def test_request_budget_cannot_claim_complete(tmp_path):
    collector, _ = setup_collector(tmp_path, lambda request: ok([submission(1)]), max_requests=1)
    result = collector.scan_user("fixture")
    assert result["status"] == "partial"
    assert result["verified_ids"] == []
    assert len(collector.checkpoint["requests"]) == 1


def test_run_records_seed_scope_provenance_and_rejects_completed_overwrite(tmp_path):
    population = [{"handle": f"synthetic{n}", "contestId": 2000} for n in range(15)]

    def handler(request):
        method = request.url.path.split("/")[-1]
        if method == "contest.ratingChanges":
            return ok(population)
        if method == "problemset.problems":
            return ok({"problems": [], "problemStatistics": []})
        return ok([])

    collector, _ = setup_collector(tmp_path, handler)
    manifest = collector.run()
    report = json.loads(manifest.manifest_path.read_text(encoding="utf-8"))
    assert manifest.status == "complete"
    assert len(report["users"]) == 10
    assert report["sampling"]["seed"] == 42
    assert report["sampling"]["population_size"] == 15
    assert report["research_gate"] == "PENDING"
    assert report["provenance"]["source_sha256"]
    assert report["provenance"]["lockfile_sha256"]
    before = manifest.manifest_path.read_bytes()
    with pytest.raises(ValueError, match="complete"):
        setup_collector(tmp_path, handler)
    assert manifest.manifest_path.read_bytes() == before


def test_resume_config_mismatch_is_rejected(tmp_path):
    setup_collector(tmp_path, lambda request: ok([]))
    with pytest.raises(ValueError, match="config"):
        setup_collector(tmp_path, lambda request: ok([]), seed=43)


@pytest.mark.parametrize("overrides", [
    {"min_interval_seconds": 1.9}, {"overlap": 0}, {"overlap": 4},
    {"sample_size": 301}, {"run_id": "../escape"}, {"max_attempts": 0},
    {"max_scans": 1}, {"seed": True}, {"max_elapsed_seconds": float("nan")},
])
def test_invalid_collection_config_fails_before_network(tmp_path, overrides):
    with pytest.raises(ValueError):
        setup_collector(tmp_path, lambda request: pytest.fail("unexpected network"), **overrides)


def test_config_path_resolves_output_against_project_and_rejects_unknown_keys(tmp_path):
    directory = tmp_path / "configs"
    directory.mkdir()
    path = directory / "pilot.yaml"
    valid, _ = setup_collector(tmp_path, lambda request: ok([]))
    data = valid.config.to_dict()
    data["output_root"] = "data/raw"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    config = PilotConfig.from_path(path)
    assert config.output_root == tmp_path / "data" / "raw"
    data["includeSources"] = True
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown"):
        PilotConfig.from_path(path)


def test_collection_config_records_repository_relative_output(tmp_path):
    path = tmp_path / "configs" / "pilot.yaml"
    path.parent.mkdir()
    valid, _ = setup_collector(tmp_path, lambda request: ok([]))
    data = valid.config.to_dict()
    data["output_root"] = "data/raw"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    config = PilotConfig.from_path(path)
    assert config.to_dict()["output_root"] == "data/raw"
