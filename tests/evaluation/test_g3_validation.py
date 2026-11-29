import numpy as np
import pytest
from types import SimpleNamespace

from pers.core.contracts import RankedItem, RankedList
from pers.experiments.analysis.g3_validation import _order, _band_row, _ranking, _verify_rankings, _weights


def test_extended_ranking_keeps_same_top10_and_candidate_identity():
    candidate = SimpleNamespace(user_id='u', candidate_set_id='cutoff-candidates')
    scores = {f'p{i:02d}': (float(i), 'bpr') for i in range(60)}
    catalog = {pid: {'rating': 1200} for pid in scores}
    extended = _ranking(candidate, scores, catalog, k=50)
    assert len(extended.items) == 50
    assert extended.candidate_set_id == candidate.candidate_set_id
    assert extended.items[:10] == _ranking(candidate, scores, catalog).items


def test_warm_ranking_uses_same_scores_and_replaces_excluded_top_items():
    scores = {'a': (9, 'cold_item'), 'c': (2, 'bpr'), 'b': (2, 'bpr'), 'd': (None, 'bpr')}
    assert _order(scores, {'b', 'c', 'd'}, k=2) == ['b', 'c']
    assert _order(scores, {'b', 'c', 'd'}, k=3) == ['b', 'c', 'd']


def test_band_denominators_keep_unknown_and_empty_users():
    result = _band_row(np.array([-1, 0, 400, 401, np.nan]), 0, 400)
    assert result == dict(candidates=5, valid=4, missing=1, below=1, inside=2, above=1)
    assert _band_row(np.array([]), 0, 400)['inside'] == 0


def test_hybrid_weights_are_renormalized_and_cold_floor_preserved():
    assert _weights('hybrid_available_21', (.8, .1, .1)) == {
        'active_mask': 5, 'cold_item_floor': True, 'weights': [.888889, 0.0, .111111]}
    assert _weights('hybrid_available_00', (.8, .1, .1))['weights'] == [0, 0, 0]


def test_replay_rejects_mismatched_candidate_identity_even_when_top_item_matches():
    replay = RankedList('u', 'cutoff-candidates', (RankedItem('p', .1, 'bpr', 1200, ()),))
    saved = dict(user_id='u', candidate_set_id='other-candidates', items=[
        dict(problem_id='p', score_source='bpr')])
    with pytest.raises(ValueError, match='published rankings'):
        _verify_rankings([replay], [saved])
