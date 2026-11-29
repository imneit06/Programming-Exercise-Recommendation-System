from datetime import datetime, timezone

from pers.core.contracts import CandidateSet
from pers.evaluation.labels import _labels_from_rows
from pers.experiments.analysis.acmsguru_replay import verified_keys, replay_user


def test_namespace_keys_fail_closed_on_conflicts_and_known_versions():
    def evidence(sid, index, name='Fixture'):
        return dict(submission_id=sid, version_id=str(sid), raw_problemset_name='acmsguru',
                    raw_index=index, raw_name=name, category='named_problemset_without_contest_id')

    records = [evidence(1, '100'), evidence(2, '101'), evidence(3, '101', 'Different title'),
               evidence(4, '102'), evidence(5, '103'), evidence(5, '104')]
    assert verified_keys(records, known_submission_ids={4}) == {(1, '1'): 'problemset:acmsguru/100'}


def test_replay_restores_only_valid_labels_and_preserves_unknown_history():
    cutoff = datetime(2025, 5, 1, tzinfo=timezone.utc)
    end = datetime(2025, 7, 1, tzinfo=timezone.utc)
    candidates = CandidateSet('c', 'u', 'v', 's', cutoff, ('10/A',), ('10/A',), {}, {})

    def event(sid, pid, day):
        return dict(submission_id=sid, version_id=str(sid), problem_id=pid, event_time=day,
                    observed_time='2026-01-01T00:00:00Z', attribution_verified=True,
                    verdict='OK', participant_type='PRACTICE', is_team=False, ghost=False)

    rows = [event(1, None, '2025-04-01T00:00:00Z'), event(2, '10/A', '2025-05-02T00:00:00Z'),
            event(3, '20/B', '2025-05-03T00:00:00Z')]
    baseline = _labels_from_rows(rows, cutoff, end, candidates)
    first = {'10/A', '20/B'}
    result = replay_user(rows, candidates, baseline, {(1, '1'): 'problemset:acmsguru/100'}, first)
    assert result['added_labels'] == 1
    assert result['remaining_rejections'] == {'metadata_unverified_at_cutoff': 1}
    assert rows[0]['problem_id'] is None
    assert replay_user(rows, candidates, baseline, {}, first)['added_labels'] == 0


def test_contest_comparison_adds_only_eligible_first_ac_in_window():
    cutoff = datetime(2025, 5, 1, tzinfo=timezone.utc)
    end = datetime(2025, 7, 1, tzinfo=timezone.utc)
    ids = ('10/A', '10/B', '10/C', '10/D', '10/E')
    candidates = CandidateSet('c', 'u', 'v', 's', cutoff, ids, ids, {}, {})

    def event(sid, pid, activity='CONTESTANT', day='2025-05-02', **updates):
        return dict(dict(submission_id=sid, version_id=str(sid), problem_id=pid,
                    event_time=day+'T00:00:00Z', observed_time='2026-01-01T00:00:00Z',
                    attribution_verified=True, verdict='OK', participant_type=activity,
                    is_team=False, ghost=False), **updates)

    rows = [event(1, '10/A'), event(2, '10/A', 'PRACTICE', '2025-05-03'),
            event(3, '10/B', day='2025-04-02'), event(4, '10/B', 'PRACTICE'),
            event(5, '10/C', is_team=True), event(6, '10/D', 'VIRTUAL'),
            event(7, '10/E', 'PRACTICE'), event(8, '20/A')]
    baseline = _labels_from_rows(rows, cutoff, end, candidates)
    result = replay_user(rows, candidates, baseline, {}, {'10/E'}, compare_contest=True)
    assert result['replayed_labels'] == 1
    assert result['contest_practice_labels'] == 2
    assert result['contest_added_labels'] == 1


def test_prepare_replays_both_relevances_without_changing_candidate_ids():
    from pers.evaluation.validation_preparation import _replay_acmsguru_labels

    cutoff = datetime(2025, 2, 1, tzinfo=timezone.utc)
    end = datetime(2025, 7, 1, tzinfo=timezone.utc)
    candidates = CandidateSet('c', 'u', 'v', 's', cutoff, ('10/A', '10/B'), ('10/A', '10/B'), {}, {})

    def event(sid, pid, day, verdict):
        return dict(submission_id=sid, version_id=str(sid), problem_id=pid, event_time=day+'T00:00:00Z',
                    observed_time='2026-01-01T00:00:00Z', attribution_verified=True,
                    verdict=verdict, participant_type='PRACTICE', is_team=False, ghost=False)

    rows = [event(1, None, '2025-01-02', 'OK'), event(2, '10/A', '2025-02-03', 'OK'),
            event(3, '10/B', '2025-02-04', 'WRONG_ANSWER')]
    solved, attempted, resolved = _replay_acmsguru_labels(rows, candidates, end, {(1, '1'): 'problemset:acmsguru/100'})
    assert resolved == 1 and solved.problem_ids == ('10/A',)
    assert attempted['problem_ids'] == ['10/A', '10/B']
    assert solved.candidate_set_id == candidates.candidate_set_id
    assert rows[0]['problem_id'] is None


def test_replay_scope_accepts_cf5000_v2_and_still_rejects_test_cutoff():
    from types import SimpleNamespace

    import pytest

    from pers.evaluation.validation_preparation import _replay_cohort_size

    december = datetime(2024, 12, 1, tzinfo=timezone.utc)
    july = datetime(2025, 7, 1, tzinfo=timezone.utc)
    view = SimpleNamespace(cutoff=december, snapshot_id='p06-cf5000-merged-v1')
    assert _replay_cohort_size(view) == 5000
    with pytest.raises(ValueError, match='cutoff'):
        _replay_cohort_size(SimpleNamespace(cutoff=july, snapshot_id=view.snapshot_id))
    with pytest.raises(ValueError, match='cutoff'):
        _replay_cohort_size(SimpleNamespace(cutoff=december, snapshot_id='unverified'))
    assert _replay_cohort_size(SimpleNamespace(
        cutoff=datetime(2025, 2, 1, tzinfo=timezone.utc), snapshot_id='fixture')) == 1000
