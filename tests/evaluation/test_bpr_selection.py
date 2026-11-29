"""Selection rules use synthetic metrics; no study result is assumed."""
import pytest

from pers.experiments.selection.bpr import grid_points, score_trials


def trial(values):
    return [dict(seed=seed, report=dict(macro_ndcg=value, macro_recall=value))
            for seed, value in enumerate(values)]


def test_declared_grid_is_exactly_twelve_distinct_points():
    points = grid_points()
    assert len(points) == 12
    assert {(p['factors'], p['regularization'], p['learning_rate']) for p in points} == {
        (f, r, lr) for f in (32, 64, 128) for r in (0.001, 0.01) for lr in (0.01, 0.05)}


def test_selection_uses_mean_not_the_best_seed():
    rows = score_trials({'lucky': trial([0.5, 0, 0]), 'steady': trial([0.2, 0.2, 0.2])}, [0, 1, 2])
    assert rows[0]['config_id'] == 'steady'
    assert rows[0]['mean_ndcg'] == pytest.approx(0.2)
    assert rows[0]['std_ndcg'] == 0


@pytest.mark.parametrize('seeds', [[False, 1, 2], [0.0, 1, 2], [-1, 1, 2], [[0], 1, 2], None])
def test_selection_rejects_invalid_seed_types(seeds):
    with pytest.raises(ValueError, match='seeds'):
        score_trials({'a': trial([0.1, 0.2, 0.3])}, seeds)


@pytest.mark.parametrize('seed', [False, 0.0, [0]])
def test_selection_rejects_invalid_record_seed_types(seed):
    records = trial([0.1, 0.2, 0.3])
    records[0]['seed'] = seed
    with pytest.raises(ValueError, match='seed'):
        score_trials({'a': records}, [0, 1, 2])


def test_equal_means_use_stable_id_without_recall_tiebreak():
    a = trial([0.2]*3)
    b = trial([0.2]*3)
    for row in b: row['report']['macro_recall'] = 0.9
    assert score_trials({'z': b, 'a': a}, [0, 1, 2])[0]['config_id'] == 'a'


@pytest.mark.parametrize('values', [[0.1, 0.2], [0.1, None, 0.2], [0.1, float('nan'), 0.2], [0.1, float('inf'), 0.2]])
def test_selection_rejects_incomplete_or_nonfinite_trials(values):
    with pytest.raises(ValueError): score_trials({'a': trial(values)}, [0, 1, 2])


@pytest.mark.parametrize('problem', ['mapping', 'shape', 'nonfinite', 'valid'])
def test_reuse_checks_arrays_and_preserves_raw_scores(tmp_path, problem):
    from datetime import datetime, timezone
    from types import SimpleNamespace
    import numpy as np
    from pers.experiments.selection.bpr import _reuse_bundle
    uf, itf = np.ones((2, 3), dtype=np.float32), np.ones((3, 3), dtype=np.float32)
    users = ['a', 'b']
    if problem == 'mapping': users = ['b', 'a']
    if problem == 'shape': uf = np.ones((2, 4), dtype=np.float32)
    if problem == 'nonfinite': uf[0, 0] = np.nan
    path = tmp_path/'factors.npz'
    np.savez_compressed(path, user_factors=uf, item_factors=itf, users=np.array(users), items=np.array(['X','Y','Z']))
    view = SimpleNamespace(cutoff=datetime(2025,1,1,tzinfo=timezone.utc), snapshot_id='fixture', view_id='fixture-view')
    args = (path, view, {'a':0,'b':1}, {'X':0,'Y':1,'Z':2}, {'bpr':{'factors':2}}, None)
    if problem == 'valid':
        bundle = _reuse_bundle(*args)
        assert bundle.scorer.score('a', ['Z','X']) == {'Z':(3.,'bpr'), 'X':(3.,'bpr')}
        assert not bundle.scorer.user_factors.flags.writeable
    else:
        with pytest.raises(ValueError): _reuse_bundle(*args)
