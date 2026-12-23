from datetime import datetime, timezone

from pers.core.contracts import CandidateSet
from pers.experiments.analysis.first_ac_activity_audit import audit_user_rows, first_ac_types

CUTOFF = datetime(2025, 5, 1, tzinfo=timezone.utc)
END = datetime(2025, 7, 1, tzinfo=timezone.utc)
IDS = ('10/A', '10/B', '10/C', '10/D', '10/E')


def event(sid, pid, activity, day, **updates):
    return dict(dict(submission_id=sid, version_id=str(sid), problem_id=pid, event_time=day + 'T00:00:00Z',
                     observed_time='2026-01-01T00:00:00Z', attribution_verified=True, verdict='OK',
                     participant_type=activity, is_team=False, ghost=False), **updates)


def candidates():
    return CandidateSet('c', 'u', 'v', 's', CUTOFF, IDS, IDS, {}, {})


def test_first_ac_type_is_the_earliest_accepted_submission():
    rows = [event(1, '10/A', 'CONTESTANT', '2025-05-02'), event(2, '10/A', 'PRACTICE', '2025-05-03'),
            event(3, '10/B', 'PRACTICE', '2025-05-02'), event(4, '10/B', 'PRACTICE', '2025-05-02'),
            event(5, '10/C', None, '2025-05-02'), event(6, '10/D', 'VIRTUAL', '2025-05-02', verdict='WRONG_ANSWER')]
    assert first_ac_types(rows, CUTOFF) == {'10/A': 'CONTESTANT', '10/B': 'AMBIGUOUS_TIME', '10/C': 'UNKNOWN'}


def test_each_activity_type_adds_only_its_own_eligible_pairs_and_funnel_is_reconciled():
    rows = [event(1, '10/A', 'PRACTICE', '2025-05-02'),
            event(2, '10/B', 'CONTESTANT', '2025-05-02'),
            event(3, '10/C', 'VIRTUAL', '2025-05-02'),
            event(4, '10/D', 'CONTESTANT', '2025-04-02'), event(5, '10/D', 'PRACTICE', '2025-05-03'),
            event(6, '20/A', 'CONTESTANT', '2025-05-02'),
            event(7, '10/E', 'CONTESTANT', '2025-05-02', is_team=True)]
    result = audit_user_rows(rows, candidates(), CUTOFF, END)
    assert result['practice'] == {'10/A'}
    assert result['added'] == {'CONTESTANT': {'10/B'}, 'VIRTUAL': {'10/C'}}
    assert dict(result['outcomes']) == {
        ('PRACTICE', 'label'): 1,
        ('CONTESTANT', 'label_if_allowed'): 1,
        ('VIRTUAL', 'label_if_allowed'): 1,
        ('CONTESTANT', 'first_ac_before_cutoff'): 1,
        ('CONTESTANT', 'metadata_unverified_at_cutoff'): 1,
        ('CONTESTANT', 'ambiguous_team_first_ac'): 1,
    }


def test_no_extra_activity_means_nothing_is_added():
    result = audit_user_rows([event(1, '10/A', 'PRACTICE', '2025-05-02')], candidates(), CUTOFF, END)
    assert result['practice'] == {'10/A'} and result['added'] == {}


def test_inputs_are_not_mutated():
    rows = [event(1, '10/A', 'CONTESTANT', '2025-05-02')]
    audit_user_rows(rows, candidates(), CUTOFF, END)
    assert rows[0]['participant_type'] == 'CONTESTANT'
