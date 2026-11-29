"""Hand-computable fixtures for P09, never empirical study results."""
from datetime import datetime, timezone

import pytest


def test_estimator_grid_preserves_declared_budget():
    from pers.evaluation.proficiency import estimator_grid
    grid = estimator_grid()
    assert len(grid) == 16
    assert len({(p['quantile'], p['window'], p['min_evidence']) for p in grid}) == 16


def test_rating_reference_uses_latest_event_strictly_before_cutoff():
    from pers.evaluation.proficiency import latest_ratings
    cutoff = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = [dict(user_id='a', event_time=t, new_rating=r) for t, r in [
        ('2024-11-01T00:00:00Z', 900), ('2024-12-01T00:00:00Z', 1000),
        ('2025-01-01T00:00:00Z', 3000), ('2025-02-01T00:00:00Z', 4000)]]
    ratings, audit = latest_ratings(rows, cutoff, ['a', 'b'])
    assert ratings == {'a': 1000}
    assert audit['missing_users'] == 1
    assert audit['future_or_cutoff_rows'] == 2


def test_conflicting_latest_rating_is_flagged_not_arbitrarily_chosen():
    from pers.evaluation.proficiency import latest_ratings
    rows = [dict(user_id='a', event_time='2024-12-01T00:00:00Z', new_rating=r) for r in (900, 1000)]
    ratings, audit = latest_ratings(rows, datetime(2025, 1, 1, tzinfo=timezone.utc), ['a'])
    assert ratings == {}
    assert audit['ambiguous_latest_users'] == ['a']


def test_spearman_uses_ranks_with_ties_and_preserves_missing():
    from pers.evaluation.proficiency import correlation
    result = correlation({'a': 1, 'b': 1, 'c': 3, 'd': None}, {'a': 100, 'b': 100, 'c': 300, 'd': 400})
    assert result['users'] == 3
    assert result['spearman'] == pytest.approx(1)
    assert correlation({'a': 1, 'b': 1}, {'a': 100, 'b': 200})['spearman'] is None
    assert correlation({}, {})['spearman'] is None


def test_curve_denominator_counts_all_candidates_including_unlabelled_users():
    from pers.evaluation.proficiency import aggregate_curve, user_curve
    # a: 1/1, b: 0/9. Pooled=1/10, user macro=(1+0)/2, not labelled-user-only 1.
    a = user_curve(['A'], [50.0], {'A'})
    b = user_curve([f'B{i}' for i in range(9)], [50.0] * 9, set())
    curve = aggregate_curve({'a': a, 'b': b})
    assert curve[0] == dict(gap_low=0, gap_high_exclusive=100, candidates=10, positives=1,
                          users=2, pooled_rate=0.1, user_macro_rate=0.5)


def test_bins_are_left_closed_include_negative_and_missing_gaps():
    from pers.evaluation.proficiency import user_curve
    curve = user_curve(['A', 'B', 'C', 'D', 'E'], [-0.1, 0, 99.99, 100, None], {'A', 'C', 'E'})
    assert curve == {-100: (1, 1), 0: (2, 1), 100: (1, 0)}


def test_curve_rejects_label_outside_candidates_and_misalignment():
    from pers.evaluation.proficiency import user_curve
    with pytest.raises(ValueError):
        user_curve(['A'], [1.0], {'B'})
    with pytest.raises(ValueError):
        user_curve(['A'], [], set())


def test_leave_one_out_has_fixed_budget_and_reports_threshold_crossing():
    from pers.evaluation.proficiency import leave_one_out
    rated = {'A': 800, 'B': 1000, 'C': 1200, 'D': 1400, 'E': 1600}
    result = leave_one_out(rated, quantile=0.5, min_evidence=5, method='linear')
    assert [r['removed_problem'] for r in result] == ['A', 'C', 'E']
    assert all(r['after'] is None and r['became_unknown'] for r in result)
    result = leave_one_out(rated, quantile=0.5, min_evidence=4, method='linear')
    assert [r['delta'] for r in result] == [100, 0, -100]


def test_band_proposal_uses_nonnegative_user_macro_peak_and_contiguous_region():
    from pers.evaluation.proficiency import propose_band
    curve = [dict(gap_low=x, user_macro_rate=y) for x, y in [
        (-100, 1), (0, 0.08), (100, 0.10), (200, 0.06), (300, 0.01), (400, 0.07)]]
    assert propose_band(curve, 0.5)['band'] == [0, 300]
    assert propose_band([dict(gap_low=0, user_macro_rate=0)], 0.5)['band'] is None


def test_sensitivity_keeps_known_unknown_transitions_outside_common_gap_sample():
    from pers.experiments.analysis.proficiency_band import paired_gap_change
    result = paired_gap_change([100, float('nan'), 100, 400], [float('nan'), 100, 300, 500], 0, 200)
    assert result['known_to_unknown'] == 1
    assert result['unknown_to_known'] == 1
    assert result['common_valid'] == 2
    assert result['band_changed_common'] == 1
