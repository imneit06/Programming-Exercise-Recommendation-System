"""Small provenance contract; data views and labels belong to later phases."""

from dataclasses import dataclass, fields
from datetime import datetime, timedelta
import re
from types import MappingProxyType
from typing import Mapping
from pathlib import Path


def require_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def utc_datetime(value: object, name: str) -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"{name} must be an ISO 8601 UTC timestamp") from error
    if not isinstance(value, datetime) or value.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must have an explicit UTC timezone")
    return value


@dataclass(frozen=True)
class RawManifest:
    """Reference to an immutable crawl report; request records live in its JSON."""

    manifest_id: str
    run_id: str
    status: str
    manifest_path: Path
    config_hash: str
    request_count: int
    unique_submissions: int

    def __post_init__(self) -> None:
        require_text(self.manifest_id, "manifest_id")
        require_text(self.run_id, "run_id")
        if self.status not in {"running", "complete", "partial", "failed"}:
            raise ValueError("invalid raw manifest status")
        if not re.fullmatch(r"[0-9a-f]{64}", self.config_hash):
            raise ValueError("config_hash must be a SHA-256 hex digest")
        for name in ("request_count", "unique_submissions"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")


@dataclass(frozen=True)
class SnapshotManifest:
    manifest_id: str
    schema_version: str
    snapshot_id: str
    cutoff: datetime
    policy_versions: Mapping[str, str]
    config_hash: str
    code_revision: str

    def __post_init__(self) -> None:
        for name in ("manifest_id", "schema_version", "snapshot_id", "code_revision"):
            require_text(getattr(self, name), name)
        object.__setattr__(self, "cutoff", utc_datetime(self.cutoff, "cutoff"))
        if not isinstance(self.config_hash, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", self.config_hash):
            raise ValueError("config_hash must be a SHA-256 hex digest")
        if not isinstance(self.policy_versions, Mapping) or not self.policy_versions:
            raise ValueError("policy_versions must contain named policy versions")
        versions = dict(self.policy_versions)
        for key, value in versions.items():
            require_text(key, "policy_versions key")
            require_text(value, "policy_versions value")
        object.__setattr__(self, "policy_versions", MappingProxyType(versions))

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "SnapshotManifest":
        if not isinstance(data, Mapping):
            raise ValueError("manifest must be a mapping")
        expected = {field.name for field in fields(cls)}
        missing = expected - data.keys()
        unknown = data.keys() - expected
        if missing:
            raise ValueError(f"missing manifest fields: {', '.join(sorted(missing))}")
        if unknown:
            raise ValueError(f"unknown manifest fields: {', '.join(sorted(unknown))}")
        return cls(**data)

    def to_dict(self) -> dict[str, object]:
        return {
            "manifest_id": self.manifest_id,
            "schema_version": self.schema_version,
            "snapshot_id": self.snapshot_id,
            "cutoff": self.cutoff.isoformat().replace("+00:00", "Z"),
            "policy_versions": dict(self.policy_versions),
            "config_hash": self.config_hash,
            "code_revision": self.code_revision,
        }
