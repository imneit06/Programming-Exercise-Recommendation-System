"""Train-to-score diagnostics on synthetic data only; no research metrics."""
from dataclasses import replace

import numpy as np
import pytest
import yaml

from pers.core.contracts import RecommendationRequest
from pers.models import bpr
from pers.recommendation.service import recommend


@pytest.fixture
def audit_view(make_as_of):
    # Deliberately unsorted, non-square input. Duplicate AC remains binary;
    # VIRTUAL AC removes a candidate without creating a train positive.
    events = [
        ('z', '10/E', 'OK', '2024-08-01', True),
        ('a', '10/B', 'OK', '2024-08-01', True),
        ('m', '10/C', 'OK', '2024-08-01', True),
        ('z', '10/D', 'OK', '2024-08-01', True),
        ('a', '10/A', 'OK', '2024-08-01', True),
        ('m', '10/A', 'OK', '2024-08-01', True),
        ('a', '10/A', 'OK', '2024-08-02', True),
        ('a', '10/C', 'WRONG_ANSWER', '2024-08-03', True),
        ('a', '10/D', 'OK', '2024-08-04', False),
    ]
    problems = [dict(problem_id=f'10/{p}', rating=1200, tags=['dp']) for p in 'FECDBA']
    return make_as_of(events, problems)


@pytest.fixture
def audit_config(tmp_path):
    path = tmp_path / 'bpr-audit-fixture.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', bpr=dict(
        factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1))),
        encoding='utf-8')
    return path


def test_non_square_matrix_has_exact_user_item_coordinates(audit_view):
    matrix, users, items = bpr._interaction_matrix(audit_view)
    assert users == {'a': 0, 'm': 1, 'z': 2}
    assert items == {'10/A': 0, '10/B': 1, '10/C': 2, '10/D': 3, '10/E': 4}
    np.testing.assert_array_equal(matrix.toarray(), [
        [1, 1, 0, 0, 0], [1, 0, 1, 0, 0], [0, 0, 0, 1, 1]])
    assert matrix.shape == (3, 5) and matrix.nnz == 6


@pytest.mark.parametrize('seed', [0, 1, 2])
def test_backend_and_adapter_agree_on_non_square_data(audit_view, audit_config, monkeypatch, seed):
    backend_factory = bpr.BayesianPersonalizedRanking
    captured = []

    def capture(**kwargs):
        model = backend_factory(**kwargs)
        captured.append(model)
        return model

    monkeypatch.setattr(bpr, 'BayesianPersonalizedRanking', capture)
    bundle = bpr.train_bpr(audit_view, audit_config, seed)
    backend = captured[0]
    scorer = bundle.scorer
    assert scorer.user_factors.shape == (3, 5)  # 4 latent dimensions plus backend bias
    assert scorer.item_factors.shape == (5, 5)
    for array in [scorer.user_factors, scorer.item_factors]:
        assert np.isfinite(array).all()
        assert not array.flags.writeable
    # Query IDs are deliberately neither catalog nor mapping order.
    ids = ['10/E', '10/A', '10/D', '10/B', '10/C']
    matrix, users, items = bpr._interaction_matrix(audit_view)
    inverse = {index: pid for pid, index in items.items()}
    for user in ['z', 'a', 'm']:
        scores = scorer.score(user, ids)
        backend_ids, backend_scores = backend.recommend(
            users[user], matrix[users[user]], N=5, filter_already_liked_items=False)
        expected = {inverse[int(index)]: float(score) for index, score in zip(backend_ids, backend_scores)}
        assert set(expected) == set(ids)
        for pid in ids:
            assert scores[pid][1] == 'bpr'
            assert scores[pid][0] == pytest.approx(expected[pid], rel=1e-6, abs=1e-7)
        ranked = recommend(RecommendationRequest(user, 10, {}, 'bpr'), bundle, audit_view)
        solved = {'a': {'10/A', '10/B', '10/D'}, 'm': {'10/A', '10/C'}, 'z': {'10/D', '10/E'}}[user]
        warm = sorted(set(ids) - solved, key=lambda pid: (-expected[pid], pid))
        assert [item.problem_id for item in ranked.ranked.items] == warm + ['10/F']
        assert all(item.problem_id not in solved for item in ranked.ranked.items)


def test_hand_computed_mapping_bias_and_descending_order(audit_view, audit_config):
    bundle = bpr.train_bpr(audit_view, audit_config, 0)
    # Permuted mapping with known scores. Item bias must be included. The
    # already-solved VIRTUAL item D has the highest score and must be excluded.
    scorer = bpr.BprScorer(
        np.array([[2., -1., 1.], [0., 0., 1.], [0., 0., 1.]]),
        np.array([[1., 2., -2.], [0., 0., 100.], [1., 2., 3.],
                  [0., 0., 99.], [0., 0., 98.]]),
        {'a': 0, 'z': 1, 'm': 2},
        {'10/E': 0, '10/D': 1, '10/C': 2, '10/A': 3, '10/B': 4}, None)
    scores = scorer.score('a', ['10/E', '10/F', '10/C', '10/D'])
    assert scores == {'10/E': (-2., 'bpr'), '10/F': (-3., 'cold_item'),
                      '10/C': (3., 'bpr'), '10/D': (100., 'bpr')}
    result = recommend(RecommendationRequest('a', 10, {}, 'bpr'),
                       replace(bundle, scorer=scorer), audit_view)
    assert [(x.problem_id, x.score) for x in result.ranked.items] == [
        ('10/C', 3.), ('10/E', -2.), ('10/F', -3.)]


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -float('inf')])
def test_nonfinite_used_factor_cannot_reach_ranking(audit_view, audit_config, bad):
    bundle = bpr.train_bpr(audit_view, audit_config, 0)
    factors = bundle.scorer.item_factors.copy()
    factors[bundle.scorer.item_index['10/C'], :] = bad
    scorer = replace(bundle.scorer, item_factors=factors)
    with np.errstate(invalid='ignore'), pytest.raises(ValueError, match='finite'):
        recommend(RecommendationRequest('a', 10, {}, 'bpr'),
                  replace(bundle, scorer=scorer), audit_view)
