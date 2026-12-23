"""Time-aware BPR-MF: `implicit` 0.7.2 BPR semantics with exponentially decayed sampling of train interactions.

Interactions are the same distinct (user, problem) pairs as the BPR baseline; the age of a pair is the time from its
first train-eligible Accepted to the as-of cutoff. weight_ui = n_u * d_ui / sum_i d_ui with d = 2 ** (-age / half_life),
so every user keeps the total weight n_u. Positives are drawn proportionally to the weights and negatives are the
items of independently drawn entries, i.e. from the item marginal of that same distribution; a negative the user
solved in train skips the sample, as the backend does. half_life None is plain BPR (uniform over entries).

Everything else follows `implicit`: one sample per interaction per iteration, the same initialisation, a fixed user
bias column, a learned item bias and no learning-rate schedule. Single-threaded pure Python; it is not bit-for-bit the
backend (different random streams), so the no-decay run is the control that has to be checked against it.
"""
import math
from types import MappingProxyType

import duckdb
import numpy as np

from pers.models.base import ModelBundle
from pers.models.bpr import SOURCE, BprScorer, _interaction_matrix, _load_config
from pers.models.popularity import SOURCE as POPULARITY_SOURCE, PopularityScorer
from pers.recommendation.candidates import _read_view


def first_accept_entries(as_of):
    """(users, items, ages in days, user_index, item_index), one row per pair, ordered by (user, item)."""
    _, user_index, item_index = _interaction_matrix(as_of)
    with duckdb.connect() as db:
        rows = db.execute("SELECT user_id, problem_id, min(epoch_ms(event_time)) FROM read_parquet(?) "
                          "WHERE train_activity_eligible AND verdict = 'OK' GROUP BY user_id, problem_id "
                          "ORDER BY user_id, problem_id", [str(as_of.views['events'])]).fetchall()
    if any(millis is None for *_, millis in rows):
        raise ValueError('train positive without an event time')
    cutoff = as_of.cutoff.timestamp()
    ages = np.array([(cutoff - millis / 1000) / 86400 for *_, millis in rows])
    if (ages < 0).any():
        raise ValueError('future event in as-of view')
    users = np.array([user_index[user] for user, _, _ in rows], dtype=np.intp)
    items = np.array([item_index[item] for _, item, _ in rows], dtype=np.intp)
    return users, items, ages, user_index, item_index


def sampling_weights(users, ages, half_life):
    if half_life is None:
        return np.ones(len(users))
    newest = np.full(users.max() + 1, np.inf)
    np.minimum.at(newest, users, ages)
    decay = 2.0 ** (-(ages - newest[users]) / half_life)  # relative to the user's newest pair: no underflow
    return np.bincount(users)[users] * decay / np.bincount(users, weights=decay)[users]


def draw_entries(cumulative, rng, size):
    """Entry indexes with probability proportional to the weights behind the cumulative sum."""
    return np.searchsorted(cumulative, rng.random(size) * cumulative[-1], side='right')


def sgd_pass(P, Q, users, positives, negatives, solved, learning_rate, regularization):
    """Sequential SGD over the drawn triples, in place; returns the number of updates actually made.

    The last column is the bias: constant 1 on the user side, learned on the item side.
    """
    n_items = len(Q)
    keep = 1.0 - learning_rate * regularization
    updated = 0
    for user, positive, negative in zip(users, positives, negatives):
        if user * n_items + negative in solved:
            continue
        u, i, j = P[user], Q[positive], Q[negative]
        difference = i - j
        score = float(u @ difference)
        step = learning_rate / (1.0 + math.exp(min(score, 500.0)))
        from_user = step * u
        u *= keep
        u += step * difference
        u[-1] = 1.0
        i *= keep
        i += from_user
        j *= keep
        j -= from_user
        updated += 1
    return updated


def fit(users, items, ages, shape, *, factors, regularization, learning_rate, iterations, half_life, seed):
    """(user factors, item factors, sampling record); both factor arrays carry the bias column."""
    n_users, n_items = shape
    rng = np.random.default_rng(seed)
    P = (rng.random((n_users, factors + 1), dtype=np.float32) - 0.5) / factors
    Q = (rng.random((n_items, factors + 1), dtype=np.float32) - 0.5) / factors
    P[:, -1] = 1.0
    weights = sampling_weights(users, ages, half_life)
    cumulative = np.cumsum(weights)
    solved = set((users * n_items + items).tolist())
    updates = 0
    for _ in range(iterations):
        positive = draw_entries(cumulative, rng, len(users))
        negative = draw_entries(cumulative, rng, len(users))
        updates += sgd_pass(P, Q, users[positive].tolist(), items[positive].tolist(), items[negative].tolist(),
                            solved, float(learning_rate), float(regularization))
    if not (np.isfinite(P).all() and np.isfinite(Q).all()):
        raise ValueError('nonfinite BPR factors')
    record = dict(samples=iterations * len(users), updates=updates,
                  effective_sample_size=float(weights.sum() ** 2 / np.square(weights).sum()))
    return P, Q, record


def train_time_bpr(as_of, config_path, seed, half_life, model_id='time_bpr', fallback=None) -> ModelBundle:
    _read_view(as_of, include_events=False)  # fails closed on a mismatched view or any future event
    config = _load_config(config_path)
    if config['num_threads'] != 1:
        raise ValueError('time-aware BPR is single-threaded')
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError('seed must be a non-negative integer')
    if half_life is not None and (isinstance(half_life, bool) or not half_life > 0):
        raise ValueError('half life must be positive')
    users, items, ages, user_index, item_index = first_accept_entries(as_of)
    P, Q, record = fit(users, items, ages, (len(user_index), len(item_index)), factors=config['factors'],
                       regularization=config['regularization'], learning_rate=config['learning_rate'],
                       iterations=config['iterations'], half_life=half_life, seed=seed)
    P.setflags(write=False)
    Q.setflags(write=False)
    user_index, item_index = MappingProxyType(user_index), MappingProxyType(item_index)
    artifacts = {'bpr': MappingProxyType(dict(config)), 'seed': seed, 'half_life_days': half_life,
                 'trainer': 'pers_time_bpr', 'matrix_nnz': len(users), 'user_index': user_index,
                 'item_index': item_index, 'has_user_fallback': fallback is not None, **record}
    return ModelBundle(model_id, 'bpr', as_of.cutoff, as_of.snapshot_id, as_of.view_id, SOURCE,
                       BprScorer(P, Q, user_index, item_index, fallback), artifacts)


def train_recent_popularity(as_of, half_life, model_id='recent_popularity') -> ModelBundle:
    """Popularity baseline with every (user, problem) pair counted as 2 ** (-age / half_life)."""
    _read_view(as_of, include_events=False)
    _, items, ages, _, item_index = first_accept_entries(as_of)
    totals = np.bincount(items, weights=2.0 ** (-ages / half_life), minlength=len(item_index))
    counts = MappingProxyType({item: float(totals[column]) for item, column in item_index.items()})
    return ModelBundle(model_id, 'popularity', as_of.cutoff, as_of.snapshot_id, as_of.view_id, POPULARITY_SOURCE,
                       PopularityScorer(counts), {'scored_problems': len(counts), 'half_life_days': half_life})
