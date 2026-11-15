"""Bounded anonymous Codeforces batch collection; no historical feature claims."""

from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
import gzip
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from typing import Callable
from uuid import uuid4

import httpx
import yaml

from pers.core.paths import config_root, record_path
from pers.core.contracts import RawManifest


API_ROOT = "https://codeforces.com/api/"
ALLOWED_METHODS = {"contest.ratingChanges", "contest.list", "problemset.problems",
                   "user.status", "user.rating"}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _json_bytes(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class PilotConfig:
    MAX_SAMPLE_SIZE = 300  # expansion adapter overrides the cap; legacy configs stay unchanged
    run_id: str
    output_root: Path
    seed: int
    sample_size: int
    sampling_contest_id: int
    page_size: int
    overlap: int
    min_interval_seconds: float
    max_attempts: int
    timeout_seconds: float
    max_pages_per_scan: int
    max_scans: int
    max_requests: int
    max_elapsed_seconds: float

    def __post_init__(self) -> None:
        if not isinstance(self.run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", self.run_id):
            raise ValueError("invalid run_id")
        object.__setattr__(self, "output_root", Path(self.output_root).resolve())
        for name in ("seed", "sample_size", "sampling_contest_id", "page_size", "overlap",
                     "max_attempts", "max_pages_per_scan", "max_scans", "max_requests"):
            value = getattr(self, name)
            if type(value) is not int or value < (0 if name == "seed" else 1):
                raise ValueError(f"{name} must be an integer in range")
        for name in ("min_interval_seconds", "timeout_seconds", "max_elapsed_seconds"):
            value = getattr(self, name)
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if self.min_interval_seconds < 2 or self.overlap >= self.page_size:
            raise ValueError("interval must be >= 2 seconds and 0 < overlap < page_size")
        if self.sample_size > self.MAX_SAMPLE_SIZE or self.max_scans < 2:
            raise ValueError(f"sample_size must be <={self.MAX_SAMPLE_SIZE} and max_scans >=2")

    @classmethod
    def from_path(cls, path: Path) -> "PilotConfig":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("pilot config must be a mapping")
        expected = {field.name for field in fields(cls)}
        if data.keys() != expected:
            raise ValueError(f"missing/unknown config keys: {sorted(expected ^ data.keys())}")
        if not isinstance(data["output_root"], str) or not data["output_root"].strip():
            raise ValueError("output_root must be a nonempty path")
        root = config_root(path, fallback_levels=1)
        data["output_root"] = root / data["output_root"]
        config = cls(**data)
        # Not a dataclass field: lets publications record output_root relative to the checkout.
        object.__setattr__(config, "_record_root", root)
        return config

    def to_dict(self) -> dict:
        result = asdict(self)
        root = getattr(self, "_record_root", None)
        result["output_root"] = record_path(self.output_root, root) if root is not None else str(self.output_root)
        return result


class CollectionError(RuntimeError):
    pass


class BudgetExceeded(CollectionError):
    pass


class Collector:
    def __init__(self, config: PilotConfig, *, client: httpx.Client,
                 monotonic: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.config, self.client = config, client
        self.monotonic, self.sleep = monotonic, sleep
        self.started = monotonic()
        # Wait on first request too: a restarted process has no monotonic clock history.
        self.last_request = self.started
        self.run_dir = config.output_root / config.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoint_path = self.run_dir / "checkpoint.json"
        self.config_hash = _sha(_json_bytes(config.to_dict()))
        if self.checkpoint_path.exists():
            self.checkpoint = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
            self._validate_checkpoint()
        else:
            self.checkpoint = {
                "schema_version": "0.1", "run_id": config.run_id,
                "config_hash": self.config_hash, "config": config.to_dict(),
                "started_at": _utc(), "status": "running", "requests": [],
                "cache": {}, "users": {}, "sampling": {}, "errors": [],
                "latest_manifest": None,
            }
            # Exclusive creation avoids silently replacing another writer's checkpoint.
            with self.checkpoint_path.open("xb") as stream:
                stream.write(_json_bytes(self.checkpoint))

    def _validate_checkpoint(self) -> None:
        if self.checkpoint["config_hash"] != self.config_hash:
            raise ValueError("resume config differs from the original run")
        if self.checkpoint["status"] == "complete":
            raise ValueError("complete run is immutable; use a new run_id")

    def _save(self) -> None:
        temporary = self.checkpoint_path.with_suffix(".tmp")
        temporary.write_bytes(_json_bytes(self.checkpoint))
        # Windows readers/AV may briefly deny delete sharing on the destination.
        # Retry only this atomic replace, never a request or the whole invocation.
        for attempt in range(5):
            try:
                temporary.replace(self.checkpoint_path)
                return
            except PermissionError as error:
                if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 4:
                    raise
                self.sleep(0.1 * 2 ** attempt)

    def _budget(self) -> None:
        if len(self.checkpoint["requests"]) >= self.config.max_requests:
            raise BudgetExceeded("run request budget exhausted")
        if self.monotonic() - self.started >= self.config.max_elapsed_seconds:
            raise BudgetExceeded("invocation elapsed-time budget exhausted")

    def _read_record(self, record: dict) -> object:
        raw = (self.run_dir / record["raw_path"]).read_bytes()
        if _sha(raw) != record["sha256"]:
            raise ValueError("cached raw checksum mismatch")
        return json.loads(gzip.decompress(raw))["result"]

    def _verify_raw(self) -> None:
        """Check every referenced response, including pages of users skipped on resume."""
        directory = (self.run_dir / "responses").resolve()
        for record in self.checkpoint["requests"]:
            path = (self.run_dir / record["raw_path"]).resolve()
            if not path.is_relative_to(directory):
                raise ValueError("raw response path escapes responses directory")
            try:
                raw = path.read_bytes()
            except OSError as error:
                raise ValueError(f"missing/unreadable raw response: {record['request_id']}") from error
            if _sha(raw) != record["sha256"]:
                raise ValueError(f"raw checksum mismatch: {record['request_id']}")
            try:
                body = gzip.decompress(raw)
            except (OSError, EOFError) as error:
                raise ValueError("raw gzip is invalid") from error
            if _sha(body) != record["body_sha256"]:
                raise ValueError("raw body checksum mismatch")
            if record["outcome"] == "ok":
                try:
                    payload = json.loads(body)
                except ValueError as error:
                    raise ValueError("successful raw response is not JSON") from error
                if not isinstance(payload, dict) or payload.get("status") != "OK" or "result" not in payload:
                    raise ValueError("successful raw API envelope is invalid")

    def request(self, method: str, params: dict, *, cache: bool = False) -> object:
        if method not in ALLOWED_METHODS or set(params) - {"handle", "contestId", "gym", "from", "count"}:
            raise ValueError("only scoped anonymous methods/params are allowed")
        if method == "user.status" and cache:
            raise ValueError("submission pages must be freshly reconciled")
        key = _sha(_json_bytes([method, params]))
        if cache and key in self.checkpoint["cache"]:
            return self._read_record(self.checkpoint["cache"][key])
        last_error = "request not attempted"
        for attempt in range(1, self.config.max_attempts + 1):
            self._budget()
            delay = max(0, self.last_request + self.config.min_interval_seconds - self.monotonic())
            self.sleep(delay)
            self._budget()
            self.last_request = self.monotonic()
            started_at = _utc()
            status_code, body, payload = None, b"", None
            outcome, permanent = "network_error", False
            try:
                response = self.client.get(API_ROOT + method, params=params,
                                           timeout=self.config.timeout_seconds)
                status_code, body = response.status_code, response.content
                if response.status_code != 200:
                    outcome = "http_error"
                    last_error = f"HTTP {status_code}"
                    permanent = 400 <= status_code < 500 and status_code not in (408, 429)
                else:
                    try:
                        payload = response.json()
                    except ValueError:
                        outcome, last_error = "invalid_json", "response is not JSON"
                    else:
                        if not isinstance(payload, dict) or payload.get("status") not in {"OK", "FAILED"}:
                            outcome, last_error = "invalid_payload", "invalid API envelope"
                        elif payload["status"] == "FAILED":
                            outcome = "api_failed"
                            last_error = str(payload.get("comment", "FAILED"))
                            permanent = "not found" in last_error.lower() or "invalid handle" in last_error.lower()
                        elif "result" not in payload:
                            outcome, last_error = "invalid_payload", "OK without result"
                        else:
                            outcome = "ok"
            except httpx.RequestError as error:
                last_error = f"{type(error).__name__}: {error}"
            identifier = uuid4().hex
            directory = self.run_dir / "responses"
            directory.mkdir(exist_ok=True)
            relative_path = f"responses/{identifier}.json.gz"
            compressed = gzip.compress(body, mtime=0)
            with (self.run_dir / relative_path).open("xb") as stream:
                stream.write(compressed)
            record = {
                "request_id": identifier, "method": method, "params": dict(params),
                "url": str(httpx.URL(API_ROOT + method, params=params)),
                "attempt": attempt, "started_at": started_at, "received_at": _utc(),
                "elapsed_seconds": self.monotonic() - self.last_request,
                "http_status": status_code, "outcome": outcome,
                "error": None if outcome == "ok" else last_error,
                "raw_path": relative_path, "sha256": _sha(compressed), "body_sha256": _sha(body),
            }
            self.checkpoint["requests"].append(record)
            if outcome == "ok" and cache:
                self.checkpoint["cache"][key] = record
            self._save()
            if outcome == "ok":
                return payload["result"]
            if permanent:
                break
            if attempt < self.config.max_attempts:
                self.sleep(min(2 ** (attempt - 1), 30))
        raise CollectionError(f"{method}: {last_error}")

    def scan_user(self, handle: str) -> dict:
        previous_state = self.checkpoint["users"].get(handle)
        if previous_state and previous_state["status"] == "complete":
            return previous_state
        state = {
            "status": "running", "observed_ids": list(previous_state["observed_ids"]) if previous_state else [],
            "verified_ids": [], "warnings": list(previous_state["warnings"]) if previous_state else [],
            "restart_count": previous_state["restart_count"] + 1 if previous_state else 0,
            "scans": list(previous_state["scans"]) if previous_state else [],
        }
        self.checkpoint["users"][handle] = state
        self._save()
        observed = set(state["observed_ids"])
        previous_scan = None
        try:
            for _ in range(self.config.max_scans):
                ids, previous_page, valid, reached_end = [], None, True, False
                scan_records = []
                offset = 1
                for _ in range(self.config.max_pages_per_scan):
                    page = self.request("user.status", {"handle": handle, "from": offset,
                                                         "count": self.config.page_size})
                    if not isinstance(page, list) or any(not isinstance(row, dict) or type(row.get("id")) is not int for row in page):
                        raise CollectionError("invalid submission page schema")
                    page_ids = [row["id"] for row in page]
                    scan_records.append(self.checkpoint["requests"][-1]["request_id"])
                    if page_ids != sorted(set(page_ids), reverse=True):
                        valid = False
                        state["warnings"].append("submission_order_invalid")
                    if previous_page is not None:
                        # A static full scan must repeat precisely the overlap at the boundary.
                        if page_ids[:self.config.overlap] != previous_page[-self.config.overlap:]:
                            valid = False
                            state["warnings"].append("page_boundary_mismatch")
                    observed.update(page_ids)
                    ids.extend(page_ids if previous_page is None else page_ids[self.config.overlap:])
                    state["observed_ids"] = sorted(observed, reverse=True)
                    self._save()
                    if not valid:
                        break
                    if len(page_ids) < self.config.page_size:
                        reached_end = True
                        break
                    previous_page = page_ids
                    offset += self.config.page_size - self.config.overlap
                state["scans"].append({"request_ids": scan_records, "valid_boundaries": valid,
                                       "reached_end": reached_end, "unique_count": len(set(ids)),
                                       "ids_sha256": _sha(_json_bytes(ids))})
                if valid and reached_end and previous_scan == ids:
                    state["verified_ids"] = ids
                    state["status"] = "complete"
                    state["warnings"] = sorted(set(state["warnings"]))
                    self._save()
                    return state
                if previous_scan is not None and previous_scan != ids:
                    state["warnings"].append("scan_changed")
                previous_scan = ids if valid and reached_end else None
                self._save()
            state["warnings"].append("stable_complete_history_not_verified")
        except CollectionError as error:
            state["warnings"].append(str(error))
        finally:
            if state["status"] != "complete":
                state["status"] = "partial"
                state["warnings"] = sorted(set(state["warnings"]))
                self._save()
        return state

    def _sample(self) -> list[str]:
        if self.checkpoint["sampling"]:
            return self.checkpoint["sampling"]["selected_handles"]
        rows = self.request("contest.ratingChanges", {"contestId": self.config.sampling_contest_id}, cache=True)
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("handle"), str) for row in rows):
            raise CollectionError("invalid sampling population schema")
        population = sorted({row["handle"] for row in rows})
        if len(population) < self.config.sample_size:
            raise CollectionError("sampling population smaller than requested sample")
        handles = random.Random(self.config.seed).sample(population, self.config.sample_size)
        self.checkpoint["sampling"] = {
            "method": "seeded_uniform_from_contest_ratingChanges", "seed": self.config.seed,
            "contest_id": self.config.sampling_contest_id, "population_size": len(population),
            "population_sha256": _sha(_json_bytes(population)), "selected_handles": handles,
            "scope": "development_smoke_only; contest-participant and current-visibility selection bias",
        }
        self._save()
        return handles

    def _provenance(self) -> dict:
        root = Path(__file__).resolve().parents[3]
        def git(*arguments):
            result = subprocess.run(["git", *arguments], cwd=root, capture_output=True, text=True)
            return result.stdout.strip() if result.returncode == 0 else "unavailable"
        paths = [*root.glob("src/**/*.py"), *root.glob("tests/**/*.py"), *root.glob("configs/**/*.yaml")]
        return {
            "code_revision": git("rev-parse", "HEAD"), "code_dirty": bool(git("status", "--porcelain")),
            "source_sha256": {str(path.relative_to(root)).replace("\\", "/"): _sha(path.read_bytes()) for path in sorted(paths)},
            "lockfile_sha256": _sha((root / "uv.lock").read_bytes()),
            "python": sys.version.split()[0], "dependencies": {name: version(name) for name in ("httpx", "PyYAML")},
            "collector_policy": "p02-overlap-two-stable-full-scans-v2",
            "api_documentation": ["https://codeforces.com/apiHelp", "https://codeforces.com/apiHelp/methods",
                                  "https://codeforces.com/apiHelp/objects"],
        }

    def _collect_user(self, handle: str) -> None:
        rating = self.request("user.rating", {"handle": handle}, cache=True)
        if not isinstance(rating, list):
            raise CollectionError("invalid rating history schema")
        state = self.scan_user(handle)
        if state["status"] != "complete":
            raise CollectionError(f"{handle}: history not verified complete")

    def _completion_status(self) -> str:
        return "complete"

    def _publication_details(self) -> dict:
        return {}

    def run(self) -> RawManifest:
        lock = self.run_dir / "writer.lock"
        try:
            stream = lock.open("x", encoding="utf-8")
        except FileExistsError as error:
            raise ValueError("another writer or stale writer.lock; verify no active collector before recovery") from error
        try:
            with stream:
                stream.write(_utc())
            # Re-read under lock so an earlier Collector instance cannot resume stale state.
            self.checkpoint = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
            self._validate_checkpoint()
            self._verify_raw()
            self.checkpoint["status"] = "running"
            self._save()
            try:
                handles = self._sample()
                catalog = self.request("problemset.problems", {}, cache=True)
                contests = self.request("contest.list", {"gym": "false"}, cache=True)
                if not isinstance(catalog, dict) or not isinstance(catalog.get("problems"), list) or not isinstance(contests, list):
                    raise CollectionError("invalid catalog/contest schema")
                for handle in handles:
                    self._collect_user(handle)
                self.checkpoint["status"] = self._completion_status()
            except (CollectionError, KeyboardInterrupt) as error:
                self.checkpoint["status"] = "partial" if self.checkpoint["requests"] else "failed"
                self.checkpoint["errors"].append({"at": _utc(), "message": str(error) or "interrupted"})
            self._verify_raw()
            identifier = uuid4().hex
            path = self.run_dir / f"manifest-{identifier}.json"
            report = {
                "schema_version": "0.1", "manifest_id": identifier, "run_id": self.config.run_id,
                "status": self.checkpoint["status"], "started_at": self.checkpoint["started_at"],
                "created_at": _utc(), "config_hash": self.config_hash, "config": self.config.to_dict(),
                "requests": self.checkpoint["requests"], "request_count": len(self.checkpoint["requests"]),
                "users": self.checkpoint["users"], "sampling": self.checkpoint["sampling"],
                "errors": self.checkpoint["errors"], "provenance": self._provenance(),
                "elapsed_seconds_this_invocation": self.monotonic() - self.started,
                "research_gate": "PENDING",
                "raw_integrity_verified": True,
                "limitations": ["complete means observed scope and two stable ID scans, not guaranteed platform history",
                                "metadata/verdict observed at crawl time; historical availability not established",
                                "max_requests is cumulative; max_elapsed_seconds is per invocation",
                                "no training, evaluation, source code or statement collection"],
            }
            report.update(self._publication_details())
            with path.open("xb") as output:
                output.write(_json_bytes(report))
            self.checkpoint["latest_manifest"] = path.name
            self._save()
            unique = len({identifier for user in report["users"].values() for identifier in user["observed_ids"]})
            return RawManifest(identifier, self.config.run_id, report["status"], path,
                               self.config_hash, report["request_count"], unique)
        finally:
            lock.unlink()


def collect(config_path: Path) -> RawManifest:
    config = PilotConfig.from_path(config_path)
    with httpx.Client(headers={"User-Agent": "PERS-academic-pilot/0.1"}, follow_redirects=False) as client:
        return Collector(config, client=client).run()
