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
    assert s['macro_precision'] == pytest.approx(.1)
    assert a['macro_precision'] == pytest.approx(.15)
    assert s['per_user'][2]['precision'] is None
    assert a['macro_recall'] == a['macro_ndcg'] == 1
    assert evaluate_stored(top, attempted, {'a'})['ranking_users'] == 1
    assert evaluate_stored(top, solved, {'c'})['macro_ndcg'] is None
    assert evaluate_stored(top, solved, {'c'})['macro_precision'] is None
    assert evaluate_stored({'a': ()},{'a': ('x',)})['macro_precision']==0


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
    assert actual['macro_precision'] == expected.macro_precision == pytest.approx(.1)
    assert actual['macro_hit_rate'] == expected.macro_hit_rate == 1
    assert actual['macro_mrr'] == expected.macro_mrr == .5


def test_precision_seed_mean_sd_and_empty_macro():
    from pers.evaluation.relevance import evaluate_stored
    from pers.experiments.temporal.dual_evaluation import stats
    rows=[evaluate_stored({'u':top},{'u':('x','y')}) for top in [('x',),(),('x','y')]]
    summary=stats(rows)
    assert summary['mean_precision']==pytest.approx(.1)
    assert summary['std_precision']==pytest.approx(.1)
    empty=stats([evaluate_stored({'u':()},{'u':()})])
    assert empty['mean_precision'] is None and empty['std_precision'] is None


def test_hit_rate_and_mrr_distinguish_first_hit_multiple_hits_and_misses():
    from pers.evaluation.relevance import evaluate_stored
    rankings={'a':('x','b','c'),'b':('x',),'c':(),'unlabelled':('q',)}
    labels={'a':('b','c'),'b':('z',),'c':('z',),'unlabelled':()}
    result=evaluate_stored(rankings,labels)
    assert result['macro_hit_rate']==pytest.approx(1/3)
    assert result['fraction_users_with_hit']==result['macro_hit_rate']
    assert result['macro_mrr']==pytest.approx(.5/3)
    users={r['user_id']:r for r in result['per_user']}
    assert users['a']['hit']==1 and users['a']['reciprocal_rank']==.5
    assert users['b']['hit']==users['c']['hit']==0
    assert users['b']['reciprocal_rank']==users['c']['reciprocal_rank']==0
    assert users['unlabelled']['hit'] is users['unlabelled']['reciprocal_rank'] is None
    empty=evaluate_stored(rankings,labels,{'unlabelled'})
    assert empty['macro_hit_rate'] is empty['macro_mrr'] is None


@pytest.mark.parametrize('rank', [1,2,10])
def test_reciprocal_rank_at_top10_boundary(rank):
    from pers.evaluation.relevance import evaluate_stored
    top=tuple(str(i) for i in range(1,11))
    result=evaluate_stored({'u':top},{'u':(str(rank),)})
    assert result['macro_hit_rate']==1
    assert result['macro_mrr']==pytest.approx(1/rank)


def test_hit_rate_mrr_seed_stats_include_zero_hits_and_na_cohorts():
    from pers.evaluation.relevance import evaluate_stored
    from pers.experiments.temporal.dual_evaluation import stats
    reports=[evaluate_stored({'u':top},{'u':('a',)}) for top in [('a',),('x','a'),()]]
    result=stats(reports)
    assert result['mean_hit_rate']==pytest.approx(2/3)
    assert result['std_hit_rate']==pytest.approx(math.sqrt(1/3))
    assert result['mean_mrr']==.5 and result['std_mrr']==.5
    empty=stats([evaluate_stored({'u':()},{'u':()})])
    assert empty['mean_hit_rate'] is empty['mean_mrr'] is None
