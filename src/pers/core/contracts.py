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


@dataclass(frozen=True)
class AsOfDataset:
    """Only cutoff-bounded views; no label or unfiltered snapshot input."""

    view_id: str
    snapshot_id: str
    cutoff: datetime
    observed_through: datetime
    policy_versions: Mapping[str, str]
    views: Mapping[str, Path]

    def __post_init__(self) -> None:
        require_text(self.view_id, 'view_id')
        require_text(self.snapshot_id, 'snapshot_id')
        object.__setattr__(self, 'cutoff', utc_datetime(self.cutoff, 'cutoff'))
        object.__setattr__(self, 'observed_through', utc_datetime(self.observed_through, 'observed_through'))
        versions = dict(self.policy_versions)
        if versions.get('evidence') != 'temporal-evidence-v1':
            raise ValueError('unsupported as-of evidence policy')
        for key, value in versions.items():
            require_text(key, 'policy name')
            require_text(value, 'policy version')
        if set(self.views) != {'events', 'problems', 'contests'}:
            raise ValueError('as-of views must be events/problems/contests only')
        paths = {key: Path(value) for key, value in self.views.items()}
        if len({path.parent.resolve() for path in paths.values()}) != 1:
            raise ValueError('as-of views must share a published directory')
        object.__setattr__(self, 'policy_versions', MappingProxyType(versions))
        object.__setattr__(self, 'views', MappingProxyType(paths))


@dataclass(frozen=True)
class TemporalAudit:
    audit_id: str
    view_id: str
    cutoff: datetime
    report_path: Path

    def __post_init__(self) -> None:
        require_text(self.audit_id, 'audit_id')
        require_text(self.view_id, 'view_id')
        object.__setattr__(self, 'cutoff', utc_datetime(self.cutoff, 'cutoff'))
        object.__setattr__(self, 'report_path', Path(self.report_path))


@dataclass(frozen=True)
class CandidateSet:
    candidate_set_id: str
    user_id: str
    view_id: str
    snapshot_id: str
    cutoff: datetime
    problem_ids: tuple[str, ...]
    sensitivity_problem_ids: tuple[str, ...]
    exclusion_reasons: Mapping[str, str]
    counts: Mapping[str, int]

    def __post_init__(self) -> None:
        for name in ('candidate_set_id', 'user_id', 'view_id', 'snapshot_id'):
            require_text(getattr(self, name), name)
        object.__setattr__(self, 'cutoff', utc_datetime(self.cutoff, 'cutoff'))
        ids, sensitivity = tuple(self.problem_ids), tuple(self.sensitivity_problem_ids)
        if len(ids) != len(set(ids)) or len(sensitivity) != len(set(sensitivity)) or not set(sensitivity) <= set(ids):
            raise ValueError('invalid candidate IDs')
        object.__setattr__(self, 'problem_ids', ids)
        object.__setattr__(self, 'sensitivity_problem_ids', sensitivity)
        object.__setattr__(self, 'exclusion_reasons', MappingProxyType(dict(self.exclusion_reasons)))
        object.__setattr__(self, 'counts', MappingProxyType(dict(self.counts)))


@dataclass(frozen=True)
class LabelSet:
    """Evaluator/audit labels only; never a trainer/scorer input."""

    label_set_id: str
    candidate_set_id: str
    user_id: str
    cutoff: datetime
    window_end: datetime
    problem_ids: tuple[str, ...]
    sensitivity_problem_ids: tuple[str, ...]
    exclusion_reasons: Mapping[str, str]

    def __post_init__(self) -> None:
        for name in ('label_set_id', 'candidate_set_id', 'user_id'):
            require_text(getattr(self, name), name)
        for name in ('cutoff', 'window_end'):
            object.__setattr__(self, name, utc_datetime(getattr(self, name), name))
        if self.window_end <= self.cutoff:
            raise ValueError('label window must end after cutoff')
        ids, sensitivity = tuple(self.problem_ids), tuple(self.sensitivity_problem_ids)
        if len(ids) != len(set(ids)) or not set(sensitivity) <= set(ids):
            raise ValueError('invalid label IDs')
        object.__setattr__(self, 'problem_ids', ids)
        object.__setattr__(self, 'sensitivity_problem_ids', sensitivity)
        object.__setattr__(self, 'exclusion_reasons', MappingProxyType(dict(self.exclusion_reasons)))


@dataclass(frozen=True)
class PilotReport:
    report_id: str
    snapshot_id: str
    scope: str
    report_path: Path

    def __post_init__(self) -> None:
        for name in ('report_id','snapshot_id','scope'):
            require_text(getattr(self,name),name)
        object.__setattr__(self,'report_path',Path(self.report_path))


@dataclass(frozen=True)
class GateDecision:
    status: str
    reasons: tuple[str,...]
    main_experiment_allowed: bool = False

    def __post_init__(self) -> None:
        if self.status not in {'PENDING','REVIEW_REQUIRED','PASS'}:
            raise ValueError('invalid Gate status')
        if self.main_experiment_allowed and self.status!='PASS':
            raise ValueError('main experiment cannot run before Gate PASS')
        object.__setattr__(self,'reasons',tuple(self.reasons))


@dataclass(frozen=True)
class ValidationFeatures:
    """The only context supplied to Validation training/profile/ranking callbacks.

    No unfiltered history, label payloads or evaluator paths are exposed here.
    """
    context_id: str
    freeze_id: str
    protocol_version: str
    as_of: AsOfDataset
    user_ids: tuple[str, ...]
    policy_versions: Mapping[str, str]

    def __post_init__(self) -> None:
        if not isinstance(self.context_id, str) or not re.fullmatch('[0-9a-f]{64}', self.context_id):
            raise ValueError('invalid feature context ID')
        require_text(self.freeze_id, 'freeze_id')
        require_text(self.protocol_version, 'protocol_version')
        if not isinstance(self.as_of, AsOfDataset):
            raise ValueError('features require a cutoff-only AsOfDataset')
        users = tuple(self.user_ids)
        if not users or len(set(users)) != len(users):
            raise ValueError('feature cohort must be nonempty and unique')
        for user in users:
            require_text(user, 'user_id')
        object.__setattr__(self, 'user_ids', users)
        object.__setattr__(self, 'policy_versions', MappingProxyType(dict(self.policy_versions)))
