"""Small provenance contract; data views and labels belong to later phases."""

from dataclasses import dataclass, fields
from datetime import datetime, timedelta
import math
import re
from types import MappingProxyType
from typing import Mapping
from pathlib import Path


# Shared MVP limit; ranking metrics use the reviewed top-10 protocol.
MAX_RECOMMENDATIONS = 10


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
        unique_ids = set(ids)
        if len(ids) != len(unique_ids):
            raise ValueError('invalid candidate IDs')
        if sensitivity is not ids:
            unique_sensitivity = set(sensitivity)
            if len(sensitivity) != len(unique_sensitivity) or not unique_sensitivity <= unique_ids:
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
class TagSkill:
    """Smoothed per-tag proficiency; `sufficient` is False when evidence weight is below the threshold."""

    value: float
    evidence_weight: float
    sufficient: bool

    def __post_init__(self) -> None:
        for name in ('value', 'evidence_weight'):
            if isinstance(getattr(self, name), bool) or not math.isfinite(getattr(self, name)):
                raise ValueError(f'{name} must be a finite number')
        if self.evidence_weight < 0 or not isinstance(self.sufficient, bool):
            raise ValueError('invalid tag skill')


@dataclass(frozen=True)
class UserProfile:
    """Cutoff-only proficiency, skills and topic preferences; unknown values are None/empty, never zero."""

    user_id: str
    cutoff: datetime
    global_proficiency: float | None
    skills: Mapping[str, TagSkill]
    topic_preferences: Mapping[str, float]
    evidence_counts: Mapping[str, int]
    missing_flags: frozenset[str]
    estimator_version: str
    estimator_params: Mapping[str, object]
    source: Mapping[str, str]

    def __post_init__(self) -> None:
        require_text(self.user_id, 'user_id')
        require_text(self.estimator_version, 'estimator_version')
        object.__setattr__(self, 'cutoff', utc_datetime(self.cutoff, 'cutoff'))
        if self.global_proficiency is not None and (isinstance(self.global_proficiency, bool)
                or not math.isfinite(self.global_proficiency)):
            raise ValueError('global_proficiency must be a finite number or None')
        skills = dict(self.skills)
        if skills and self.global_proficiency is None:
            raise ValueError('skills require a global proficiency')
        for tag, skill in skills.items():
            require_text(tag, 'skill tag')
            if not isinstance(skill, TagSkill):
                raise ValueError('skills must be TagSkill records')
        preferences = dict(self.topic_preferences)
        for tag, share in preferences.items():
            require_text(tag, 'preference tag')
            if isinstance(share, bool) or not math.isfinite(share) or share <= 0:
                raise ValueError('topic preference shares must be positive')
        if preferences and not math.isclose(sum(preferences.values()), 1.0, abs_tol=1e-9):
            raise ValueError('topic preferences must sum to 1')
        counts = dict(self.evidence_counts)
        for name, count in counts.items():
            require_text(name, 'evidence count name')
            if type(count) is not int or count < 0:
                raise ValueError('evidence counts must be nonnegative integers')
        flags = frozenset(self.missing_flags)
        for flag in flags:
            require_text(flag, 'missing flag')
        source = dict(self.source)
        if set(source) != {'view_id', 'snapshot_id'}:
            raise ValueError('source must name view_id and snapshot_id')
        for key, value in source.items():
            require_text(value, key)
        object.__setattr__(self, 'skills', MappingProxyType(skills))
        object.__setattr__(self, 'topic_preferences', MappingProxyType(preferences))
        object.__setattr__(self, 'evidence_counts', MappingProxyType(counts))
        object.__setattr__(self, 'missing_flags', flags)
        object.__setattr__(self, 'estimator_params', MappingProxyType(dict(self.estimator_params)))
        object.__setattr__(self, 'source', MappingProxyType(source))


def _finite_number(value: object, name: str, allow_none: bool = False) -> None:
    if value is None and allow_none:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')


def _count(value: object, name: str) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f'{name} must be a nonnegative integer')


@dataclass(frozen=True)
class RankedItem:
    """One ranked candidate. rating/tags come from the as-of problems view so evaluation needs no metadata."""

    problem_id: str
    score: float | None
    score_source: str
    rating: int | None
    tags: tuple[str, ...]

    def __post_init__(self) -> None:
        require_text(self.problem_id, 'problem_id')
        require_text(self.score_source, 'score_source')
        _finite_number(self.score, 'score', allow_none=True)
        if self.rating is not None and type(self.rating) is not int:
            raise ValueError('rating must be an integer or None')
        tags = tuple(self.tags)
        for tag in tags:
            require_text(tag, 'tag')
        object.__setattr__(self, 'tags', tags)


