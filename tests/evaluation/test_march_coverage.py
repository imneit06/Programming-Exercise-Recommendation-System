from datetime import datetime, timezone

import pytest

from pers.experiments.analysis.march_coverage import check_window, summarize


def test_march_audit_refuses_to_enter_sealed_test():
    march = datetime(2025, 3, 1, tzinfo=timezone.utc)
    july = datetime(2025, 7, 1, tzinfo=timezone.utc)
    check_window(march, july)
    with pytest.raises(ValueError, match='July'):
        check_window(march, july.replace(day=2))


def test_february_audit_accepts_five_months_and_keeps_july_boundary():
    february = datetime(2025, 2, 1, tzinfo=timezone.utc)
    july = datetime(2025, 7, 1, tzinfo=timezone.utc)
    check_window(february, july)
    with pytest.raises(ValueError, match='July'):
        check_window(february, july.replace(month=11))
    with pytest.raises(ValueError):
        check_window(february.replace(month=1), july)


def test_catalog_coverage_and_label_coverage_have_different_denominators():
    rows = [
        dict(candidates=8, replayed_labels=2, baseline_labels=1, first_practice_outside_catalog=3),
        dict(candidates=9, replayed_labels=0, baseline_labels=0, first_practice_outside_catalog=2),
    ]
    result = summarize(rows, dict(catalog=10, global_candidates=9))
    assert result['candidate_coverage_within_snapshot'] == .9
    assert result['users_with_labels'] == 1
    assert result['labels'] == 2
    assert result['first_practice_outside_catalog_pairs'] == 5
