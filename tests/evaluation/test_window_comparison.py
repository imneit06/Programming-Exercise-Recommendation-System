import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from pers.core.provenance import _digest
from pers.experiments.analysis.window_comparison import _rankings, compare_rankings


def test_comparison_keeps_full_cohorts_and_matches_only_labelled_users():
    may = {'a': ('x',), 'b': (), 'c': ('z',)}
    feb = {'a': ('y',), 'b': ('x',), 'c': ()}
    tops = [('a', ('x',)), ('b', ('x',)), ('c', ('x',))]
    result = compare_rankings(tops, tops, may, feb)
    assert result['common_users'] == 1
    assert result['may_full']['ranking_users'] == result['february_full']['ranking_users'] == 2
    assert result['may_common']['macro_recall'] == 1
    assert result['february_common']['macro_recall'] == 0
    with pytest.raises(ValueError, match='cohort'):
        compare_rankings(tops, tops, may, {'a': ('x',)})


def test_rankings_reject_candidate_mismatch_and_test_stage(tmp_path):
    path = tmp_path/'manifest.json'
    rankings = tmp_path/'rankings.json'
    cutoff = datetime(2025, 5, 1, tzinfo=timezone.utc)
    rankings.write_text(json.dumps({'popularity': [
        {'user_id': 'a', 'candidate_set_id': 'wrong', 'items': []}]}))
    manifest = dict(stage='validation', test_labels_loaded=False,
                    features=dict(view_id='view', cutoff=cutoff.isoformat(), users=1),
                    models=[dict(model='popularity', seed=None, run='popularity')],
                    outputs={'rankings.json': _digest(rankings)})
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='different candidate sets'):
        _rankings(path, cutoff, 'view', {'a': SimpleNamespace(candidate_set_id='right')}, {})
    manifest['stage'] = 'test'
    path.write_text(json.dumps(manifest))
    rankings.unlink()
    with pytest.raises(ValueError, match='scope'):
        _rankings(path, cutoff, 'view', {'a': SimpleNamespace(candidate_set_id='right')}, {})