@dataclass(frozen=True)
class RankedList:
    """Items in rank order (index 0 is rank 1); no length cap and no padding."""

    user_id: str
    candidate_set_id: str
    items: tuple[RankedItem, ...]

    def __post_init__(self) -> None:
        require_text(self.user_id, 'user_id')
        require_text(self.candidate_set_id, 'candidate_set_id')
        items = tuple(self.items)
        if not all(isinstance(entry, RankedItem) for entry in items):
            raise ValueError('items must be RankedItem records')
        if len({entry.problem_id for entry in items}) != len(items):
            raise ValueError('ranked list repeats a problem')
        object.__setattr__(self, 'items', items)


@dataclass(frozen=True)
class UserEvaluation:
    """Per-user metrics. Optional trailing metrics may be absent in a legacy record.

    item_gaps holds (problem_id, signed gap or None) for the scored top-k items in rank order;
    an item is valid only when both its rating and the reference proficiency are known.
    """

    user_id: str
    candidate_set_id: str
    list_length: int
    positives: int
    recall: float | None
    ndcg: float | None
    item_gaps: tuple[tuple[str, float | None], ...]
    valid_items: int
    missing_items: int
    uncertain_items: int
    band_ratio: float | None
    precision: float | None = None  # optional for legacy records; new evaluators use hits/10
    hit: int | None = None  # 1 iff at least one relevant item occurs in top 10
    reciprocal_rank: float | None = None  # first hit only, 0 for a labelled miss

    def __post_init__(self) -> None:
        require_text(self.user_id, 'user_id')
        require_text(self.candidate_set_id, 'candidate_set_id')
        gaps = tuple((problem_id, gap) for problem_id, gap in self.item_gaps)
        for problem_id, gap in gaps:
            require_text(problem_id, 'problem_id')
            _finite_number(gap, 'gap', allow_none=True)
        for name in ('list_length', 'positives', 'valid_items', 'missing_items', 'uncertain_items'):
            _count(getattr(self, name), name)
        if (len(gaps) != self.list_length or self.valid_items != sum(gap is not None for _, gap in gaps)
                or self.valid_items + self.missing_items != self.list_length
                or self.uncertain_items > self.valid_items):
            raise ValueError('inconsistent item counts')
        for name in ('recall', 'ndcg', 'band_ratio', 'precision'):
            value = getattr(self, name)
            _finite_number(value, name, allow_none=True)
            if value is not None and not 0 <= value <= 1:
                raise ValueError(f'{name} must be within [0, 1]')
        if self.precision is not None and (not self.positives or self.precision>min(self.list_length,self.positives,MAX_RECOMMENDATIONS)/MAX_RECOMMENDATIONS):
            raise ValueError('precision must use a labelled user and fixed top-10 denominator')
        if (self.hit is None) != (self.reciprocal_rank is None):
            raise ValueError('hit and reciprocal_rank must be present together')
        if self.hit is not None:
            _finite_number(self.reciprocal_rank, 'reciprocal_rank')
            if (not self.positives or type(self.hit) is not int or self.hit not in (0,1)
                    or not 0<=self.reciprocal_rank<=1
                    or bool(self.hit)!=(self.reciprocal_rank>0) or self.recall is None
                    or bool(self.hit)!=(self.recall>0)):
                raise ValueError('first-hit metrics require labelled users and consistent hit status')
            if self.hit:
                rank=round(1/self.reciprocal_rank)
                if not 1<=rank<=min(self.list_length,MAX_RECOMMENDATIONS) or not math.isclose(self.reciprocal_rank,1/rank,abs_tol=1e-12):
                    raise ValueError('reciprocal_rank must describe a rank within top 10')
        if ((self.recall is None) != (self.positives == 0) or (self.ndcg is None) != (self.positives == 0)
                or (self.band_ratio is None) != (self.valid_items == 0)):
            raise ValueError('metric availability does not match its denominator')
        object.__setattr__(self, 'item_gaps', gaps)


