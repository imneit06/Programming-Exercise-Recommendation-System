"""Popularity baseline (Architecture 10.1): distinct train-eligible users with an Accepted on the problem.

Reads only the as-of events view; never solvedCount, current metadata or future labels.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

import duckdb

from pers.core.contracts import AsOfDataset
from pers.models.base import ModelBundle
from pers.recommendation.candidates import _read_view

SOURCE = 'popularity'


@dataclass(frozen=True)
class PopularityScorer:
    counts: Mapping[str, int]

    def score(self, user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]:
        return {problem_id: (float(self.counts.get(problem_id, 0)), SOURCE) for problem_id in candidate_ids}


def train_popularity(as_of: AsOfDataset, model_id: str = 'popularity') -> ModelBundle:
    _read_view(as_of, include_events=False)  # fails closed on a mismatched view or any future event
    with duckdb.connect() as db:
        rows = db.execute("SELECT problem_id, count(DISTINCT user_id) FROM read_parquet(?) "
                          "WHERE train_activity_eligible AND verdict = 'OK' GROUP BY problem_id",
                          [str(as_of.views['events'])]).fetchall()
    counts = MappingProxyType(dict(rows))
    return ModelBundle(model_id, 'popularity', as_of.cutoff, as_of.snapshot_id, as_of.view_id, SOURCE,
                       PopularityScorer(counts), {'scored_problems': len(counts)})
