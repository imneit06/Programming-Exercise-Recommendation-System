"""Synthetic Attempted/Solved relevance on exactly the same fixed rankings."""
from datetime import datetime, timezone
import math

import pytest

START = datetime(2025, 5, 1, tzinfo=timezone.utc)
END = datetime(2025, 7, 1, tzinfo=timezone.utc)


def event(pid='1/A', **changes):
    row = dict(submission_id=1, version_id='v1', problem_id=pid,
        event_time='2025-05-02T00:00:00Z', observed_time='2026-01-01T00:00:00Z',
        verdict='WRONG_ANSWER', participant_type='PRACTICE', is_team=False,
        ghost=False, attribution_verified=True)
    return {**row, **changes}


def test_attempted_counts_failures_ac_skipped_and_retries_once():
    from pers.evaluation.relevance import attempted_from_rows
    rows = [event(event_time='2025-04-01T00:00:00Z'),
        event(submission_id=2), event(submission_id=3, verdict='OK'),
        event('1/B', submission_id=4, verdict='SKIPPED')]
    result = attempted_from_rows(rows, START, END, {'1/A','1/B'}, {'1/A','1/B'})
    assert result['problem_ids'] == ['1/A','1/B']
    assert result['retried_problem_ids'] == ['1/A']
    assert result['sensitivity_problem_ids'] == ['1/A']
    assert result['skipped_problem_ids'] == ['1/B']


@pytest.mark.parametrize('changes', [dict(participant_type='CONTESTANT'),
    dict(participant_type=None), dict(is_team=True), dict(is_team=None),
    dict(ghost=True), dict(attribution_verified=False), dict(event_time=None),
    dict(verdict=None), dict(event_time='2025-04-30T23:59:59Z'),
    dict(event_time='2025-07-01T00:00:00Z')])
def test_attempted_rejects_ineligible_or_out_of_window_events(changes):
    from pers.evaluation.relevance import attempted_from_rows
    assert attempted_from_rows([event(**changes)], START, END, {'1/A'}, {'1/A'})['problem_ids'] == []


def test_unknown_history_is_conservative_but_test_events_cannot_change_validation():
    from pers.evaluation.relevance import attempted_from_rows
    assert not attempted_from_rows([event(),event(None,submission_id=2)], START, END, {'1/A'}, {'1/A'})['problem_ids']
    rows = [event(),event(None,submission_id=2,event_time='2025-07-01T00:00:00Z')]
    assert attempted_from_rows(rows, START, END, {'1/A'}, {'1/A'})['problem_ids'] == ['1/A']
    assert not attempted_from_rows([event()], START, END, set(), set())['problem_ids']


def test_conflicting_submission_identity_is_rejected():
    from pers.evaluation.relevance import attempted_from_rows
    with pytest.raises(ValueError, match='identity'):
        attempted_from_rows([event(),event('1/B')], START, END, {'1/A','1/B'}, set())


def test_stored_metric_denominators_common_cohort_and_empty_labels():
    from pers.evaluation.relevance import evaluate_stored
    top = {'a': ('1/A','1/B'), 'b': ('1/B',), 'c': ()}
    solved = {'a': ('1/B',), 'b': (), 'c': ()}
    attempted = {'a': ('1/A','1/B'), 'b': ('1/B',), 'c': ()}
    s = evaluate_stored(top, solved)
    a = evaluate_stored(top, attempted)
    assert (s['ranking_users'],a['ranking_users']) == (1,2)
    assert s['users_without_labels'] == 2
    assert s['macro_ndcg'] == pytest.approx(1/math.log2(3))
    assert a['macro_recall'] == a['macro_ndcg'] == 1
    assert evaluate_stored(top, attempted, {'a'})['ranking_users'] == 1
    assert evaluate_stored(top, solved, {'c'})['macro_ndcg'] is None


@pytest.mark.parametrize('top', [{'a': ('x','x')},{'a': tuple(str(i) for i in range(11))}])
def test_invalid_stored_rankings_fail_closed(top):
    from pers.evaluation.relevance import evaluate_stored
    with pytest.raises(ValueError):
        evaluate_stored(top, {'a': ('x',)})


def test_stored_metrics_match_existing_evaluator(make_as_of, tmp_path):
    from pers.evaluation.relevance import evaluate_stored
    from pers.evaluation.metrics import evaluate
    from pers.core.contracts import LabelSet, RankedItem, RankedList
    from pers.profiles import build_profiles
    import yaml
    view = make_as_of([], [dict(problem_id='1/A',rating=800,tags=['dp']),
        dict(problem_id='1/B',rating=1000,tags=['dp'])])
    path = tmp_path/'profiles.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1',
        estimator=dict(estimator_version='fixture',quantile=.9,window='all',min_evidence=1,
            quantile_method='linear',skill_smoothing_strength=5,tag_min_evidence=2),
        challenge_band=dict(delta_low=0,delta_high=400))))
    profiles = build_profiles(view, ['a'], path)
    ranked = [RankedList('a','c',tuple(RankedItem(pid,0.,'fixture',800,('dp',)) for pid in ['1/A','1/B']))]
    labels = [LabelSet('l','c','a',view.cutoff,END,('1/B',),('1/B',),{})]
    expected = evaluate(ranked,labels,profiles,path)
    actual = evaluate_stored({'a': ('1/A','1/B')},{'a': ('1/B',)})
    assert actual['macro_ndcg'] == expected.macro_ndcg
    assert actual['macro_recall'] == expected.macro_recall
