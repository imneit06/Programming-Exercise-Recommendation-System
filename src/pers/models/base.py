"""Scorer contract shared by every model (Architecture 4, 10.3).

A scorer sees only cutoff-bounded data fixed when its bundle was built; it never receives labels.
"""
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Mapping, Protocol

from pers.core.contracts import require_text, utc_datetime


class Scorer(Protocol):
    def score(self, user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]:
        """Exactly one (score or None, non-empty score_source) entry per candidate ID.

        A ranking score is not a probability. None means no score is available, never zero. Tie-breaking is
        the service's job, not the scorer's.
        """


@dataclass(frozen=True)
class ModelBundle:
    """A trained scorer plus the provenance needed to refuse use on an incompatible as-of view.

    primary_source is the score_source meaning "the model's own path"; any other source is a fallback.
    artifacts holds audit information (counts, config) only.
    """

    model_id: str
    family: str
    cutoff: datetime
    snapshot_id: str
    view_id: str
    primary_source: str
    scorer: Scorer
    artifacts: Mapping[str, object]

    def __post_init__(self) -> None:
        for name in ('model_id', 'family', 'snapshot_id', 'view_id', 'primary_source'):
            require_text(getattr(self, name), name)
        object.__setattr__(self, 'cutoff', utc_datetime(self.cutoff, 'cutoff'))
        if not callable(getattr(self.scorer, 'score', None)):
            raise ValueError('scorer must provide score(user_id, candidate_ids)')
        if not isinstance(self.artifacts, Mapping):
            raise ValueError('artifacts must be a mapping')
        object.__setattr__(self, 'artifacts', MappingProxyType(dict(self.artifacts)))
