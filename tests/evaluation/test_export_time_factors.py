"""Fixture-only checks of the published-score guard in export_time_factors; synthetic data."""
import gzip
import json
from types import SimpleNamespace

import pytest

from pers.experiments.analysis.export_time_factors import check_published


def _scorer(value):
    return SimpleNamespace(user_index={'u1': 0},
                           score=lambda user, ids: {problem: (value, 'bpr') for problem in ids})


def _rankings(tmp_path, items, user='u1'):
    path = tmp_path / 'rankings.json.gz'
    with gzip.open(path, 'wt', encoding='utf-8') as stream:
        json.dump({'decay_180/seed-0': [dict(user_id=user, candidate_set_id='c', items=items)]}, stream)
    return path


ITEM = dict(problem_id='10/A', score=0.5, score_source='bpr')


def test_matching_scores_are_counted(tmp_path):
    path = _rankings(tmp_path, [ITEM, dict(problem_id='10/B', score=-1.0, score_source='cold_item')])
    assert check_published(_scorer(0.5), path, 'decay_180/seed-0', 'bpr') == 1


@pytest.mark.parametrize('value,run,user,message', [
    (0.6, 'decay_180/seed-0', 'u1', 'differ'),
    (0.5, 'decay_180/seed-1', 'u1', 'not found'),
    (0.5, 'decay_180/seed-0', 'unknown', 'no published score'),
])
def test_mismatch_missing_run_or_nothing_compared_is_refused(tmp_path, value, run, user, message):
    with pytest.raises(ValueError, match=message):
        check_published(_scorer(value), _rankings(tmp_path, [ITEM], user), run, 'bpr')
