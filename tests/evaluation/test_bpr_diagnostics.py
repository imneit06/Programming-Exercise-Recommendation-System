"""Synthetic full-rank diagnostics, not an alternative research evaluator."""
import numpy as np
import pytest

from pers.experiments.analysis.bpr_diagnostics import label_ranks


def test_full_rank_uses_descending_score_id_ties_and_missing_last():
    rows = label_ranks(['A', 'B', 'C', 'D', 'E'], np.array([-2., 3., 3., np.nan, -1.]),
                       ['A', 'B', 'C', 'D', 'E'])
    assert {r['problem_id']: r['rank'] for r in rows} == {'A': 4, 'B': 1, 'C': 2, 'D': 5, 'E': 3}
    assert rows[3]['score'] is None


def test_full_rank_crosses_diagnostic_boundaries():
    ids = [f'p{i:04}' for i in range(1002)]
    rows = label_ranks(ids, -np.arange(1002, dtype=float), [ids[i] for i in [0, 9, 10, 99, 100, 999, 1000]])
    assert [r['rank'] for r in rows] == [1, 10, 11, 100, 101, 1000, 1001]


@pytest.mark.parametrize('ids,scores,labels', [
    (['B', 'A'], [1., 2.], ['A']), (['A', 'A'], [1., 2.], ['A']),
    (['A'], [1., 2.], ['A']), (['A'], [float('inf')], ['A']),
    (['A'], [1.], ['B']),
])
def test_full_rank_rejects_misaligned_or_invalid_inputs(ids, scores, labels):
    with pytest.raises(ValueError):
        label_ranks(ids, np.array(scores), labels)


@pytest.mark.parametrize('bad', [np.array([[np.nan]]), np.array([[np.inf]]), np.array([1., 2.])])
def test_diagnostic_factor_capture_rejects_corrupt_arrays(bad):
    from pers.experiments.analysis.bpr_diagnostics import _factor_stats
    with pytest.raises(ValueError, match='factor'):
        _factor_stats(bad)
