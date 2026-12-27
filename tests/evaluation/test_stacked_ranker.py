"""Stacked re-ranker signals and weight learning on synthetic events (fixture only, not results)."""
from datetime import datetime, timezone

import duckdb
import numpy as np
import pytest

from pers.models.stacked import FEATURES, Signals, bpr_feature, entries, fit_weights, read_history

REF = datetime(2024, 9, 1, tzinfo=timezone.utc)
CATALOG = {'1/A': ('1', 800, ('dp',)), '1/B': ('1', 900, ('math',)), '2/A': ('2', 1000, ('dp',)),
           '3/A': ('3', 1100, ('graphs',))}
OPTIONS = dict(band=(0, 200), tau=200, half_life=180, profile_size=5, neighbors=10)
PAST = [('u1', '1/A', 'OK', True, '2024-08-01'), ('u1', '1/B', 'WRONG_ANSWER', True, '2024-08-02'),
        ('u2', '1/A', 'OK', True, '2024-07-01'), ('u2', '2/A', 'OK', True, '2024-07-02')]
FUTURE = [('u1', '1/B', 'OK', True, '2024-09-02'), ('u1', '3/A', 'WRONG_ANSWER', True, '2024-10-01'),
          ('u2', '3/A', 'OK', True, '2024-09-01')]


def events(tmp_path, rows, name):
    path = tmp_path / f'{name}.parquet'
    with duckdb.connect() as db:
        db.execute('CREATE TABLE e(user_id VARCHAR, problem_id VARCHAR, verdict VARCHAR, '
                   'train_activity_eligible BOOLEAN, event_time TIMESTAMPTZ)')
        db.executemany('INSERT INTO e VALUES (?, ?, ?, ?, ?)', [(*r[:4], f'{r[4]}T00:00:00Z') for r in rows])
        db.execute(f"COPY e TO '{path.as_posix()}' (FORMAT parquet)")
    return path


def features(path):
    history = read_history(path, ['u1', 'u2'], REF)
    signals = Signals(history, REF, CATALOG, **OPTIONS)
    _, _, _, user_index, item_index = entries(history, REF)
    rng = np.random.default_rng(0)
    factors = rng.random((len(user_index), 3)), rng.random((len(item_index), 3)), user_index, item_index
    ids = ['1/B', '2/A', '3/A']
    return ids, signals.matrix('u1', ids, None, factors), factors


def test_events_at_or_after_the_reference_change_nothing(tmp_path):
    _, before, _ = features(events(tmp_path, PAST, 'past'))
    _, after, _ = features(events(tmp_path, PAST + FUTURE, 'all'))
    assert np.array_equal(before, after)


def test_the_attempt_and_contest_signals(tmp_path):
    ids, matrix, factors = features(events(tmp_path, PAST, 'past'))
    column = {name: matrix[:, i] for i, name in enumerate(FEATURES)}
    assert column['retry'].tolist() == [1.0, 0.0, 0.0]  # 1/B was tried and not Accepted
    assert column['contest'].tolist() == [1.0, 0.0, 0.0]  # u1 has been in contest 1 only
    assert column['recent_knn'][ids.index('2/A')] == 1.0  # co-solved with 1/A
    assert np.array_equal(column['bpr'], bpr_feature(factors, 'u1', ids))
    assert bpr_feature(factors, 'nobody', ids).tolist() == [0.0, 0.0, 0.0]


def test_weights_recover_the_signal_that_marks_positives():
    rng = np.random.default_rng(0)
    groups = []
    for _ in range(50):
        matrix = rng.random((20, len(FEATURES)))
        positive = np.zeros(20, dtype=bool)
        positive[np.argsort(matrix[:, 2])[-2:]] = True
        groups.append((matrix, positive))
    weights = fit_weights(groups, 1e-3)
    assert weights[2] > 5 * np.abs(np.delete(weights, 2)).max()
    dropped = fit_weights(groups, 1e-3, [f for f in FEATURES if f != 'retry'])
    assert dropped[2] == 0


def test_lambda_is_the_best_band_within_the_ndcg_limit():
    from pers.experiments.analysis.stacked_ranker import choose_lambda

    curve = [{'lambda': 0, 'ndcg': 0.100, 'band': 0.3}, {'lambda': 1, 'ndcg': 0.099, 'band': 0.4},
             {'lambda': 2, 'ndcg': 0.090, 'band': 0.6}]
    assert choose_lambda(curve, 0.02) == 1
    assert choose_lambda(curve, 0.0) == 0
