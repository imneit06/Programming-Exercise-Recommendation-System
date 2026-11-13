"""BPR-MF baseline (Architecture 10.1): CPU `implicit` Bayesian Personalized Ranking on binary train interactions.

Positives are the distinct (user, problem) pairs with an Accepted verdict on train-eligible events of the as-of view
(the same events as Popularity); repeated Accepted adds no weight. The trainer takes no labels: negatives come only
from the backend's own sampling over this train matrix with verify_negative_samples=True, never from later Accepted.
factors, regularization, learning_rate, iterations and num_threads come from a required config (no defaults); factors,
regularization and learning_rate are fixed by the declared grid in Architecture 11.6, not here.

Scores are raw ranking scores (user factors . item factors, including the backend's bias column), not probabilities.
Cold item (no train positive): never a random or popularity score; it gets a fixed floor strictly below every warm
candidate of the same user, so it always ranks below them (user decision, 2026-11-13). User without a
factor: the optional fallback scorer answers the whole list with sources prefixed 'user_fallback_', otherwise the
scores are missing ('user_no_embedding'). No CF normalisation here.
"""
from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import duckdb
import implicit
from implicit.cpu.bpr import BayesianPersonalizedRanking
import numpy as np
from scipy.sparse import csr_matrix
import yaml

from pers.core.contracts import AsOfDataset
from pers.models.base import ModelBundle, Scorer
from pers.recommendation.candidates import _read_view

SOURCE = 'bpr'
COLD_ITEM = 'cold_item'
NO_EMBEDDING = 'user_no_embedding'
USER_FALLBACK = 'user_fallback_'
COLD_FLOOR_GAP = 1.0  # cold score = min raw score of the user's warm candidates - this gap (0.0 without warm ones)
INT_KEYS = ('factors', 'iterations', 'num_threads')
FLOAT_KEYS = ('regularization', 'learning_rate')


def _load_config(config_path: Path) -> dict:
    config = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    if not isinstance(config, dict) or config.get('schema_version') != '0.1' or set(config) != {'schema_version', 'bpr'}:
        raise ValueError('invalid bpr config fields')
    bpr = config['bpr']
    if not isinstance(bpr, dict) or set(bpr) != set(INT_KEYS + FLOAT_KEYS):
        raise ValueError('invalid bpr fields')
    for name in INT_KEYS:
        if isinstance(bpr[name], bool) or not isinstance(bpr[name], int) or bpr[name] <= 0:
            raise ValueError(f'invalid bpr config {name}')
    for name in FLOAT_KEYS:
        value = bpr[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f'invalid bpr config {name}')
    return bpr


def _interaction_matrix(as_of: AsOfDataset) -> tuple[csr_matrix, dict[str, int], dict[str, int]]:
    """Binary users x items matrix over users/items with at least one train positive; indexes follow sorted IDs."""
    with duckdb.connect() as db:
        pairs = db.execute("SELECT DISTINCT user_id, problem_id FROM read_parquet(?) "
                           "WHERE train_activity_eligible AND verdict = 'OK' ORDER BY user_id, problem_id",
                           [str(as_of.views['events'])]).fetchall()
    if not pairs:
        raise ValueError('no train positives in the as-of events view')
    user_index = {user: row for row, user in enumerate(sorted({user for user, _ in pairs}))}
    item_index = {item: col for col, item in enumerate(sorted({item for _, item in pairs}))}
    matrix = csr_matrix((np.ones(len(pairs), dtype=np.float32),
                         ([user_index[user] for user, _ in pairs], [item_index[item] for _, item in pairs])),
                        shape=(len(user_index), len(item_index)))
    return matrix, user_index, item_index


@dataclass(frozen=True, eq=False)
class BprScorer:
    user_factors: np.ndarray  # read-only; the backend's layout, bias column included
    item_factors: np.ndarray
    user_index: Mapping[str, int]
    item_index: Mapping[str, int]
    fallback: Scorer | None

    def score(self, user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]:
        row = self.user_index.get(user_id)
        if row is None:
            if self.fallback is None:
                return {problem_id: (None, NO_EMBEDDING) for problem_id in candidate_ids}
            return {problem_id: (score, USER_FALLBACK + source)
                    for problem_id, (score, source) in self.fallback.score(user_id, candidate_ids).items()}
        cols = [self.item_index.get(problem_id) for problem_id in candidate_ids]
        warm = [(problem_id, col) for problem_id, col in zip(candidate_ids, cols) if col is not None]
        raw = (self.item_factors[np.array([col for _, col in warm], dtype=np.intp)] @ self.user_factors[row]).tolist()
        out = {problem_id: (score, SOURCE) for (problem_id, _), score in zip(warm, raw)}
        floor = min(raw) - COLD_FLOOR_GAP if raw else 0.0
        return {problem_id: out.get(problem_id, (floor, COLD_ITEM)) for problem_id in candidate_ids}


def train_bpr(as_of: AsOfDataset, config_path: Path, seed: int, model_id: str = 'bpr',
              fallback: Scorer | None = None) -> ModelBundle:
    _read_view(as_of, include_events=False)  # fails closed on a mismatched view or any future event
    config = _load_config(config_path)
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError('seed must be a non-negative integer')
    matrix, user_index, item_index = _interaction_matrix(as_of)
    model = BayesianPersonalizedRanking(
        factors=config['factors'], learning_rate=float(config['learning_rate']),
        regularization=float(config['regularization']), iterations=config['iterations'],
        num_threads=config['num_threads'], verify_negative_samples=True, random_state=seed)
    model.fit(matrix, show_progress=False)
    factors = []
    for array in (model.user_factors, model.item_factors):
        array = np.array(array)  # own copy, frozen below
        array.setflags(write=False)
        factors.append(array)
    user_index, item_index = MappingProxyType(user_index), MappingProxyType(item_index)
    artifacts = {'bpr': MappingProxyType(dict(config)), 'seed': seed, 'num_threads': config['num_threads'],
                 'implicit_version': implicit.__version__, 'verify_negative_samples': True,
                 'matrix_shape': matrix.shape, 'matrix_nnz': matrix.nnz, 'user_index': user_index,
                 'item_index': item_index, 'has_user_fallback': fallback is not None}
    return ModelBundle(model_id, 'bpr', as_of.cutoff, as_of.snapshot_id, as_of.view_id, SOURCE,
                       BprScorer(factors[0], factors[1], user_index, item_index, fallback), artifacts)
