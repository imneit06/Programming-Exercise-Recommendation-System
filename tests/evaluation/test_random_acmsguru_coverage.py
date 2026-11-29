from pers.core.contracts import utc_datetime
from pers.experiments.analysis.random_acmsguru_coverage import count_coverage


def test_counts_only_eligible_accepted_pairs_and_separates_rating_evidence():
    cutoff = utc_datetime('2025-07-01T00:00:00Z', 'cutoff')

    def row(sid, user, index, rating=None, **updates):
        return dict(dict(submission_id=sid, version_id=str(sid), user_id=user,
                         raw_problemset_name='acmsguru', raw_index=index, raw_name=f'Problem {index}',
                         category='named_problemset_without_contest_id', raw_rating=rating,
                         observed_time='2026-01-01T00:00:00Z', event_time='2025-01-01T00:00:00Z',
                         attribution_verified=True, train_eligible_type=True, verdict='OK'), **updates)

    rows = [row(1, 'a', '100', 1300), row(2, 'a', '100', 1300), row(3, 'a', '101'),
            row(4, 'b', '100', 1300), row(5, 'b', '105', 1600, verdict='WRONG_ANSWER'),
            row(6, 'c', '102', 1100, train_eligible_type=False), row(7, 'b', '103', 1200),
            row(8, 'b', '103', 1300)]
    summary, _ = count_coverage(rows, set(), {'a': [], 'b': ['10/A'], 'c': []}, set(), cutoff)
    assert summary['eligible_ac_pairs'] == 4
    assert summary['eligible_ac_pairs_with_consistent_raw_rating'] == 2
    assert summary['currently_unlabelled_users_with_eligible_ac'] == 1
    assert summary['currently_unlabelled_users_with_rated_eligible_ac'] == 1
    assert summary['problems_with_conflicting_raw_ratings'] == 1
    assert summary['eligible_ac_pairs_already_in_catalog'] == 0
