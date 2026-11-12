"""Synthetic fixtures only: scorer contract, Popularity baseline and the shared ranking service.

Every expectation is computed by hand from the fixture below; nothing here is a research result.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timezone

import pytest
import yaml

CUTOFF = datetime(2025, 1, 1, tzinfo=timezone.utc)

# solved_count is a current-metadata style counter (extra problems column) that must never influence Popularity.
PROBLEMS = [dict(problem_id='1/A', rating=800, tags=['dp'], solved_count=0),
            dict(problem_id='1/B', rating=1000, tags=['dp', 'math'], solved_count=0),
            dict(problem_id='1/C', rating=1200, tags=['math'], solved_count=0),
            dict(problem_id='1/D', rating=1400, tags=['graphs'], solved_count=0),
            dict(problem_id='1/E', rating=1600, tags=['graphs'], solved_count=99999),
            dict(problem_id='1/F', rating=1800, tags=['dp'], solved_count=0),
            dict(problem_id='1/G', rating=None, tags=['dp'], solved_count=0)]  # unrated: never a candidate

EVENTS = [  # (user, problem, verdict, day, train_activity_eligible)
    ('u1', '1/A', 'OK', '2024-02-01', True), ('u1', '1/A', 'OK', '2024-02-02', True),  # repeated AC counts once
    ('u1', '1/B', 'OK', '2024-02-03', True), ('u1', '1/C', 'WRONG_ANSWER', '2024-02-04', True),
    ('u2', '1/A', 'OK', '2024-02-05', True), ('u2', '1/B', 'OK', '2024-02-06', True),
    ('u2', '1/C', 'OK', '2024-02-07', True),
    ('u3', '1/A', 'OK', '2024-02-08', True), ('u3', '1/E', 'WRONG_ANSWER', '2024-02-09', True),
    ('u4', '1/C', 'OK', '2024-02-10', True), ('u4', '1/F', 'OK', '2024-02-11', True),
    ('u6', '1/D', 'OK', '2024-02-12', False), ('u6', '1/E', 'OK', '2024-02-13', False),  # VIRTUAL: not train
    ] + [('u7', f'1/{i}', 'OK', '2024-03-01', False) for i in 'ABCDEF']  # u7 solved every rated problem, VIRTUAL
# u6/u7 are not train-eligible, yet their Accepted still removes problems from their own candidates.
# Popularity (distinct eligible AC users): A=3 (u1,u2,u3) B=2 (u1,u2) C=2 (u2,u4) D=0 E=0 F=1 (u4) G=0
EXPECTED = {'1/A': 3.0, '1/B': 2.0, '1/C': 2.0, '1/D': 0.0, '1/E': 0.0, '1/F': 1.0, '1/G': 0.0}


@pytest.fixture
def view(make_as_of):
    return make_as_of(EVENTS, PROBLEMS)


def request(user='u5', k=10, filters=None, model_id='popularity'):
    from pers.core.contracts import RecommendationRequest
    return RecommendationRequest(user, k, {} if filters is None else filters, model_id)


@dataclass(frozen=True)
class StubScorer:
    """Returns fixed (score, source) pairs; used to exercise the service independently of any model."""

    table: dict
    keys: str = 'exact'  # 'missing' drops one candidate, 'extra' adds an unknown one

    def score(self, user_id, candidate_ids):
        out = {pid: self.table.get(pid, (0.0, 'stub')) for pid in candidate_ids}
        if self.keys == 'missing':
            out.pop(candidate_ids[0])
        if self.keys == 'extra':
            out['9/Z'] = (1.0, 'stub')
        return out


def stub_bundle(view, table, keys='exact'):
    from pers.models.base import ModelBundle
    return ModelBundle('popularity', 'stub', view.cutoff, view.snapshot_id, view.view_id, 'stub',
                       StubScorer(table, keys), {})


def test_popularity_counts_distinct_train_users(view):
    from pers.models.popularity import train_popularity
    bundle = train_popularity(view)
    scores = bundle.scorer.score('u5', list(EXPECTED))
    assert {pid: score for pid, (score, _) in scores.items()} == EXPECTED
    assert {source for _, source in scores.values()} == {'popularity'}  # zero-user problems are still scored
    assert (bundle.model_id, bundle.family, bundle.primary_source) == ('popularity', 'popularity', 'popularity')
    assert (bundle.view_id, bundle.snapshot_id, bundle.cutoff) == (view.view_id, view.snapshot_id, CUTOFF)
    assert bundle.artifacts['scored_problems'] == 4  # A, B, C, F have at least one train user


def test_popularity_scores_are_independent_of_the_asking_user(view):
    from pers.models.popularity import train_popularity
    scorer = train_popularity(view).scorer
    assert scorer.score('u1', ['1/A']) == scorer.score('nobody', ['1/A']) == {'1/A': (3.0, 'popularity')}
    assert scorer.score('u1', ['9/UNKNOWN']) == {'9/UNKNOWN': (0.0, 'popularity')}


def test_popularity_rejects_a_non_as_of_input():
    from pers.models.popularity import train_popularity
    with pytest.raises(ValueError):
        train_popularity('labels')


def test_top_k_has_no_duplicates_and_respects_filters(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    result = recommend(request('u1', k=3, filters={'rating_min': 1000}), train_popularity(view), view)
    ids = [item.problem_id for item in result.ranked.items]
    assert ids == ['1/C', '1/F', '1/D']  # u1 solved A,B; scores C=2, F=1, D=0, E=0 -> E cut by k, D before E by ID
    assert len(ids) == len(set(ids)) <= 3
    assert all(item.rating >= 1000 for item in result.ranked.items)
    assert not {'1/A', '1/B'} & set(ids)  # already Accepted at cutoff
    tagged = recommend(request('u5', k=10, filters={'tags': ['math'], 'rating_max': 1000}), train_popularity(view), view)
    assert [item.problem_id for item in tagged.ranked.items] == ['1/B']
    assert tagged.candidate_count == 1 and tagged.result_count == 1


def test_ranking_orders_by_score_then_problem_id_and_carries_metadata(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    result = recommend(request('u5', k=10), train_popularity(view), view)
    assert [(i.problem_id, i.score) for i in result.ranked.items] == [
        ('1/A', 3.0), ('1/B', 2.0), ('1/C', 2.0), ('1/F', 1.0), ('1/D', 0.0), ('1/E', 0.0)]  # 1/G unrated
    assert all(item.score_source == 'popularity' for item in result.ranked.items)
    top = result.ranked.items[1]
    assert (top.rating, top.tags) == (1000, ('dp', 'math'))
    assert (result.status, result.result_mode, result.model_id, result.data_cutoff) == (
        'ok', 'personalized', 'popularity', CUTOFF)
    assert (result.candidate_count, result.result_count, result.fallback_flags) == (6, 6, ())


def test_equal_scores_tie_break_by_problem_id_not_scorer_order(view):
    from pers.recommendation.service import recommend
    bundle = stub_bundle(view, {pid: (1.0, 'stub') for pid in EXPECTED})
    result = recommend(request('u5', k=4), bundle, view)
    assert [i.problem_id for i in result.ranked.items] == ['1/A', '1/B', '1/C', '1/D']


@pytest.mark.parametrize('keys', ['missing', 'extra'])
def test_scorer_must_return_exactly_the_candidate_ids(view, keys):
    from pers.recommendation.service import recommend
    with pytest.raises(ValueError, match='candidate'):
        recommend(request('u5'), stub_bundle(view, {}, keys=keys), view)


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), True, '1.0'])
def test_scorer_values_must_be_finite_numbers_or_none(view, bad):
    from pers.recommendation.service import recommend
    with pytest.raises(ValueError):
        recommend(request('u5'), stub_bundle(view, {'1/A': (bad, 'stub')}), view)


def test_missing_scores_rank_last_and_are_flagged(view):
    from pers.recommendation.service import recommend
    table = {'1/A': (None, 'stub'), '1/B': (0.5, 'stub'), '1/C': (None, 'cold_item'), '1/D': (0.1, 'fallback_pop')}
    result = recommend(request('u5', k=10), stub_bundle(view, table), view)
    assert [(i.problem_id, i.score) for i in result.ranked.items] == [
        ('1/B', 0.5), ('1/D', 0.1), ('1/E', 0.0), ('1/F', 0.0), ('1/A', None), ('1/C', None)]
    # non-primary sources, sorted and distinct, plus missing_score; the primary 'stub' source is not a fallback
    assert result.fallback_flags == ('cold_item', 'fallback_pop', 'missing_score')


def test_fallback_flags_describe_only_returned_items(view):
    from pers.recommendation.service import recommend
    table = {'1/A': (None, 'stub'), '1/B': (0.5, 'stub'), '1/D': (0.1, 'fallback_pop')}
    top1 = recommend(request('u5', k=1), stub_bundle(view, table), view)
    assert [i.problem_id for i in top1.ranked.items] == ['1/B'] and top1.fallback_flags == ()
    top2 = recommend(request('u5', k=2), stub_bundle(view, table), view)
    assert top2.fallback_flags == ('fallback_pop',)


def test_bundle_must_match_the_as_of_view(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    bundle = train_popularity(view)
    for change in (dict(view_id='other-view'), dict(snapshot_id='other-snapshot'),
                   dict(cutoff=datetime(2025, 2, 1, tzinfo=timezone.utc))):
        with pytest.raises(ValueError, match='bundle'):
            recommend(request('u5'), replace(bundle, **change), view)
    with pytest.raises(ValueError, match='model'):
        recommend(request('u5', model_id='other-model'), bundle, view)


@pytest.mark.parametrize('k', [0, 11, -1, True, 2.0, '3', None])
def test_request_k_must_be_an_integer_in_1_to_10(k):
    with pytest.raises(ValueError):
        request(k=k)


def test_request_validates_its_fields():
    for bad in (dict(user=' '), dict(model_id=''), dict(filters={'difficulty': 3}), dict(filters=['tags'])):
        with pytest.raises(ValueError):
            request(**bad)
    assert request(k=1).k == 1 and request(k=10).k == 10
    assert request(filters={'tags': ['dp'], 'rating_min': 800}).filters['rating_min'] == 800


def test_invalid_filter_values_are_rejected_by_candidate_building(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    with pytest.raises(ValueError):
        recommend(request('u5', filters={'rating_min': 2000, 'rating_max': 1000}), train_popularity(view), view)


def test_user_with_no_candidates_gets_an_empty_result(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    result = recommend(request('u7'), train_popularity(view), view)
    assert (result.status, result.candidate_count, result.result_count, result.fallback_flags) == ('empty', 0, 0, ())
    assert result.ranked.items == () and result.result_mode == 'personalized'


def test_short_candidate_list_is_never_padded(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    result = recommend(request('u5', k=10, filters={'rating_min': 1700}), train_popularity(view), view)
    assert [i.problem_id for i in result.ranked.items] == ['1/F'] and result.candidate_count == 1


def test_recommend_many_equals_per_request_recommend(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend, recommend_many
    bundle = train_popularity(view)
    requests = [request('u1', k=3), request('u5', k=5, filters={'tags': ['dp']}), request('u7'),
                request('u2', k=2), request('u5', k=4)]
    batch = recommend_many(requests, bundle, view)
    assert batch == [recommend(r, bundle, view) for r in requests]
    assert [r.ranked.user_id for r in batch] == ['u1', 'u5', 'u7', 'u2', 'u5']
    assert recommend_many([], bundle, view) == []


def test_ranked_list_carries_the_candidate_set_id(view):
    from pers.models.popularity import train_popularity
    from pers.recommendation.candidates import build_candidates
    from pers.recommendation.service import recommend
    bundle = train_popularity(view)
    for filters in (None, {'rating_min': 1000}):
        candidate_set = build_candidates(view, 'u1', filters)
        result = recommend(request('u1', filters=filters), bundle, view)
        assert result.ranked.candidate_set_id == candidate_set.candidate_set_id
        assert recommend(request('u1', filters=filters), bundle, view, candidate_set) == result


def test_supplied_candidate_sets_must_match_request_and_view(view, make_as_of):
    from pers.models.popularity import train_popularity
    from pers.recommendation.candidates import build_candidates
    from pers.recommendation.service import recommend, recommend_many
    bundle = train_popularity(view)
    with pytest.raises(ValueError, match='candidate set'):
        recommend(request('u5'), bundle, view, build_candidates(view, 'u1'))  # wrong user
    other = make_as_of(EVENTS, PROBLEMS, view_id='view-other')
    with pytest.raises(ValueError, match='candidate set'):
        recommend(request('u5'), bundle, view, build_candidates(other, 'u5'))  # wrong view
    with pytest.raises(ValueError, match='candidate set'):
        recommend_many([request('u5'), request('u1')], bundle, view, [build_candidates(view, 'u5')])  # wrong count


def test_service_result_feeds_the_evaluator(view, tmp_path):
    from pers.core.contracts import LabelSet
    from pers.evaluation.metrics import evaluate
    from pers.models.popularity import train_popularity
    from pers.recommendation.service import recommend
    result = recommend(request('u5', k=3), train_popularity(view), view)
    labels = LabelSet('label-u5', result.ranked.candidate_set_id, 'u5', CUTOFF, datetime(2025, 3, 1, tzinfo=timezone.utc),
                      ('1/B',), (), {})
    band = tmp_path / 'band-fixture.yaml'
    band.write_text(yaml.safe_dump(dict(schema_version='0.1', challenge_band=dict(delta_low=-100, delta_high=200))),
                    encoding='utf-8')
    report = evaluate([result.ranked], [labels], {'u5': _no_profile()}, band)
    assert report.users[0].list_length == 3 and report.users[0].positives == 1
    assert report.users[0].recall == 1.0  # 1/B is ranked 2nd of A, B, C


def _no_profile():
    from pers.core.contracts import UserProfile
    return UserProfile('u5', CUTOFF, None, {}, {}, {}, frozenset(), 'fixture-estimator', {},
                       {'view_id': 'view-synthetic', 'snapshot_id': 'snapshot-synthetic'})


def test_recommendation_result_contract_is_validated(view):
    from pers.core.contracts import RankedItem, RankedList, RecommendationResult
    item = RankedItem('1/A', 1.0, 'popularity', 800, ('dp',))
    base = dict(status='ok', result_mode='personalized', ranked=RankedList('u', 'cs', (item,)), candidate_count=3,
                result_count=1, model_id='m', data_cutoff=CUTOFF, fallback_flags=())
    assert RecommendationResult(**base).result_count == 1
    for change in (dict(status='done'), dict(result_mode='live'), dict(result_count=2), dict(candidate_count=0),
                   dict(status='empty'), dict(data_cutoff=datetime(2025, 1, 1)), dict(ranked='list'),
                   dict(fallback_flags=('missing_score', 'cold_item')), dict(fallback_flags=('x', 'x')),
                   dict(model_id=''), dict(candidate_count=-1), dict(result_count=True)):
        with pytest.raises(ValueError):
            RecommendationResult(**{**base, **change})
    too_many = RankedList('u', 'cs', tuple(RankedItem(f'1/{n}', 1.0, 's', None, ()) for n in range(11)))
    with pytest.raises(ValueError):
        RecommendationResult(**{**base, 'ranked': too_many, 'candidate_count': 11, 'result_count': 11})
    empty = RecommendationResult(**{**base, 'status': 'empty', 'ranked': RankedList('u', 'cs', ()),
                                    'candidate_count': 0, 'result_count': 0})
    assert empty.ranked.items == ()


def test_model_bundle_contract_is_validated(view):
    from pers.models.base import ModelBundle
    base = dict(model_id='m', family='f', cutoff=CUTOFF, snapshot_id='s', view_id='v', primary_source='p',
                scorer=StubScorer({}), artifacts={'n': 1})
    assert ModelBundle(**base).artifacts['n'] == 1
    for change in (dict(model_id=''), dict(family=' '), dict(cutoff=datetime(2025, 1, 1)), dict(primary_source=''),
                   dict(scorer=object()), dict(artifacts=[1])):
        with pytest.raises(ValueError):
            ModelBundle(**{**base, **change})
    with pytest.raises(TypeError):
        ModelBundle(**base).artifacts['n'] = 2  # read-only mapping