@dataclass(frozen=True)
class EvaluationReport:
    """Offline evaluator output at k; every macro value names its denominator. Metrics describe proxies only."""

    k: int
    challenge_band_low: float
    challenge_band_high: float
    users: tuple[UserEvaluation, ...]
    users_evaluated: int
    ranking_users: int  # users with positives: denominator of all macro ranking metrics
    users_without_labels: int
    macro_recall: float | None
    macro_ndcg: float | None
    band_ratio_users: int  # users with a defined ratio: denominator of macro_band_ratio
    users_with_na_ratio: int
    macro_band_ratio: float | None
    gap_mean: float | None
    gap_quantiles: Mapping[float, float] | None  # pooled over all valid items
    total_items: int
    valid_items: int
    missing_items: int
    uncertain_items: int
    short_lists: int  # lists with fewer than k items; never padded
    macro_precision: float | None = None  # optional for legacy reports
    macro_hit_rate: float | None = None  # optional for legacy reports
    macro_mrr: float | None = None

    def __post_init__(self) -> None:
        if type(self.k) is not int or self.k < 1:
            raise ValueError('k must be a positive integer')
        _finite_number(self.challenge_band_low, 'challenge_band_low')
        _finite_number(self.challenge_band_high, 'challenge_band_high')
        if self.challenge_band_low > self.challenge_band_high:
            raise ValueError('challenge band must have low <= high')
        users = tuple(self.users)
        if not all(isinstance(record, UserEvaluation) for record in users):
            raise ValueError('users must be UserEvaluation records')
        if len({record.user_id for record in users}) != len(users):
            raise ValueError('report users must be unique')
        for name in ('users_evaluated', 'ranking_users', 'users_without_labels', 'band_ratio_users',
                     'users_with_na_ratio', 'total_items', 'valid_items', 'missing_items', 'uncertain_items',
                     'short_lists'):
            _count(getattr(self, name), name)
        if (self.users_evaluated != len(users) or self.ranking_users + self.users_without_labels != len(users)
                or self.band_ratio_users + self.users_with_na_ratio != len(users)
                or self.valid_items + self.missing_items != self.total_items):
            raise ValueError('inconsistent report counts')
        for name in ('macro_recall', 'macro_ndcg', 'macro_band_ratio', 'gap_mean', 'macro_precision'):
            _finite_number(getattr(self, name), name, allow_none=True)
        if self.macro_precision is not None and (not self.ranking_users or not 0<=self.macro_precision<=1):
            raise ValueError('macro_precision requires labelled users and a value in [0, 1]')
        for name in ('macro_hit_rate','macro_mrr'):
            value=getattr(self,name)
            _finite_number(value,name,allow_none=True)
            if value is not None and (not self.ranking_users or not 0<=value<=1):
                raise ValueError(f'{name} requires labelled users and a value in [0, 1]')
        if self.macro_mrr is not None and self.macro_hit_rate is not None and self.macro_mrr>self.macro_hit_rate+1e-12:
            raise ValueError('macro_mrr cannot exceed macro_hit_rate')
        quantiles = None
        if self.gap_quantiles is not None:
            quantiles = dict(self.gap_quantiles)
            for level, value in quantiles.items():
                _finite_number(level, 'quantile level')
                _finite_number(value, 'gap quantile')
            quantiles = MappingProxyType(quantiles)
        if (self.gap_mean is None) != (quantiles is None) or (self.gap_mean is None) != (self.valid_items == 0):
            raise ValueError('gap statistics must exist exactly when there are valid items')
        object.__setattr__(self, 'users', users)
        object.__setattr__(self, 'gap_quantiles', quantiles)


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


_REQUEST_FILTERS = {'tags', 'rating_min', 'rating_max'}  # same keys build_candidates accepts; values checked there
_RESULT_MODES = {'personalized', 'generic_fallback', 'unavailable_offline'}


@dataclass(frozen=True)
class RecommendationRequest:
    """One internal-user request; handle resolution and filter value checks belong to the service/candidates."""

    user_id: str
    k: int
    filters: Mapping[str, object]
    model_id: str

    def __post_init__(self) -> None:
        require_text(self.user_id, 'user_id')
        require_text(self.model_id, 'model_id')
        if type(self.k) is not int or not 1 <= self.k <= MAX_RECOMMENDATIONS:
            raise ValueError(f'k must be an integer from 1 to {MAX_RECOMMENDATIONS}')
        if not isinstance(self.filters, Mapping) or set(self.filters) - _REQUEST_FILTERS:
            raise ValueError('filters must be a mapping with only tags/rating_min/rating_max')
        object.__setattr__(self, 'filters', MappingProxyType(dict(self.filters)))


@dataclass(frozen=True)
class RecommendationResult:
    """Ranked output of the shared service. Scores are ranking scores, not calibrated probabilities.

    fallback_flags: sorted distinct non-primary score sources of the returned items, plus 'missing_score'.
    """

    status: str
    result_mode: str
    ranked: RankedList
    candidate_count: int
    result_count: int
    model_id: str
    data_cutoff: datetime
    fallback_flags: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.status not in {'ok', 'empty'}:
            raise ValueError('invalid recommendation status')
        if self.result_mode not in _RESULT_MODES:
            raise ValueError('invalid result mode')
        if not isinstance(self.ranked, RankedList):
            raise ValueError('ranked must be a RankedList')
        require_text(self.model_id, 'model_id')
        object.__setattr__(self, 'data_cutoff', utc_datetime(self.data_cutoff, 'data_cutoff'))
        _count(self.candidate_count, 'candidate_count')
        _count(self.result_count, 'result_count')
        if self.result_count != len(self.ranked.items) or self.result_count > min(self.candidate_count, MAX_RECOMMENDATIONS):
            raise ValueError(f'result_count must equal the ranked items and not exceed the candidates or {MAX_RECOMMENDATIONS}')
        if (self.status == 'empty') != (self.result_count == 0):
            raise ValueError("status 'empty' requires, and only allows, an empty list")
        flags = tuple(self.fallback_flags)
        for flag in flags:
            require_text(flag, 'fallback flag')
        if flags != tuple(sorted(set(flags))):
            raise ValueError('fallback_flags must be sorted and distinct')
        object.__setattr__(self, 'fallback_flags', flags)
