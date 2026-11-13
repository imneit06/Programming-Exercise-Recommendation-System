"""Synthetic fixtures only: scorer contract, Popularity baseline and the shared ranking service.

Every expectation is computed by hand from the fixture below; nothing here is a research result.
"""
import math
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



# ---- Content-based baseline (P08b). All band/tau/weight values below are FIXTURE values, not research choices. ----

CONTENT_PROBLEMS = [dict(problem_id='2/A', rating=1000, tags=['dp']),
                    dict(problem_id='2/B', rating=1200, tags=['dp', 'graphs']),
                    dict(problem_id='2/C', rating=1400, tags=['math']),
                    dict(problem_id='2/D', rating=1600, tags=[]),
                    dict(problem_id='2/E', rating=None, tags=['dp']),  # unrated: never a candidate
                    dict(problem_id='2/F', rating=1100, tags=['dp']),
                    dict(problem_id='2/G', rating=1500, tags=['math'])]
CONTENT_EVENTS = [('someone', '2/A', 'OK', '2024-02-01', True)]
IDS = ['2/A', '2/B', '2/C', '2/D', '2/E', '2/F', '2/G']
# Fixture config: band [-100, 200], weights 0.6 / 0.4, tau 100. Global proficiency 1200 for the main profile.
S10 = math.sqrt(10)
S5 = math.sqrt(5)
TOPIC = {'2/A': 3 / S10, '2/B': 2 / S5, '2/C': 0.0, '2/D': 0.0, '2/E': 3 / S10, '2/F': 3 / S10, '2/G': 0.0}
# gap = rating - 1200: A -200 (d=100), B 0 (in), C +200 (upper edge, in), D +400 (d=200), F -100 (lower edge, in),
# G +300 (d=100, mirror of A). E has no rating.
DIFFICULTY = {'2/A': math.exp(-1), '2/B': 1.0, '2/C': 1.0, '2/D': math.exp(-2), '2/E': None, '2/F': 1.0,
              '2/G': math.exp(-1)}


def content_config(tmp_path, name='content-fixture.yaml', **changes):
    config = dict(schema_version='0.1', challenge_band=dict(delta_low=-100, delta_high=200),
                  content=dict(weight_topic=0.6, weight_difficulty=0.4, tau=100))
    config.update(changes)
    path = tmp_path / name
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    return path


def content_profile(user='u1', global_proficiency=1200.0, preferences=None, skills=None, version='fixture-estimator'):
    from pers.core.contracts import UserProfile
    prefs = {'dp': 0.75, 'graphs': 0.25} if preferences is None else preferences
    return UserProfile(user, CUTOFF, global_proficiency, skills or {}, prefs, {}, frozenset(), version, {},
                       {'view_id': 'view-synthetic', 'snapshot_id': 'snapshot-synthetic'})


@pytest.fixture
def content_view(make_as_of):
    return make_as_of(CONTENT_EVENTS, CONTENT_PROBLEMS)


def content_scorer(content_view, tmp_path, profiles, **config_changes):
    from pers.models.content import train_content
    return train_content(content_view, profiles, content_config(tmp_path, **config_changes))


def test_content_topic_score_is_cosine_of_preferences_and_binary_tags(content_view, tmp_path):
    # prefs {dp .75, graphs .25}: |u| = sqrt(.625). {dp}: .75/|u|; {dp,graphs}: 1/(|u|*sqrt2); {math}: 0; no tags: 0.
    # weights 1/0 and a very wide band make the final score equal to the Topic component.
    wide = dict(challenge_band=dict(delta_low=-5000, delta_high=5000),
                content=dict(weight_topic=1.0, weight_difficulty=0.0, tau=100))
    scorer = content_scorer(content_view, tmp_path, {'u1': content_profile()}, **wide).scorer
    scores = scorer.score('u1', ['2/A', '2/B', '2/C', '2/D'])
    assert scores['2/A'] == (pytest.approx(0.75 / math.sqrt(0.625)), 'content')
    assert scores['2/B'] == (pytest.approx(1 / math.sqrt(0.625 * 2)), 'content')
    assert scores['2/C'] == (0.0, 'content')
    assert scores['2/D'] == (0.0, 'content')  # item without tags: Topic 0.0, not unavailable
    assert 0.0 <= scores['2/A'][0] <= 1.0


def test_content_difficulty_score_band_edges_and_symmetric_decay(content_view, tmp_path):
    # weights 0/1: score equals the Difficulty component. Gap = rating - 1200, band [-100, 200], tau 100.
    only = dict(content=dict(weight_topic=0.0, weight_difficulty=1.0, tau=100))
    scores = content_scorer(content_view, tmp_path, {'u1': content_profile()}, **only).scorer.score(
        'u1', ['2/A', '2/B', '2/C', '2/D', '2/F', '2/G'])
    values = {pid: score for pid, (score, _) in scores.items()}
    assert values['2/B'] == 1.0  # gap 0: inside
    assert values['2/F'] == 1.0  # gap -100: lower edge is inclusive
    assert values['2/C'] == 1.0  # gap +200: upper edge is inclusive
    assert values['2/A'] == pytest.approx(math.exp(-1))  # gap -200: distance 100 below the band
    assert values['2/G'] == pytest.approx(math.exp(-1))  # gap +300: distance 100 above; same distance, same score
    assert values['2/D'] == pytest.approx(math.exp(-2))  # gap +400: distance 200
    assert {source for _, source in scores.values()} == {'content'}


def test_content_combines_topic_and_difficulty_with_the_configured_weights(content_view, tmp_path):
    scorer = content_scorer(content_view, tmp_path, {'u1': content_profile()}).scorer
    scores = scorer.score('u1', ['2/A', '2/B', '2/C', '2/D', '2/F', '2/G'])
    for pid, (score, source) in scores.items():
        assert source == 'content'
        assert score == pytest.approx(0.6 * TOPIC[pid] + 0.4 * DIFFICULTY[pid])
    assert scores['2/A'][0] == pytest.approx(0.6 * 3 / S10 + 0.4 * math.exp(-1))


def test_content_difficulty_uses_tag_skills_and_uncertain_fallback_still_scores(content_view, tmp_path):
    from pers.core.contracts import TagSkill
    only = dict(content=dict(weight_topic=0.0, weight_difficulty=1.0, tau=100))
    profile = content_profile(skills={'dp': TagSkill(700.0, 5.0, True)})  # graphs unknown -> global 1200, uncertain
    scores = content_scorer(content_view, tmp_path, {'u1': profile}, **only).scorer.score('u1', ['2/A', '2/B', '2/C'])
    # A (1000, dp): effective 700, gap 300, distance 100. B (1200, dp+graphs): effective (700+1200)/2 = 950, gap 250,
    # distance 50. C (1400, math): math unknown -> global 1200 (uncertain), gap 200 = upper edge.
    assert scores['2/A'] == (pytest.approx(math.exp(-1)), 'content')
    assert scores['2/B'] == (pytest.approx(math.exp(-0.5)), 'content')
    assert scores['2/C'] == (1.0, 'content')


def test_content_user_without_preferences_uses_difficulty_only_flag(content_view, tmp_path):
    # Renormalised over the available component: 0.4 * D / 0.4 = D, not 0.4 * D.
    scorer = content_scorer(content_view, tmp_path, {'u1': content_profile(preferences={})}).scorer
    scores = scorer.score('u1', ['2/A', '2/B', '2/D'])
    assert scores['2/A'] == (pytest.approx(math.exp(-1)), 'content_difficulty_only')
    assert scores['2/B'] == (1.0, 'content_difficulty_only')
    assert scores['2/D'] == (pytest.approx(math.exp(-2)), 'content_difficulty_only')


def test_content_user_with_unknown_proficiency_uses_topic_only_flag(content_view, tmp_path):
    scorer = content_scorer(content_view, tmp_path, {'u1': content_profile(global_proficiency=None)}).scorer
    scores = scorer.score('u1', ['2/A', '2/B', '2/C'])
    assert scores['2/A'] == (pytest.approx(3 / S10), 'content_topic_only')  # renormalised: 0.6 * T / 0.6
    assert scores['2/B'] == (pytest.approx(2 / S5), 'content_topic_only')
    assert scores['2/C'] == (0.0, 'content_topic_only')


def test_content_item_without_rating_falls_back_to_topic_only(content_view, tmp_path):
    scorer = content_scorer(content_view, tmp_path, {'u1': content_profile()}).scorer
    assert scorer.score('u1', ['2/E']) == {'2/E': (pytest.approx(3 / S10), 'content_topic_only')}


def test_content_without_evidence_is_missing_never_zero(content_view, tmp_path):
    profiles = {'blank': content_profile('blank', global_proficiency=None, preferences={})}
    scorer = content_scorer(content_view, tmp_path, profiles).scorer
    expected = {'2/A': (None, 'content_no_evidence'), '2/B': (None, 'content_no_evidence')}
    assert scorer.score('blank', ['2/A', '2/B']) == expected
    assert scorer.score('absent-from-profiles', ['2/A', '2/B']) == expected  # no profile: no evidence, no error


def test_content_zero_weight_on_the_only_available_component_is_missing(content_view, tmp_path):
    only_topic = dict(content=dict(weight_topic=1.0, weight_difficulty=0.0, tau=100))
    only_difficulty = dict(content=dict(weight_topic=0.0, weight_difficulty=1.0, tau=100))
    no_proficiency, no_preferences = content_profile(global_proficiency=None), content_profile(preferences={})
    scorer = content_scorer(content_view, tmp_path, {'u1': no_preferences}, **only_topic).scorer
    assert scorer.score('u1', ['2/A']) == {'2/A': (None, 'content_no_evidence')}  # only Difficulty, weight 0: no 0/0
    scorer = content_scorer(content_view, tmp_path, {'u1': no_proficiency}, **only_difficulty).scorer
    assert scorer.score('u1', ['2/A']) == {'2/A': (None, 'content_no_evidence')}  # only Topic, weight 0: no 0/0
    scorer = content_scorer(content_view, tmp_path, {'u1': no_preferences}, **only_difficulty).scorer
    assert scorer.score('u1', ['2/B']) == {'2/B': (1.0, 'content_difficulty_only')}
    scorer = content_scorer(content_view, tmp_path, {'u1': no_proficiency}, **only_topic).scorer
    assert scorer.score('u1', ['2/A']) == {'2/A': (pytest.approx(3 / S10), 'content_topic_only')}


def test_content_scorer_contract(content_view, tmp_path):
    profile = content_profile()
    profiles = {'u1': profile}
    scorer = content_scorer(content_view, tmp_path, profiles).scorer
    ids = ['2/G', '2/A', '2/E', '2/D']
    first = scorer.score('u1', ids)
    assert set(first) == set(ids) and len(first) == len(ids)
    assert all(type(score) is float for score, _ in first.values())
    assert scorer.score('u1', ids) == first  # deterministic, no state mutated by scoring
    assert profiles == {'u1': profile} and profile == content_profile()  # inputs untouched
    with pytest.raises(ValueError, match='catalog'):
        scorer.score('u1', ['2/A', '9/UNKNOWN'])
    assert scorer.score('u1', []) == {}


def test_content_scorer_ignores_later_changes_to_the_profiles_mapping(content_view, tmp_path):
    profiles = {'u1': content_profile()}
    scorer = content_scorer(content_view, tmp_path, profiles).scorer
    before = scorer.score('u1', ['2/A'])
    profiles.clear()
    assert scorer.score('u1', ['2/A']) == before


def test_content_bundle_metadata_and_audit_artifacts(content_view, tmp_path):
    profiles = {'u1': content_profile(version='est-v1'), 'u2': content_profile('u2', version='est-v2'),
                'u3': content_profile('u3', version='est-v1')}
    bundle = content_scorer(content_view, tmp_path, profiles)
    assert (bundle.model_id, bundle.family, bundle.primary_source) == ('content', 'content', 'content')
    assert (bundle.view_id, bundle.snapshot_id, bundle.cutoff) == (content_view.view_id, content_view.snapshot_id, CUTOFF)
    assert bundle.artifacts['component_policy'] == 'renormalise_available_v0'
    assert bundle.artifacts['estimator_versions'] == ('est-v1', 'est-v2')
    assert dict(bundle.artifacts['challenge_band']) == dict(delta_low=-100, delta_high=200)
    assert dict(bundle.artifacts['content']) == dict(weight_topic=0.6, weight_difficulty=0.4, tau=100)
    from pers.models.content import train_content
    assert train_content(content_view, profiles, content_config(tmp_path), model_id='content-x').model_id == 'content-x'


def test_content_rejects_a_non_as_of_input(tmp_path):
    from pers.models.content import train_content
    with pytest.raises(ValueError):
        train_content('labels', {}, content_config(tmp_path))


def test_content_ranks_through_the_service_and_feeds_the_evaluator(content_view, tmp_path):
    from pers.core.contracts import LabelSet
    from pers.evaluation.metrics import evaluate
    from pers.recommendation.service import recommend_many
    profiles = {'u1': content_profile(), 'blank': content_profile('blank', None, {})}
    config = content_config(tmp_path)
    bundle = content_scorer(content_view, tmp_path, profiles)
    results = recommend_many([request('u1', model_id='content'), request('blank', k=3, model_id='content')],
                             bundle, content_view)
    # u1 (all rated problems are candidates; 2/E is unrated). Scores 0.6 * Topic + 0.4 * Difficulty:
    # F .969 (dp, in band) > B .937 > A .716 > C .4 (Topic 0, in band) > G .147 > D .054
    assert [(i.problem_id, i.score_source) for i in results[0].ranked.items] == [
        ('2/F', 'content'), ('2/B', 'content'), ('2/A', 'content'), ('2/C', 'content'), ('2/G', 'content'),
        ('2/D', 'content')]
    assert results[0].ranked.items[0].score == pytest.approx(0.6 * 3 / S10 + 0.4)
    assert results[0].fallback_flags == ()
    # blank has no evidence: every score is None, ranked by problem ID, flagged as a missing score.
    assert [(i.problem_id, i.score) for i in results[1].ranked.items] == [('2/A', None), ('2/B', None), ('2/C', None)]
    assert results[1].fallback_flags == ('content_no_evidence', 'missing_score')
    labels = LabelSet('label-u1', results[0].ranked.candidate_set_id, 'u1', CUTOFF,
                      datetime(2025, 3, 1, tzinfo=timezone.utc), ('2/B',), (), {})
    report = evaluate([results[0].ranked], [labels], {'u1': profiles['u1']}, config)  # same band block as the scorer
    assert report.users[0].positives == 1 and report.users[0].recall == 1.0


@pytest.mark.parametrize('change', [
    dict(schema_version='0.2'),
    dict(extra_block=1),
    dict(challenge_band=dict(delta_low=-100)),
    dict(challenge_band=dict(delta_low=-100, delta_high=200, delta_mid=0)),
    dict(challenge_band=dict(delta_low=300, delta_high=200)),
    dict(challenge_band=dict(delta_low=True, delta_high=200)),
    dict(challenge_band=dict(delta_low=-100, delta_high=float('inf'))),
    dict(challenge_band=dict(delta_low=float('nan'), delta_high=200)),
    dict(challenge_band=dict(delta_low='-100', delta_high=200)),
    dict(challenge_band=None),
    dict(content=dict(weight_topic=0.6, weight_difficulty=0.4)),
    dict(content=dict(weight_topic=0.6, weight_difficulty=0.4, tau=100, extra=1)),
    dict(content=dict(weight_topic=0.5, weight_difficulty=0.4, tau=100)),
    dict(content=dict(weight_topic=1.2, weight_difficulty=-0.2, tau=100)),
    dict(content=dict(weight_topic=0.6, weight_difficulty=0.4, tau=0)),
    dict(content=dict(weight_topic=0.6, weight_difficulty=0.4, tau=-5)),
    dict(content=dict(weight_topic=0.6, weight_difficulty=0.4, tau=float('inf'))),
    dict(content=dict(weight_topic=float('nan'), weight_difficulty=0.4, tau=100)),
    dict(content=dict(weight_topic=True, weight_difficulty=0.0, tau=100)),
    dict(content=dict(weight_topic=0.6, weight_difficulty=0.4, tau=True)),
    dict(content=None),
])
def test_content_config_fails_closed(content_view, tmp_path, change):
    from pers.models.content import train_content
    with pytest.raises(ValueError):
        train_content(content_view, {}, content_config(tmp_path, **change))


@pytest.mark.parametrize('drop', ['schema_version', 'challenge_band', 'content'])
def test_content_config_requires_every_top_level_key(content_view, tmp_path, drop):
    from pers.models.content import train_content
    path = content_config(tmp_path)
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    del config[drop]
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(ValueError):
        train_content(content_view, {}, path)


def test_content_config_rejects_non_mapping_files(content_view, tmp_path):
    from pers.models.content import train_content
    path = tmp_path / 'list-fixture.yaml'
    path.write_text('- 1\n- 2\n', encoding='utf-8')
    with pytest.raises(ValueError):
        train_content(content_view, {}, path)



# ---- BPR-MF baseline (P08c). Fixture hyperparameters below (factors, regularization, learning_rate, num_threads)
# are NOT research choices; only iterations = 20 is the user's provisional value. ----

BPR_POSITIVES = {('u1', '1/A'), ('u1', '1/B'), ('u2', '1/A'), ('u2', '1/B'), ('u2', '1/C'), ('u3', '1/A'),
                 ('u4', '1/C'), ('u4', '1/F')}  # distinct train-eligible Accepted pairs of EVENTS; D/E/u6/u7 are not train


def bpr_config(tmp_path, name='bpr-fixture.yaml', bpr=..., **changes):
    config = dict(schema_version='0.1',
                  bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)
                  if bpr is ... else bpr)
    config.update(changes)
    path = tmp_path / name
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    return path


def bpr_bundle(view, tmp_path, seed=7, **kwargs):
    from pers.models.bpr import train_bpr
    return train_bpr(view, bpr_config(tmp_path), seed, **kwargs)


def test_bpr_binary_input_ignores_repeated_ac(view):
    from pers.models.bpr import _interaction_matrix
    matrix, user_index, item_index = _interaction_matrix(view)
    assert set(user_index) == {'u1', 'u2', 'u3', 'u4'}  # u6/u7 only have VIRTUAL activity; u5 has none
    assert set(item_index) == {'1/A', '1/B', '1/C', '1/F'}  # D/E were solved only by non-train events
    assert matrix.shape == (4, 4) and matrix.nnz == len(BPR_POSITIVES) == 8
    assert set(matrix.data.tolist()) == {1.0}  # u1 solved 1/A twice: still weight 1
    pairs = {(user, item) for user, row in user_index.items() for item, col in item_index.items() if matrix[row, col]}
    assert pairs == BPR_POSITIVES  # u1's WRONG_ANSWER on 1/C is not a positive
    assert sorted(user_index.values()) == [0, 1, 2, 3] and sorted(item_index.values()) == [0, 1, 2, 3]


def test_future_labels_do_not_filter_training_negatives(view, make_as_of, tmp_path):
    import inspect
    from pers.models.bpr import train_bpr
    assert list(inspect.signature(train_bpr).parameters) == ['as_of', 'config_path', 'seed', 'model_id', 'fallback']
    bundle = bpr_bundle(view, tmp_path)
    assert bundle.artifacts['verify_negative_samples'] is True  # negatives: the backend's own sampling over train
    assert set(bundle.artifacts['item_index']) == {'1/A', '1/B', '1/C', '1/F'}  # nothing outside the as-of events
    later = make_as_of(EVENTS + [('u3', '1/D', 'OK', '2025-02-01', True)], PROBLEMS, view_id='view-with-future')
    with pytest.raises(ValueError, match='future event'):
        train_bpr(later, bpr_config(tmp_path), 7)  # a later Accepted is refused, never used or excluded


def test_cold_item_uses_declared_floor_not_random_factors(view, tmp_path):
    ids = ['1/C', '1/D', '1/E', '1/F']  # u1's candidates: C, F warm; D, E have no train positive
    for seed in (1, 2):
        scores = bpr_bundle(view, tmp_path, seed=seed).scorer.score('u1', ids)
        warm = {pid: score for pid, (score, source) in scores.items() if source == 'bpr'}
        assert set(warm) == {'1/C', '1/F'}
        assert scores['1/D'] == scores['1/E'] == (min(warm.values()) - 1.0, 'cold_item')
        assert all(scores[pid][0] < score for pid in ('1/D', '1/E') for score in warm.values())
    assert bpr_bundle(view, tmp_path).scorer.score('u1', ['1/D', '1/E']) == {
        '1/D': (0.0, 'cold_item'), '1/E': (0.0, 'cold_item')}  # no warm candidate for this user: floor 0.0


def test_bpr_warm_scores_are_the_dot_product_of_stored_factors(view, tmp_path):
    import numpy as np
    bundle = bpr_bundle(view, tmp_path)
    scorer = bundle.scorer
    user_index, item_index = bundle.artifacts['user_index'], bundle.artifacts['item_index']
    scores = scorer.score('u2', ['1/A', '1/F', '1/D'])
    for pid in ('1/A', '1/F'):
        expected = float(np.dot(scorer.user_factors[user_index['u2']], scorer.item_factors[item_index[pid]]))
        assert scores[pid] == (pytest.approx(expected), 'bpr')
    assert scorer.user_factors.shape[0] == 4 and scorer.item_factors.shape[0] == 4
    assert scorer.user_factors.shape[1] == scorer.item_factors.shape[1]  # backend layout incl. its bias column


def test_known_user_without_embedding_uses_flagged_content_fallback(view, tmp_path):
    from pers.models.content import train_content
    from pers.recommendation.service import recommend
    content = train_content(view, {'u6': content_profile('u6')}, content_config(tmp_path))
    bundle = bpr_bundle(view, tmp_path, fallback=content.scorer)
    ids = ['1/A', '1/B', '1/C', '1/F']  # u6 solved D and E (VIRTUAL): not candidates; u6 has no train positive
    inner = content.scorer.score('u6', ids)
    assert bundle.scorer.score('u6', ids) == {pid: (score, 'user_fallback_' + source)
                                             for pid, (score, source) in inner.items()}
    result = recommend(request('u6', model_id='bpr'), bundle, view)
    assert {i.problem_id for i in result.ranked.items} == set(ids)  # Accepted-at-cutoff problems stay excluded
    assert all(i.score_source.startswith('user_fallback_content') for i in result.ranked.items)
    assert result.fallback_flags == tuple(sorted({i.score_source for i in result.ranked.items}))
    assert bundle.scorer.score('u1', ['1/C'])['1/C'][1] == 'bpr'  # a user with an embedding never uses the fallback


def test_user_without_embedding_and_no_fallback_is_missing_not_zero(view, tmp_path):
    from pers.recommendation.service import recommend
    bundle = bpr_bundle(view, tmp_path)
    assert bundle.scorer.score('u6', ['1/A', '1/D']) == {'1/A': (None, 'user_no_embedding'),
                                                       '1/D': (None, 'user_no_embedding')}
    result = recommend(request('u6', model_id='bpr'), bundle, view)
    assert [(i.problem_id, i.score) for i in result.ranked.items] == [
        ('1/A', None), ('1/B', None), ('1/C', None), ('1/F', None)]
    assert result.fallback_flags == ('missing_score', 'user_no_embedding')


def test_bpr_scorer_contract_and_immutable_bundle(view, tmp_path):
    from types import MappingProxyType
    bundle = bpr_bundle(view, tmp_path)
    scorer = bundle.scorer
    ids = ['1/F', '1/D', '1/A', '1/C']
    first = scorer.score('u3', ids)
    assert set(first) == set(ids) and len(first) == len(ids)
    assert all(type(score) is float for score, _ in first.values())
    assert scorer.score('u3', ids) == first  # no state mutated by scoring
    assert scorer.score('u3', []) == {}
    assert scorer.score('u3', ['9/NEVER-SEEN']) == {'9/NEVER-SEEN': (0.0, 'cold_item')}  # unknown to the matrix: cold
    assert (bundle.model_id, bundle.family, bundle.primary_source) == ('bpr', 'bpr', 'bpr')
    assert (bundle.view_id, bundle.snapshot_id, bundle.cutoff) == (view.view_id, view.snapshot_id, CUTOFF)
    for name in ('user_index', 'item_index'):
        assert isinstance(bundle.artifacts[name], MappingProxyType)
        with pytest.raises(TypeError):
            bundle.artifacts[name]['x'] = 0
    with pytest.raises(TypeError):
        bundle.artifacts['seed'] = 1
    for factors in (scorer.user_factors, scorer.item_factors):
        with pytest.raises(ValueError):
            factors[0, 0] = 0.0  # read-only arrays
    with pytest.raises(AttributeError):
        scorer.user_factors = None  # frozen
    assert bpr_bundle(view, tmp_path, model_id='bpr-x').model_id == 'bpr-x'


def test_bpr_bundle_records_config_seed_backend_and_matrix(view, tmp_path):
    import implicit
    bundle = bpr_bundle(view, tmp_path, seed=11)
    artifacts = bundle.artifacts
    assert dict(artifacts['bpr']) == dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20,
                                         num_threads=1)
    assert (artifacts['seed'], artifacts['num_threads'], artifacts['implicit_version']) == (11, 1, implicit.__version__)
    assert (artifacts['matrix_shape'], artifacts['matrix_nnz']) == ((4, 4), 8)
    assert artifacts['verify_negative_samples'] is True
    assert dict(artifacts['user_index']).keys() == {'u1', 'u2', 'u3', 'u4'}


def test_bpr_same_seed_and_one_thread_gives_identical_scores(view, tmp_path):
    ids = ['1/A', '1/B', '1/C', '1/F']
    first = bpr_bundle(view, tmp_path, seed=5).scorer.score('u2', ids)
    assert bpr_bundle(view, tmp_path, seed=5).scorer.score('u2', ids) == first
    assert bpr_bundle(view, tmp_path, seed=6).scorer.score('u2', ids) != first  # the seed is actually used


def test_bpr_rejects_a_non_as_of_input_and_bad_seeds(view, tmp_path):
    from pers.models.bpr import train_bpr
    with pytest.raises(ValueError):
        train_bpr('labels', bpr_config(tmp_path), 7)
    for seed in (True, 1.5, '1', None, -1):
        with pytest.raises(ValueError, match='seed'):
            train_bpr(view, bpr_config(tmp_path), seed)


@pytest.mark.parametrize('change', [
    dict(schema_version='0.2'),
    dict(extra_block=1),
    dict(bpr=None),
    dict(bpr=[4]),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1, extra=1)),
    dict(bpr=dict(regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, num_threads=1)),  # iterations has no default
    dict(bpr=dict(factors=0, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4.0, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=True, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=0, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=True, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=0)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=-1)),
    dict(bpr=dict(factors=4, regularization=0.0, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=-0.01, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=float('nan'), learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=float('inf'), iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=0.01, learning_rate=0, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization=True, learning_rate=0.05, iterations=20, num_threads=1)),
    dict(bpr=dict(factors=4, regularization='0.01', learning_rate=0.05, iterations=20, num_threads=1)),
])
def test_bpr_config_fails_closed(view, tmp_path, change):
    from pers.models.bpr import train_bpr
    with pytest.raises(ValueError):
        train_bpr(view, bpr_config(tmp_path, **change), 7)


@pytest.mark.parametrize('drop', ['schema_version', 'bpr'])
def test_bpr_config_requires_every_top_level_key(view, tmp_path, drop):
    from pers.models.bpr import train_bpr
    path = bpr_config(tmp_path)
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    del config[drop]
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(ValueError):
        train_bpr(view, path, 7)


def test_bpr_config_rejects_non_mapping_files(view, tmp_path):
    from pers.models.bpr import train_bpr
    path = tmp_path / 'list-fixture.yaml'
    path.write_text('- 1\n- 2\n', encoding='utf-8')
    with pytest.raises(ValueError):
        train_bpr(view, path, 7)


def test_bpr_ranks_through_recommend_many_and_feeds_the_evaluator(view, tmp_path):
    from pers.core.contracts import LabelSet
    from pers.evaluation.metrics import evaluate
    from pers.recommendation.service import recommend_many
    bundle = bpr_bundle(view, tmp_path)
    requests = [request('u1', k=3, filters={'rating_min': 1000}, model_id='bpr'), request('u5', k=10, model_id='bpr'),
                request('u4', k=2, model_id='bpr')]
    results = recommend_many(requests, bundle, view)
    assert results == recommend_many(requests, bundle, view)
    items = results[0].ranked.items
    ids = [item.problem_id for item in items]
    assert len(ids) == len(set(ids)) <= 3 and not {'1/A', '1/B'} & set(ids)  # u1 already solved A, B
    assert all(item.rating >= 1000 for item in items)
    warm = [item.problem_id for item in items if item.score_source == 'bpr']
    assert ids[:len(warm)] == warm and set(warm) <= {'1/C', '1/F'}  # cold D/E (floor) only ever below warm C/F
    assert {item.score_source for item in items[len(warm):]} <= {'cold_item'}
    assert {i.score_source for i in results[1].ranked.items} == {'user_no_embedding'}  # u5: no train positive, no fallback
    assert results[1].fallback_flags == ('missing_score', 'user_no_embedding')
    labels = LabelSet('label-u4', results[2].ranked.candidate_set_id, 'u4', CUTOFF,
                      datetime(2025, 3, 1, tzinfo=timezone.utc), ('1/B',), (), {})
    report = evaluate([results[2].ranked], [labels], {'u4': content_profile('u4')}, content_config(tmp_path))
    assert report.users[0].list_length == 2 and report.users[0].positives == 1


# ---- Validation experiment runner (P08d). Fixture values only; they are NOT research parameters, and the
# profile/band/content/BPR numbers below are placeholders for the synthetic frozen dataset in `validation_run`. ----

def _sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_yaml(path, data):
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    return path


def _experiments_setup(run_path, tmp_path):
    paths = dict(
        profiles_config=_write_yaml(tmp_path / 'profiles-fixture.yaml', dict(
            schema_version='0.1', challenge_band=dict(delta_low=-100, delta_high=200),
            estimator=dict(estimator_version='fixture-estimator', quantile=0.5, window='all', min_evidence=1,
                           quantile_method='linear', skill_smoothing_strength=0, tag_min_evidence=0))),
        content_config=content_config(tmp_path), bpr_config=bpr_config(tmp_path))
    config = dict(schema_version='0.1', run_config=str(run_path),
                  seeds=[11, 12, 13], run_id='fixture-run', output_root='out/runs',
                  **{name: dict(path=str(path), sha256=_sha(path)) for name, path in paths.items()})
    path = tmp_path / 'configs' / 'experiments.yaml'

    def write(**changes):
        config.update(changes)
        return _write_yaml(path, config)

    write()
    return path, config, write, paths


@pytest.fixture
def experiments(validation_run, tmp_path):
    """(experiments.yaml path, its dict, write(), sub-config paths) over the one-user synthetic frozen dataset."""
    return _experiments_setup(validation_run[0], tmp_path)


@pytest.fixture
def multi_experiments(multi_validation_run, tmp_path):
    """Same, over the four-user synthetic frozen dataset (see MULTI_HISTORY in conftest)."""
    return _experiments_setup(multi_validation_run[0], tmp_path)


def _strict_json(path):
    import json

    def forbid(token):
        raise AssertionError(f'non-strict JSON constant {token}')
    return json.loads(path.read_text(encoding='utf-8'), parse_constant=forbid)


def test_validation_run_writes_manifest_and_per_user_files(experiments, tmp_path):
    from pers.experiments import run_validation
    path, config, _, paths = experiments
    manifest_path = run_validation(path)
    assert manifest_path == tmp_path / 'out' / 'runs' / 'fixture-run' / 'manifest.json'
    manifest = _strict_json(manifest_path)
    assert (manifest['run_id'], manifest['stage'], manifest['seeds']) == ('fixture-run', 'validation', [11, 12, 13])
    assert manifest['test_labels_loaded'] is False and manifest['future_labels_used_by_trainers'] is False
    assert [m['run'] for m in manifest['models']] == ['popularity', 'content', 'bpr/seed-11', 'bpr/seed-12', 'bpr/seed-13']
    assert [m['seed'] for m in manifest['models']] == [None, None, 11, 12, 13]
    assert manifest['features']['cutoff'] == '2025-01-01T00:00:00Z' and manifest['features']['users'] == 1
    assert manifest['configs']['bpr_config']['sha256'] == config['bpr_config']['sha256']
    assert manifest['configs']['experiments_config']['sha256'] == _sha(path)
    assert set(manifest['environment']) >= {'python', 'dependencies', 'code_revision', 'working_tree_dirty', 'bpr_num_threads'}
    assert set(manifest['environment']['dependencies']) == {'numpy', 'scipy', 'duckdb', 'implicit'}
    assert manifest['environment']['bpr_num_threads'] == 1 and manifest['memory_method']
    popularity = manifest['models'][0]['report']
    assert popularity['users_evaluated'] == 1 and popularity['k'] == 10
    assert popularity['macro_ndcg'] == 1.0 and popularity['macro_recall'] == 1.0  # tie on 0 counts -> 10/B first
    for field in ('challenge_band_low', 'challenge_band_high', 'ranking_users', 'users_without_labels', 'macro_band_ratio',
                  'band_ratio_users', 'users_with_na_ratio', 'gap_mean', 'gap_quantiles', 'total_items', 'valid_items',
                  'missing_items', 'uncertain_items', 'short_lists'):
        assert field in popularity
    assert 'users' not in popularity  # per-user records live in per_user.json
    per_user = _strict_json(manifest_path.parent / 'per_user.json')
    assert list(per_user) == [m['run'] for m in manifest['models']]
    assert per_user['popularity'][0]['recall'] == 1.0 and per_user['popularity'][0]['item_gaps']


def test_manifest_records_fallback_statistics_timings_and_bundle_summaries(experiments):
    from pers.experiments import run_validation
    manifest = _strict_json(run_validation(experiments[0]))
    for model in manifest['models']:
        fallback = model['fallback']
        assert fallback['users_total'] == 1 and isinstance(fallback['users_with_fallback'], int)
        assert isinstance(fallback['users_empty'], int)
        assert sum(fallback['score_source_counts'].values()) == model['report']['total_items']
        assert isinstance(model['timing']['train_seconds'], float) and isinstance(model['timing']['score_seconds'], float)
        assert model['peak_memory_bytes'] is None or isinstance(model['peak_memory_bytes'], int)
        assert model['primary_source'] == model['model']
    bpr = manifest['models'][2]['artifacts']
    assert bpr['has_user_fallback'] is True and bpr['seed'] == 11 and bpr['verify_negative_samples'] is True
    assert set(bpr['user_index']) == {'count', 'sha256'} and set(bpr['item_index']) == {'count', 'sha256'}
    assert manifest['models'][1]['artifacts']['challenge_band'] == {'delta_high': 200, 'delta_low': -100}
    assert manifest['models'][0]['artifacts'] == {'scored_problems': 1}


def test_peak_memory_is_a_positive_integer_on_windows_and_none_elsewhere():
    import sys
    from pers.experiments import _peak_working_set
    value = _peak_working_set()
    assert (isinstance(value, int) and value > 0) if sys.platform == 'win32' else value is None


def test_fallback_statistics_count_returned_sources():
    from pers.core.contracts import RankedItem, RankedList
    from pers.experiments import _fallback_stats

    def items(*sources):
        return tuple(RankedItem(f'1/{i}', 1.0, source, None, ()) for i, source in enumerate(sources))

    rows = [(RankedList('u1', 'c1', items('bpr', 'bpr')), ()),
            (RankedList('u2', 'c2', items('user_fallback_content', 'user_fallback_content')), ('user_fallback_content',)),
            (RankedList('u3', 'c3', items('bpr', 'cold_item')), ('cold_item',)),
            (RankedList('u4', 'c4', ()), ())]
    assert _fallback_stats(rows) == {'users_total': 4, 'users_with_fallback': 2, 'users_empty': 1,
                                     'score_source_counts': {'bpr': 3, 'cold_item': 1, 'user_fallback_content': 2}}


def test_runner_trains_and_ranks_before_any_label_file_is_opened(experiments, validation_run, monkeypatch):
    from pathlib import Path
    import pers.experiments as module
    labels_root = Path(validation_run[2][4]['validation_manifest']['path']).parent / 'labels'
    events = []
    original = Path.open

    def restricted(p, *args, **kwargs):
        if p.resolve().is_relative_to(labels_root.resolve()):
            events.append('labels')
        return original(p, *args, **kwargs)

    def spy(name):
        function = getattr(module, name)

        def wrapper(*args, **kwargs):
            events.append(name)
            return function(*args, **kwargs)
        return wrapper

    monkeypatch.setattr(Path, 'open', restricted)
    for name in ('train_popularity', 'train_content', 'train_bpr', 'recommend_many'):
        monkeypatch.setattr(module, name, spy(name))
    module.run_validation(experiments[0])
    assert events.count('train_bpr') == 3 and events.count('recommend_many') == 5
    assert events.count('labels') >= 1
    assert events.index('labels') > max(i for i, name in enumerate(events) if name != 'labels')


@pytest.mark.parametrize('target', ['experiments_config', 'profiles_config', 'content_config', 'bpr_config'])
def test_config_changed_during_ranking_blocks_before_labels_load(experiments, validation_run, monkeypatch, target, tmp_path):
    from pathlib import Path
    import pers.experiments as module
    path, _, _, paths = experiments
    changed = path if target == 'experiments_config' else paths[target]
    labels_root = Path(validation_run[2][4]['validation_manifest']['path']).parent / 'labels'
    original, original_open = module.recommend_many, Path.open
    opened = []

    def restricted(p, *args, **kwargs):
        if p.resolve().is_relative_to(labels_root.resolve()):
            opened.append(p)
        return original_open(p, *args, **kwargs)

    def mutate_then_rank(*args, **kwargs):
        with changed.open('a', encoding='utf-8') as stream:
            stream.write('\n# changed during ranking\n')
        return original(*args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError('changed config reached the evaluator')

    monkeypatch.setattr(Path, 'open', restricted)
    monkeypatch.setattr(module, 'recommend_many', mutate_then_rank)
    monkeypatch.setattr(module, 'evaluate', forbidden)
    with pytest.raises(ValueError, match='changed'):
        module.run_validation(path)
    assert not opened  # blocked inside ranking, before the guarded runner loads any label file
    assert not (tmp_path / 'out').exists()


def test_profiles_config_changed_during_evaluation_fails_the_run(experiments, monkeypatch, tmp_path):
    import pers.experiments as module
    path, _, _, paths = experiments
    original, calls = module.evaluate, []

    def mutate_after_first(*args, **kwargs):
        report = original(*args, **kwargs)
        if not calls:
            with paths['profiles_config'].open('a', encoding='utf-8') as stream:
                stream.write('\n# changed during evaluation\n')
        calls.append(1)
        return report

    monkeypatch.setattr(module, 'evaluate', mutate_after_first)
    with pytest.raises(ValueError, match='profiles_config changed'):
        module.run_validation(path)
    assert len(calls) == 5  # every group was evaluated; the check after the last one fired
    assert not (tmp_path / 'out').exists()


def test_manifest_is_written_last_so_a_failed_write_never_looks_complete(experiments, monkeypatch, tmp_path):
    from pathlib import Path
    import pers.experiments as module
    original = Path.open

    def fail_on_manifest(p, mode='r', *args, **kwargs):
        if p.name == 'manifest.json' and 'x' in mode:
            raise OSError('simulated disk failure')
        return original(p, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', fail_on_manifest)
    with pytest.raises(OSError, match='simulated'):
        module.run_validation(experiments[0])
    folder = tmp_path / 'out' / 'runs' / 'fixture-run'
    assert (folder / 'per_user.json').exists() and not (folder / 'manifest.json').exists()


@pytest.mark.parametrize('name', ['profiles_config', 'content_config', 'bpr_config'])
def test_wrong_pinned_checksum_blocks_before_training(experiments, monkeypatch, name):
    import pers.experiments as module
    path, config, write, _ = experiments
    write(**{name: dict(config[name], sha256='0' * 64)})
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='checksum'):
        module.run_validation(path)


def test_profiles_and_content_challenge_bands_must_be_equal(experiments, tmp_path, monkeypatch):
    import pers.experiments as module
    path, config, write, _ = experiments
    other = content_config(tmp_path, name='content-other-band.yaml', challenge_band=dict(delta_low=-100, delta_high=250))
    write(content_config=dict(path=str(other), sha256=_sha(other)))
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='challenge_band'):
        module.run_validation(path)


def test_an_existing_run_folder_is_never_overwritten(experiments):
    from pers.experiments import run_validation
    manifest = run_validation(experiments[0])
    before = {file.name: file.read_bytes() for file in manifest.parent.iterdir()}
    with pytest.raises(ValueError, match='already exists'):
        run_validation(experiments[0])
    assert {file.name: file.read_bytes() for file in manifest.parent.iterdir()} == before


@pytest.mark.parametrize('seeds', [[1, 2], [1, 1, 2], [True, 2, 3], [1, 2, -3], [1, 2, '3'], [1.0, 2, 3], 'abc', None])
def test_seeds_must_be_three_distinct_non_negative_integers(experiments, monkeypatch, seeds):
    import pers.experiments as module
    path, _, write, _ = experiments
    write(seeds=seeds)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='seeds'):
        module.run_validation(path)


@pytest.mark.parametrize('change', [dict(run_id='../escape'), dict(run_id=''), dict(run_id=7), dict(schema_version='0.2'),
                                    dict(extra_key=1), dict(profiles_config=dict(path='x.yaml')),
                                    dict(bpr_config=dict(path='x.yaml', sha256='not-a-hash'))])
def test_experiments_config_fails_closed(experiments, monkeypatch, change):
    import pers.experiments as module
    path, _, write, _ = experiments
    write(**change)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError):
        module.run_validation(path)


def test_experiments_config_requires_every_key(experiments, monkeypatch):
    import pers.experiments as module
    path, config, _, _ = experiments
    config.pop('seeds')
    _write_yaml(path, config)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='experiments config'):
        module.run_validation(path)


def test_profiles_must_match_their_user_and_the_as_of_cutoff():
    from types import SimpleNamespace
    from pers.experiments import _check_profiles
    as_of = SimpleNamespace(cutoff=CUTOFF)
    _check_profiles({'u1': content_profile('u1')}, as_of)
    with pytest.raises(ValueError, match='profile'):
        _check_profiles({'u2': content_profile('u1')}, as_of)
    with pytest.raises(ValueError, match='profile'):
        _check_profiles({'u1': content_profile('u1')}, SimpleNamespace(cutoff=datetime(2025, 7, 1, tzinfo=timezone.utc)))


def test_committed_pending_template_is_refused_before_any_run(project_root, monkeypatch):
    import pers.experiments as module
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('template reached the guarded runner'))
    template = project_root / 'configs' / 'experiments.yaml'
    data = yaml.safe_load(template.read_text(encoding='utf-8'))
    assert data['schema_version'] == '0.1' and data['pending_user_approval']
    assert not {'profiles_config', 'content_config', 'bpr_config', 'seeds', 'run_id'} & set(data)  # nothing resolved
    with pytest.raises(ValueError, match='pending user approval'):
        module.run_validation(template)


# ---- Hand-computed expectations over the four-user cohort (conftest MULTI_HISTORY). ----
# Candidates: Alice B,C,D,E (4); Bob B,D,E (3); Carol A,B,D,E (4); Dave A,B,C,D,E (5) -> total 16, min 3, median 4.0, max 5.
# Positives: Alice {B}, Bob {D}, Carol {B,E}, Dave {C} -> 5. BPR factors exist for Alice/Bob/Carol only (train AC);
# warm BPR items are A and C (train positives), so Alice ranks C first (source bpr), Carol A first, Bob has no warm
# candidate. Dave has a profile (topic preferences from a WRONG_ANSWER) but no factor -> Content fallback.

def test_manifest_counts_candidates_labels_and_fallbacks_for_a_multi_user_cohort(multi_experiments, multi_validation_run):
    from pers.experiments import run_validation
    users = multi_validation_run[1]
    alice, bob, carol, dave = (users[name] for name in ('Alice', 'Bob', 'Carol', 'Dave'))
    manifest_path = run_validation(multi_experiments[0])
    manifest = _strict_json(manifest_path)
    per_user = _strict_json(manifest_path.parent / 'per_user.json')
    features = manifest['features']
    assert features['users'] == 4
    assert features['candidates'] == {'users_total': 4, 'users_with_empty_candidate_set': 0, 'total': 16,
                                      'min': 3, 'median': 4.0, 'max': 5}
    assert isinstance(features['profiles_seconds'], float) and isinstance(features['candidate_sets_seconds'], float)
    assert 'train_seconds' in manifest['timing_note'] and 'profiles_seconds' in manifest['timing_note']
    assert 'missing_score' in manifest['definitions']['users_with_fallback']
    runs = {m['run']: m for m in manifest['models']}
    assert list(runs) == ['popularity', 'content', 'bpr/seed-11', 'bpr/seed-12', 'bpr/seed-13']
    for run, model in runs.items():
        report = model['report']
        assert (report['users_evaluated'], report['ranking_users'], report['users_without_labels']) == (4, 4, 0)
        assert report['total_positives'] == 5 and report['total_items'] == 16
        assert model['started_at'].endswith('Z') and model['started_at'] <= model['finished_at']
        rows = {row['user_id']: row for row in per_user[run]}
        assert len(rows) == 4
        assert {user: row['candidates'] for user, row in rows.items()} == {alice: 4, bob: 3, carol: 4, dave: 5}
        assert {user: row['positives'] for user, row in rows.items()} == {alice: 1, bob: 1, carol: 2, dave: 1}
        assert {user: row['list_length'] for user, row in rows.items()} == {alice: 4, bob: 3, carol: 4, dave: 5}
    # Popularity: A=2 (Alice, Bob), C=2 (Bob, Carol), others 0; ties by problem ID.
    assert runs['popularity']['fallback'] == {'users_total': 4, 'users_with_fallback': 0, 'users_empty': 0,
                                              'score_source_counts': {'popularity': 16}}
    ranked = lambda run, user: [problem for problem, _ in {row['user_id']: row for row in per_user[run]}[user]['item_gaps']]
    assert ranked('popularity', alice) == ['10/C', '10/B', '10/D', '10/E']
    # Content: only Dave (no Accepted -> no proficiency) loses the difficulty component.
    assert runs['content']['fallback'] == {'users_total': 4, 'users_with_fallback': 1, 'users_empty': 0,
                                           'score_source_counts': {'content': 11, 'content_topic_only': 5}}
    for seed in (11, 12, 13):
        run = f'bpr/seed-{seed}'
        assert runs[run]['fallback'] == {
            'users_total': 4, 'users_with_fallback': 4, 'users_empty': 0,
            'score_source_counts': {'bpr': 2, 'cold_item': 9, 'user_fallback_content_topic_only': 5}}
        assert ranked(run, alice) == ['10/C', '10/B', '10/D', '10/E']  # warm C above the cold floor
        assert ranked(run, carol) == ['10/A', '10/B', '10/D', '10/E']
        assert ranked(run, bob) == ['10/B', '10/D', '10/E']  # all cold: ties by problem ID
        assert ranked(run, dave) == ['10/A', '10/B', '10/C', '10/D', '10/E']  # Content fallback, topic only
        assert runs[run]['artifacts']['has_user_fallback'] is True
        assert runs[run]['artifacts']['user_index']['count'] == 3  # Dave has no factor
    assert runs['bpr/seed-11']['report']['macro_recall'] is not None


def test_candidate_summary_handles_empty_cohort_and_empty_candidate_sets():
    from pers.experiments import _candidate_summary
    assert _candidate_summary({}) == {'users_total': 0, 'users_with_empty_candidate_set': 0, 'total': 0,
                                      'min': None, 'median': None, 'max': None}
    assert _candidate_summary({'a': 0, 'b': 3, 'c': 5}) == {'users_total': 3, 'users_with_empty_candidate_set': 1,
                                                            'total': 8, 'min': 0, 'median': 3, 'max': 5}


def test_per_user_rows_carry_fallback_flags_and_ranked_score_sources(multi_experiments, multi_validation_run):
    from pers.experiments import run_validation
    users = multi_validation_run[1]
    alice, bob, carol, dave = (users[name] for name in ('Alice', 'Bob', 'Carol', 'Dave'))
    manifest_path = run_validation(multi_experiments[0])
    per_user = _strict_json(manifest_path.parent / 'per_user.json')
    definitions = _strict_json(manifest_path)['definitions']
    for key in ('gap_mean / gap_quantiles', 'per_user.candidates', 'per_user.fallback_flags', 'per_user.score_sources'):
        assert key in definitions
    assert 'pooled' in definitions['gap_mean / gap_quantiles'] and 'not averaged per user' in definitions['gap_mean / gap_quantiles']

    def row(run, user):
        return next(item for item in per_user[run] if item['user_id'] == user)

    for run in per_user:  # sources stay aligned one to one with the ranked list
        for item in per_user[run]:
            assert len(item['score_sources']) == len(item['item_gaps']) == item['list_length']
    assert row('popularity', alice)['score_sources'] == ['popularity'] * 4 and row('popularity', alice)['fallback_flags'] == []
    assert row('content', dave)['score_sources'] == ['content_topic_only'] * 5
    assert row('content', dave)['fallback_flags'] == ['content_topic_only'] and row('content', alice)['fallback_flags'] == []
    for seed in (11, 12, 13):
        run = f'bpr/seed-{seed}'
        assert row(run, alice)['score_sources'] == ['bpr', 'cold_item', 'cold_item', 'cold_item']
        assert row(run, carol)['score_sources'] == ['bpr', 'cold_item', 'cold_item', 'cold_item']
        assert row(run, alice)['fallback_flags'] == ['cold_item'] == row(run, carol)['fallback_flags']
        assert row(run, bob)['score_sources'] == ['cold_item'] * 3
        assert row(run, dave)['score_sources'] == ['user_fallback_content_topic_only'] * 5
        assert row(run, dave)['fallback_flags'] == ['user_fallback_content_topic_only']


def test_environment_lookup_failure_fails_before_any_trainer_or_the_guarded_runner(experiments, monkeypatch):
    from importlib import metadata
    import pers.experiments as module

    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(module.metadata, 'version', missing)
    for name in ('train_popularity', 'train_content', 'train_bpr', 'execute_validation'):
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('reached heavy work after a failed environment lookup'))
    with pytest.raises(metadata.PackageNotFoundError):
        module.run_validation(experiments[0])


# ---- Difficulty-aware Hybrid (P09a). Fixture values only: band [-100, 200], tau 100, cold_gap 0.1 and every weight
# below are NOT research choices. CF scores come from a stub (hand-computable) except where a real BPR bundle is named. ----

HYBRID_NAMES = ('popularity', 'content', 'cf', 'cf_topics', 'cf_difficulty', 'cf_topics_difficulty')
HYBRID_IDS = ['2/A', '2/B', '2/C', '2/D', '2/F', '2/G']
# u1 CF table: warm A 2.0, B -1.0, C 0.5, F 0.5 (tie); cold D, G.
CF_U1 = {'2/A': (2.0, 'bpr'), '2/B': (-1.0, 'bpr'), '2/C': (0.5, 'bpr'), '2/F': (0.5, 'bpr'),
         '2/D': (-2.0, 'cold_item'), '2/G': (-2.0, 'cold_item')}
# rank_percentile over warm scores [-1, .5, .5, 2] (n = 4, mid-rank): B .5/4, C = F (1 + 1)/4, A 3.5/4.
P_RANK = {'2/A': 0.875, '2/B': 0.125, '2/C': 0.5, '2/F': 0.5}
# min_max over warm scores, range 3: B 0, C = F 1.5/3, A 1.
P_MINMAX = {'2/A': 1.0, '2/B': 0.0, '2/C': 0.5, '2/F': 0.5}
GAP = 0.1


@dataclass(frozen=True)
class CfStub:
    """Plays a trained BPR scorer: per-user (score, source) tables; users without a table have no embedding."""

    table: dict

    def score(self, user_id, candidate_ids):
        rows = self.table.get(user_id)
        if rows is None:
            return {pid: (None, 'user_no_embedding') for pid in candidate_ids}
        return {pid: rows[pid] for pid in candidate_ids}


def cf_bundle(view, table, seed=7):
    from pers.models.base import ModelBundle
    return ModelBundle('bpr', 'bpr', view.cutoff, view.snapshot_id, view.view_id, 'bpr', CfStub(table),
                       {'seed': seed, 'bpr': dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20,
                                                  num_threads=1)})


def hb(components=None, weights=None, tau=100, normalizer=None):
    """A valid fixture hybrid block; every argument replaces its whole sub-block."""
    return dict(components=dict(cf=True, topics=True, difficulty=True) if components is None else components,
                weights=dict(alpha=0.5, beta=0.3, gamma=0.2) if weights is None else weights, tau=tau,
                normalizer=dict(id='rank_percentile', cold_gap=GAP) if normalizer is None else normalizer)


def hybrid_config(tmp_path, name='hybrid-fixture.yaml', **changes):
    config = dict(schema_version='0.1', challenge_band=dict(delta_low=-100, delta_high=200), hybrid=hb())
    config.update(changes)
    path = tmp_path / name
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    return path


def hybrid_bundle(content_view, tmp_path, profiles=None, cf=None, model_id='hybrid', **block):
    from pers.models.hybrid import train_hybrid
    profiles = {'u1': content_profile()} if profiles is None else profiles
    cf = cf_bundle(content_view, {'u1': CF_U1}) if cf is None else cf
    return train_hybrid(content_view, profiles, hybrid_config(tmp_path, hybrid=hb(**block)), cf, model_id)


def norm_of(normalizer, pid):
    p = (P_RANK if normalizer == 'rank_percentile' else P_MINMAX)[pid]
    return GAP + (1 - GAP) * p


def test_difficulty_score_peaks_inside_band(content_view, tmp_path):
    from pers.models.content import difficulty_score
    # band [-100, 200], tau 100, global proficiency 1200: gap = rating - 1200.
    profile = content_profile()
    for gap in (-100, -50, 0, 100, 200):  # inside, both edges inclusive
        assert difficulty_score(profile, 1200 + gap, (), -100, 200, 100) == 1.0
    below = [difficulty_score(profile, 1200 + gap, (), -100, 200, 100) for gap in (-200, -300, -400)]
    above = [difficulty_score(profile, 1200 + gap, (), -100, 200, 100) for gap in (300, 400, 500)]
    assert below == pytest.approx([math.exp(-1), math.exp(-2), math.exp(-3)])
    assert above == pytest.approx(below)  # symmetric distances give equal scores
    assert 1.0 > below[0] > below[1] > below[2] > 0.0
    assert difficulty_score(None, 1200, (), -100, 200, 100) is None  # no profile: no fake Difficulty
    assert difficulty_score(profile, None, (), -100, 200, 100) is None  # unrated item
    assert difficulty_score(content_profile(global_proficiency=None), 1200, (), -100, 200, 100) is None
    # through the Hybrid scorer with Difficulty only (gamma = 1; CF enabled but weight 0): A/G d=100, D d=200, B/C/F in band
    bundle = hybrid_bundle(content_view, tmp_path, components=dict(cf=True, topics=False, difficulty=True),
                           weights=dict(alpha=0.0, beta=0.0, gamma=1.0))
    scores = bundle.scorer.score('u1', HYBRID_IDS)
    assert [scores[pid][0] for pid in ('2/B', '2/C', '2/F')] == [1.0, 1.0, 1.0]
    assert scores['2/A'][0] == pytest.approx(math.exp(-1)) and scores['2/G'][0] == pytest.approx(math.exp(-1))
    assert scores['2/D'][0] == pytest.approx(math.exp(-2))
    assert scores['2/A'][0] == pytest.approx(scores['2/G'][0])
    # Content scores through the extracted function stay the old formula (existing content tests also pass).
    from pers.models.content import train_content
    only = dict(content=dict(weight_topic=0.0, weight_difficulty=1.0, tau=100))
    content = train_content(content_view, {'u1': content_profile()}, content_config(tmp_path, **only)).scorer
    expected = {pid: (pytest.approx(score), 'content') for pid, (score, _) in scores.items()}
    assert content.score('u1', HYBRID_IDS) == expected


@pytest.mark.parametrize('normalizer', ['rank_percentile', 'min_max'])
def test_fusion_weights_and_disabled_components(content_view, tmp_path, normalizer):
    norm = dict(id=normalizer, cold_gap=GAP)
    ids = HYBRID_IDS
    cf = {pid: (norm_of(normalizer, pid) if pid in P_RANK else 0.0) for pid in ids}
    # (c) full fusion, weights (0.5, 0.3, 0.2)
    scores = hybrid_bundle(content_view, tmp_path, normalizer=norm).scorer.score('u1', ids)
    for pid in ids:
        expected = 0.5 * cf[pid] + 0.3 * TOPIC[pid] + 0.2 * DIFFICULTY[pid]
        assert scores[pid][0] == pytest.approx(expected, abs=1e-12)
        assert scores[pid][1] == ('hybrid' if pid in P_RANK else 'hybrid_cold_item')
    assert scores['2/A'][0] == pytest.approx(0.5 * (GAP + 0.9 * (0.875 if normalizer == 'rank_percentile' else 1.0))
                                              + 0.3 * 3 / S10 + 0.2 * math.exp(-1))
    # (b) disabled Topics: exactly nothing from it, whatever the profile's preferences are.
    no_topics = dict(components=dict(cf=True, topics=False, difficulty=True),
                     weights=dict(alpha=0.7, beta=0.0, gamma=0.3), normalizer=norm)
    profiles = {'u1': content_profile(), 'blank': content_profile('blank', preferences={}),
                'other': content_profile('other', preferences={'math': 1.0})}
    table = {'u1': CF_U1, 'blank': CF_U1, 'other': CF_U1}
    bundle = hybrid_bundle(content_view, tmp_path, profiles, cf_bundle(content_view, table), **no_topics)
    results = [bundle.scorer.score(user, ids) for user in ('u1', 'blank', 'other')]
    assert results[0] == results[1] == results[2]  # a missing/different Topic never changes anything, nor the source
    for pid in ids:
        assert results[0][pid][0] == pytest.approx(0.7 * cf[pid] + 0.3 * DIFFICULTY[pid])
    # disabled Difficulty: unrated 2/E and an unknown-proficiency user are not "missing" components
    no_diff = dict(components=dict(cf=True, topics=True, difficulty=False),
                   weights=dict(alpha=0.7, beta=0.3, gamma=0.0), normalizer=norm)
    cf_e = cf_bundle(content_view, {'u1': {**CF_U1, '2/E': (1.0, 'bpr')}, 'unk': {**CF_U1, '2/E': (1.0, 'bpr')}})
    profiles = {'u1': content_profile(), 'unk': content_profile('unk', global_proficiency=None)}
    bundle = hybrid_bundle(content_view, tmp_path, profiles, cf_e, **no_diff)
    a, b = bundle.scorer.score('u1', ['2/E', '2/A']), bundle.scorer.score('unk', ['2/E', '2/A'])
    assert a == b and a['2/E'][1] == 'hybrid' and a['2/A'][1] == 'hybrid'
    # (d) one enabled component unavailable: weights renormalise over the others.
    profiles = {'u1': content_profile(), 'noprefs': content_profile('noprefs', preferences={}),
                'noprof': content_profile('noprof', global_proficiency=None)}
    table = {user: CF_U1 for user in profiles}
    bundle = hybrid_bundle(content_view, tmp_path, profiles, cf_bundle(content_view, table), normalizer=norm)
    noprefs = bundle.scorer.score('noprefs', ids)
    noprof = bundle.scorer.score('noprof', ids)
    for pid in ids:
        assert noprefs[pid][0] == pytest.approx((0.5 * cf[pid] + 0.2 * DIFFICULTY[pid]) / 0.7)
        assert noprefs[pid][1] == ('hybrid_missing_topics' if pid in P_RANK else 'hybrid_cold_item_missing_topics')
        assert noprof[pid][0] == pytest.approx((0.5 * cf[pid] + 0.3 * TOPIC[pid]) / 0.8)
        assert noprof[pid][1] == ('hybrid_missing_difficulty' if pid in P_RANK else 'hybrid_cold_item_missing_difficulty')
    # unrated 2/E (CF cold) has no Difficulty: source names both the cold CF and the missing component.
    cf_e = cf_bundle(content_view, {'u1': {**CF_U1, '2/E': (-2.0, 'cold_item')}})
    bundle = hybrid_bundle(content_view, tmp_path, {'u1': content_profile()}, cf_e, normalizer=norm)
    assert bundle.scorer.score('u1', ['2/E', '2/A'])['2/E'] == (
        pytest.approx((0.3 * 3 / S10) / 0.8), 'hybrid_cold_item_missing_difficulty')
    # nothing usable -> missing, never 0.0; user without CF embedding and without profile evidence
    blank = {'blank': content_profile('blank', global_proficiency=None, preferences={})}
    bundle = hybrid_bundle(content_view, tmp_path, blank, cf_bundle(content_view, {}), normalizer=norm)
    expected = (None, 'hybrid_missing_cf+difficulty+topics')
    assert bundle.scorer.score('blank', ['2/A', '2/B']) == {'2/A': expected, '2/B': expected}
    assert bundle.scorer.score('stranger', ['2/A']) == {'2/A': expected}  # no profile at all
    # user without embedding but full profile: CF missing, the two others renormalised over 0.5.
    bundle = hybrid_bundle(content_view, tmp_path, {'u1': content_profile()}, cf_bundle(content_view, {}), normalizer=norm)
    scores = bundle.scorer.score('u1', ['2/A', '2/B'])
    for pid in ('2/A', '2/B'):
        assert scores[pid] == (pytest.approx((0.3 * TOPIC[pid] + 0.2 * DIFFICULTY[pid]) / 0.5), 'hybrid_missing_cf')
    # (e) an enabled component with weight 0 and nothing else available -> missing, not 0 (no 0/0)
    cf_only = dict(weights=dict(alpha=1.0, beta=0.0, gamma=0.0), normalizer=norm)
    bundle = hybrid_bundle(content_view, tmp_path, {'u1': content_profile()}, cf_bundle(content_view, {}), **cf_only)
    assert bundle.scorer.score('u1', ['2/A']) == {'2/A': (None, 'hybrid_missing_cf')}  # topics/difficulty weight 0
    zero_cf = dict(weights=dict(alpha=0.0, beta=0.5, gamma=0.5), normalizer=norm)
    bundle = hybrid_bundle(content_view, tmp_path, {'blank': blank['blank']}, cf_bundle(content_view, {'blank': CF_U1}),
                           **zero_cf)
    assert bundle.scorer.score('blank', ['2/A']) == {'2/A': (None, 'hybrid_missing_difficulty+topics')}  # CF weight 0
    # an enabled zero-weight component that is available changes nothing but is not "missing"
    bundle = hybrid_bundle(content_view, tmp_path, normalizer=norm, weights=dict(alpha=0.0, beta=1.0, gamma=0.0))
    assert bundle.scorer.score('u1', ['2/A']) == {'2/A': (pytest.approx(3 / S10), 'hybrid')}


def _without(mapping, key):
    return {k: v for k, v in mapping.items() if k != key}


@pytest.mark.parametrize('change', [
    dict(schema_version='0.2'),
    dict(extra_block=1),
    dict(challenge_band=dict(delta_low=300, delta_high=200)),
    dict(challenge_band=dict(delta_low=-100)),
    dict(challenge_band=None),
    dict(hybrid=None),
    dict(hybrid=_without(hb(), 'tau')),
    dict(hybrid=_without(hb(), 'normalizer')),
    dict(hybrid=_without(hb(), 'weights')),
    dict(hybrid=_without(hb(), 'components')),
    dict(hybrid={**hb(), 'extra': 1}),
    # weights: negative, sum != 1, missing/extra keys, bad types
    dict(hybrid=hb(weights=dict(alpha=1.2, beta=-0.2, gamma=0.0))),
    dict(hybrid=hb(weights=dict(alpha=0.5, beta=0.3, gamma=0.3))),
    dict(hybrid=hb(weights=dict(alpha=0.5, beta=0.3, gamma=0.1))),
    dict(hybrid=hb(weights=dict(alpha=0.5, beta=0.5))),
    dict(hybrid=hb(weights=dict(alpha=0.5, beta=0.3, gamma=0.2, delta=0.0))),
    dict(hybrid=hb(weights=dict(alpha=True, beta=0.0, gamma=0.0))),
    dict(hybrid=hb(weights=dict(alpha=float('nan'), beta=0.3, gamma=0.2))),
    dict(hybrid=hb(weights=dict(alpha='0.5', beta=0.3, gamma=0.2))),
    dict(hybrid=hb(weights=None) | dict(weights=[0.5, 0.3, 0.2])),
    # a disabled component must have weight exactly 0
    dict(hybrid=hb(components=dict(cf=True, topics=False, difficulty=True), weights=dict(alpha=0.5, beta=0.3, gamma=0.2))),
    dict(hybrid=hb(components=dict(cf=True, topics=True, difficulty=False), weights=dict(alpha=0.5, beta=0.3, gamma=0.2))),
    dict(hybrid=hb(components=dict(cf=False, topics=True, difficulty=True), weights=dict(alpha=0.0, beta=0.5, gamma=0.5))),  # cf must be enabled
    dict(hybrid=hb(components=dict(cf=False, topics=True, difficulty=True), weights=dict(alpha=0.5, beta=0.3, gamma=0.2))),
    # components: non-bool toggles, missing/extra keys
    dict(hybrid=hb(components=dict(cf=1, topics=True, difficulty=True))),
    dict(hybrid=hb(components=dict(cf=True, topics='yes', difficulty=True))),
    dict(hybrid=hb(components=dict(cf=True, topics=True, difficulty=None))),
    dict(hybrid=hb(components=dict(cf=True, topics=True))),
    dict(hybrid=hb(components=dict(cf=True, topics=True, difficulty=True, extra=True))),
    dict(hybrid=hb(components=[True, True, True])),
    # tau
    dict(hybrid=hb(tau=0)), dict(hybrid=hb(tau=-5)), dict(hybrid=hb(tau=True)), dict(hybrid=hb(tau=float('inf'))),
    dict(hybrid=hb(tau='100')),
    # normalizer
    dict(hybrid=hb(normalizer=dict(id='zscore', cold_gap=0.1))),
    dict(hybrid=hb(normalizer=dict(id=None, cold_gap=0.1))),
    dict(hybrid=hb(normalizer=dict(id='min_max'))),
    dict(hybrid=hb(normalizer=dict(cold_gap=0.1))),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap=0.1, extra=1))),
    dict(hybrid=hb(normalizer='min_max')),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap=0.0))),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap=1.0))),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap=-0.1))),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap=True))),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap=float('nan')))),
    dict(hybrid=hb(normalizer=dict(id='min_max', cold_gap='0.1'))),
])
def test_hybrid_config_fails_closed(content_view, tmp_path, change):
    from pers.models.hybrid import train_hybrid
    with pytest.raises(ValueError):
        train_hybrid(content_view, {}, hybrid_config(tmp_path, **change), cf_bundle(content_view, {}))


@pytest.mark.parametrize('drop', ['schema_version', 'challenge_band', 'hybrid'])
def test_hybrid_config_requires_every_top_level_key(content_view, tmp_path, drop):
    from pers.models.hybrid import train_hybrid
    path = hybrid_config(tmp_path)
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    del config[drop]
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(ValueError):
        train_hybrid(content_view, {}, path, cf_bundle(content_view, {}))


def test_hybrid_config_rejects_non_mapping_files(content_view, tmp_path):
    from pers.models.hybrid import train_hybrid
    path = tmp_path / 'list-fixture.yaml'
    path.write_text('- 1\n- 2\n', encoding='utf-8')
    with pytest.raises(ValueError):
        train_hybrid(content_view, {}, path, cf_bundle(content_view, {}))


def test_hybrid_valid_edge_configs_are_accepted(content_view, tmp_path):
    # enabled component with weight 0, CF-only, weights summing to 1 within 1e-9 are valid
    for block in (dict(weights=dict(alpha=1.0, beta=0.0, gamma=0.0)),
                  dict(components=dict(cf=True, topics=False, difficulty=False),
                       weights=dict(alpha=1.0, beta=0.0, gamma=0.0)),
                  dict(weights=dict(alpha=0.1, beta=0.2, gamma=0.7)),
                  dict(normalizer=dict(id='min_max', cold_gap=0.999))):
        assert hybrid_bundle(content_view, tmp_path, **block).family == 'hybrid'


@pytest.mark.parametrize('normalizer', ['rank_percentile', 'min_max'])
def test_normalizer_never_fits_test_scores(content_view, tmp_path, normalizer):
    import inspect
    from pers.models.hybrid import train_hybrid
    assert list(inspect.signature(train_hybrid).parameters) == ['as_of', 'profiles', 'config_path', 'cf', 'model_id']
    norm = dict(id=normalizer, cold_gap=GAP)
    cf_only = dict(components=dict(cf=True, topics=False, difficulty=False),
                   weights=dict(alpha=1.0, beta=0.0, gamma=0.0), normalizer=norm)
    other_a = {'2/A': (-7.0, 'bpr'), '2/B': (100.0, 'bpr'), '2/C': (3.0, 'bpr'), '2/F': (-50.0, 'bpr'),
               '2/D': (-51.0, 'cold_item'), '2/G': (-51.0, 'cold_item')}
    other_b = {pid: (0.25, 'bpr') for pid in ('2/A', '2/B', '2/C', '2/F')} | {
        '2/D': (-1.0, 'cold_item'), '2/G': (-1.0, 'cold_item')}
    profiles = {'u1': content_profile(), 'u2': content_profile('u2'), 'u3': content_profile('u3')}
    bundle = hybrid_bundle(content_view, tmp_path, profiles, cf_bundle(content_view, {'u1': CF_U1, 'u2': other_a,
                                                                                   'u3': other_b}), **cf_only)
    scorer = bundle.scorer
    alone = scorer.score('u1', HYBRID_IDS)
    for pid in ('2/A', '2/B', '2/C', '2/F'):
        assert alone[pid] == (pytest.approx(norm_of(normalizer, pid)), 'hybrid')
    for pid in ('2/D', '2/G'):
        assert alone[pid] == (0.0, 'hybrid_cold_item')
    before_a = scorer.score('u2', HYBRID_IDS)
    before_b = scorer.score('u3', HYBRID_IDS)
    assert scorer.score('u1', HYBRID_IDS) == alone  # another user scored in between: nothing carried over
    assert scorer.score('u2', HYBRID_IDS) == before_a and scorer.score('u3', HYBRID_IDS) == before_b
    assert scorer.score('u1', HYBRID_IDS) == alone  # whichever order
    assert bundle.artifacts['normalizer'] == dict(id=normalizer, cold_gap=GAP, fitted_on='none')
    # the same user's candidate subset is normalised over that subset only (documented behaviour)
    subset = scorer.score('u1', ['2/A', '2/B'])  # raw 2.0 and -1.0: min_max p = 1 / 0, rank_percentile p = .75 / .25
    low, high = (GAP, GAP + 0.9) if normalizer == 'min_max' else (GAP + 0.9 * 0.25, GAP + 0.9 * 0.75)
    assert subset == {'2/A': (pytest.approx(high), 'hybrid'), '2/B': (pytest.approx(low), 'hybrid')}


@pytest.mark.parametrize('normalizer', ['rank_percentile', 'min_max'])
def test_normalizer_hand_values_ties_single_and_all_equal(content_view, tmp_path, normalizer):
    cf_only = dict(components=dict(cf=True, topics=False, difficulty=False),
                   weights=dict(alpha=1.0, beta=0.0, gamma=0.0), normalizer=dict(id=normalizer, cold_gap=GAP))
    rank = normalizer == 'rank_percentile'
    tables = {
        'ties': {'2/A': (1.0, 'bpr'), '2/B': (1.0, 'bpr'), '2/C': (2.0, 'bpr'), '2/F': (0.0, 'bpr')},
        'single': {'2/A': (5.0, 'bpr'), '2/B': (-3.0, 'cold_item'), '2/C': (-3.0, 'cold_item')},
        'equal': {'2/A': (1.5, 'bpr'), '2/B': (1.5, 'bpr'), '2/C': (1.5, 'bpr')},
        'cold': {'2/A': (0.0, 'cold_item'), '2/B': (0.0, 'cold_item')},
    }
    profiles = {name: content_profile(name) for name in tables}
    bundle = hybrid_bundle(content_view, tmp_path, profiles, cf_bundle(content_view, tables), **cf_only)

    def value(p):
        return GAP + (1 - GAP) * p

    ties = bundle.scorer.score('ties', ['2/A', '2/B', '2/C', '2/F'])
    # rank_percentile n = 4: F 0.5/4, A = B (1 + 1)/4, C 3.5/4. min_max range 2: F 0, A = B .5, C 1.
    expected = ({'2/F': value(0.125), '2/A': value(0.5), '2/B': value(0.5), '2/C': value(0.875)} if rank else
                {'2/F': value(0.0), '2/A': value(0.5), '2/B': value(0.5), '2/C': value(1.0)})
    assert {pid: score for pid, (score, _) in ties.items()} == pytest.approx(expected)
    assert ties['2/A'] == ties['2/B']  # tied raw scores get exactly equal normalised scores
    single = bundle.scorer.score('single', ['2/A', '2/B', '2/C'])  # one warm item: p = .5 (rank) / 1.0 (min_max)
    assert single['2/A'] == (pytest.approx(value(0.5) if rank else value(1.0)), 'hybrid')
    assert single['2/B'] == single['2/C'] == (0.0, 'hybrid_cold_item')
    equal = bundle.scorer.score('equal', ['2/A', '2/B', '2/C'])  # all equal: p = .5 (rank) / 1.0 (min_max)
    assert [score for score, _ in equal.values()] == [pytest.approx(value(0.5) if rank else value(1.0))] * 3
    cold = bundle.scorer.score('cold', ['2/A', '2/B'])  # all-cold user: every CF value 0.0 and still available
    assert cold == {'2/A': (0.0, 'hybrid_cold_item'), '2/B': (0.0, 'hybrid_cold_item')}
    assert all(type(score) is float for score, _ in list(ties.values()) + list(cold.values()))


def test_hybrid_rejects_a_cf_bundle_from_another_view_and_requires_cf(content_view, tmp_path, make_as_of):
    from pers.models.base import ModelBundle
    from pers.models.hybrid import train_hybrid
    config = hybrid_config(tmp_path)
    cf = cf_bundle(content_view, {})
    for other in (replace(cf, view_id='view-other'), replace(cf, snapshot_id='snapshot-other'),
                  replace(cf, cutoff=datetime(2024, 12, 31, tzinfo=timezone.utc))):
        with pytest.raises(ValueError, match='cf'):
            train_hybrid(content_view, {}, config, other)
    with pytest.raises(ValueError, match='cf'):
        train_hybrid(content_view, {}, config, None)
    with pytest.raises(ValueError, match='cf'):  # only a BPR bundle can be the CF component
        train_hybrid(content_view, {}, config, replace(cf, family='content'))
    foreign = make_as_of(CONTENT_EVENTS, CONTENT_PROBLEMS, view_id='view-foreign', snapshot_id='snapshot-foreign')
    with pytest.raises(ValueError, match='cf'):
        train_hybrid(foreign, {}, config, cf)
    with pytest.raises(ValueError):
        train_hybrid('labels', {}, config, cf)  # a non-as-of input
    assert isinstance(cf, ModelBundle)


@pytest.mark.parametrize('normalizer', ['rank_percentile', 'min_max'])
def test_cold_items_sit_below_every_warm_item_on_the_cf_component(content_view, tmp_path, normalizer):
    norm = dict(id=normalizer, cold_gap=GAP)
    cf_only = dict(components=dict(cf=True, topics=False, difficulty=False),
                   weights=dict(alpha=1.0, beta=0.0, gamma=0.0), normalizer=norm)
    scores = hybrid_bundle(content_view, tmp_path, **cf_only).scorer.score('u1', HYBRID_IDS)
    warm = [score for pid, (score, _) in scores.items() if pid in P_RANK]
    cold = [score for pid, (score, source) in scores.items() if pid not in P_RANK and source == 'hybrid_cold_item']
    assert cold == [0.0, 0.0] and min(warm) >= GAP and max(cold) < min(warm)
    # A cold item can outrank a warm one only through Topics/Difficulty: weights (.2, .4, .4); warm C (T 0, D 1) at
    # the min_max floor / mid rank, cold B (T .894, D 1) with CF exactly 0.0, warm F on top.
    table = {'u1': {'2/C': (0.0, 'bpr'), '2/F': (1.0, 'bpr'), '2/B': (-1.0, 'cold_item')}}
    bundle = hybrid_bundle(content_view, tmp_path, cf=cf_bundle(content_view, table), normalizer=norm,
                           weights=dict(alpha=0.2, beta=0.4, gamma=0.4))
    out = bundle.scorer.score('u1', ['2/B', '2/C', '2/F'])
    c_cf, f_cf = (GAP, 1.0) if normalizer == 'min_max' else (GAP + 0.9 * 0.25, GAP + 0.9 * 0.75)
    assert out['2/B'] == (pytest.approx(0.4 * TOPIC['2/B'] + 0.4 * 1.0), 'hybrid_cold_item')
    assert out['2/C'] == (pytest.approx(0.2 * c_cf + 0.4 * 0.0 + 0.4 * 1.0), 'hybrid')
    assert out['2/F'] == (pytest.approx(0.2 * f_cf + 0.4 * TOPIC['2/F'] + 0.4 * 1.0), 'hybrid')
    assert out['2/F'][0] > out['2/B'][0] > out['2/C'][0]  # cold B beats warm C through Topics only
    # all-cold user: CF contributes 0.0 for everything; the others keep their weights (CF is still "available")
    table = {'u1': {pid: (-1.0, 'cold_item') for pid in HYBRID_IDS}}
    bundle = hybrid_bundle(content_view, tmp_path, cf=cf_bundle(content_view, table), normalizer=norm)
    out = bundle.scorer.score('u1', HYBRID_IDS)
    for pid in HYBRID_IDS:
        assert out[pid] == (pytest.approx(0.3 * TOPIC[pid] + 0.2 * DIFFICULTY[pid]), 'hybrid_cold_item')
    # user without embedding: CF unavailable (not cold), renormalised over the remaining enabled components
    out = hybrid_bundle(content_view, tmp_path, cf=cf_bundle(content_view, {}), normalizer=norm).scorer.score('u1', ['2/A'])
    assert out == {'2/A': (pytest.approx((0.3 * TOPIC['2/A'] + 0.2 * DIFFICULTY['2/A']) / 0.5), 'hybrid_missing_cf')}
    # a user-level BPR fallback source is not CF evidence either
    table = {'u1': {'2/A': (0.3, 'user_fallback_content')}}
    out = hybrid_bundle(content_view, tmp_path, cf=cf_bundle(content_view, table), normalizer=norm).scorer.score('u1', ['2/A'])
    assert out['2/A'][1] == 'hybrid_missing_cf'


def test_scoring_matrix_has_the_six_configurations_in_order(content_view, tmp_path):
    from pers.models.hybrid import SCORING_MATRIX
    assert tuple(SCORING_MATRIX) == HYBRID_NAMES
    assert dict(SCORING_MATRIX) == {
        'popularity': ('popularity', frozenset()),
        'content': ('content', frozenset({'topics', 'difficulty'})),
        'cf': ('cf', frozenset({'cf'})),
        'cf_topics': ('hybrid', frozenset({'cf', 'topics'})),
        'cf_difficulty': ('hybrid', frozenset({'cf', 'difficulty'})),
        'cf_topics_difficulty': ('hybrid', frozenset({'cf', 'topics', 'difficulty'}))}
    with pytest.raises(TypeError):
        SCORING_MATRIX['extra'] = ('hybrid', frozenset())
    # every CF-bearing row is a valid hybrid config; the enabled components are exactly the ones that contribute.
    weights = {'cf': dict(alpha=1.0, beta=0.0, gamma=0.0), 'cf_topics': dict(alpha=0.6, beta=0.4, gamma=0.0),
               'cf_difficulty': dict(alpha=0.6, beta=0.0, gamma=0.4), 'cf_topics_difficulty': dict(alpha=0.5, beta=0.3, gamma=0.2)}
    cf = {pid: norm_of('rank_percentile', pid) if pid in P_RANK else 0.0 for pid in HYBRID_IDS}
    for name, (family, enabled) in SCORING_MATRIX.items():
        if 'cf' not in enabled:
            continue
        components = dict(cf=True, topics='topics' in enabled, difficulty='difficulty' in enabled)
        bundle = hybrid_bundle(content_view, tmp_path, components=components, weights=weights[name])
        w = weights[name]
        assert bundle.artifacts['components'] == sorted(enabled)
        for pid, (score, source) in bundle.scorer.score('u1', HYBRID_IDS).items():
            assert score == pytest.approx(w['alpha'] * cf[pid] + w['beta'] * TOPIC[pid] + w['gamma'] * DIFFICULTY[pid])
            assert source == ('hybrid' if pid in P_RANK else 'hybrid_cold_item')
    # a disabled component's weight must be 0, so a row cannot pretend to ablate while still weighting it
    with pytest.raises(ValueError):
        hybrid_bundle(content_view, tmp_path, components=dict(cf=True, topics=False, difficulty=True),
                      weights=weights['cf_topics_difficulty'])


@pytest.mark.parametrize('normalizer', ['rank_percentile', 'min_max'])
def test_cf_only_through_hybrid_ranks_like_raw_bpr(view, tmp_path, normalizer):
    from pers.recommendation.service import recommend_many
    from pers.models.hybrid import train_hybrid
    bpr = bpr_bundle(view, tmp_path)
    cf_only = dict(components=dict(cf=True, topics=False, difficulty=False),
                   weights=dict(alpha=1.0, beta=0.0, gamma=0.0), normalizer=dict(id=normalizer, cold_gap=GAP))
    config = hybrid_config(tmp_path, hybrid=hb(**cf_only))
    hybrid = train_hybrid(view, {}, config, bpr)
    users = ('u1', 'u2', 'u4', 'u5')  # u5 has no embedding: all missing on both sides, by problem id
    raw = recommend_many([request(u, model_id='bpr') for u in users], bpr, view)
    fused = recommend_many([request(u, model_id='hybrid') for u in users], hybrid, view)
    for a, b in zip(raw, fused):
        assert [i.problem_id for i in a.ranked.items] == [i.problem_id for i in b.ranked.items]
        warm = [i.score for i in a.ranked.items if i.score_source == 'bpr']
        assert len(warm) == len(set(warm))  # the equivalence claim needs distinct warm raw scores
    assert [i.score for i in fused[3].ranked.items] == [None] * len(fused[3].ranked.items)
    assert {i.score_source for i in fused[3].ranked.items} == {'hybrid_missing_cf'}
    assert hybrid.artifacts['cf_seed'] == 7 and dict(hybrid.artifacts['cf_bpr']) == dict(bpr.artifacts['bpr'])


def test_hybrid_bundle_metadata_and_audit_artifacts(content_view, tmp_path):
    from pers.models.hybrid import train_hybrid
    profiles = {'u1': content_profile(version='est-v1'), 'u2': content_profile('u2', version='est-v2'),
                'u3': content_profile('u3', version='est-v1')}
    cf = cf_bundle(content_view, {'u1': CF_U1}, seed=11)
    bundle = train_hybrid(content_view, profiles, hybrid_config(tmp_path), cf)
    assert (bundle.model_id, bundle.family, bundle.primary_source) == ('hybrid', 'hybrid', 'hybrid')
    assert (bundle.view_id, bundle.snapshot_id, bundle.cutoff) == (content_view.view_id, content_view.snapshot_id, CUTOFF)
    artifacts = bundle.artifacts
    assert artifacts['component_policy'] == 'renormalise_available_v0'
    assert artifacts['components'] == ['cf', 'difficulty', 'topics']
    assert artifacts['normalizer'] == dict(id='rank_percentile', cold_gap=GAP, fitted_on='none')
    assert artifacts['estimator_versions'] == ('est-v1', 'est-v2') and artifacts['catalog_problems'] == 7
    assert (artifacts['cf_model_id'], artifacts['cf_seed']) == ('bpr', 11)
    assert dict(artifacts['cf_bpr']) == dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)
    assert dict(artifacts['challenge_band']) == dict(delta_low=-100, delta_high=200)
    assert artifacts['hybrid']['weights'] == dict(alpha=0.5, beta=0.3, gamma=0.2) and artifacts['hybrid']['tau'] == 100
    assert train_hybrid(content_view, profiles, hybrid_config(tmp_path), cf, 'hybrid-x').model_id == 'hybrid-x'


def test_hybrid_scorer_contract(content_view, tmp_path):
    profile = content_profile()
    profiles = {'u1': profile}
    scorer = hybrid_bundle(content_view, tmp_path, profiles).scorer
    ids = ['2/G', '2/A', '2/D', '2/F']
    first = scorer.score('u1', ids)
    assert set(first) == set(ids) and len(first) == len(ids)
    assert all(type(score) is float for score, _ in first.values())
    assert scorer.score('u1', ids) == first  # deterministic
    assert ids == ['2/G', '2/A', '2/D', '2/F'] and profiles == {'u1': profile} and profile == content_profile()
    with pytest.raises(ValueError, match='catalog'):
        scorer.score('u1', ['2/A', '9/UNKNOWN'])
    assert scorer.score('u1', []) == {}
    profiles.clear()  # later changes to the caller's mapping never reach the scorer
    assert scorer.score('u1', ids) == first


def test_hybrid_ranks_through_the_service_and_feeds_the_evaluator(view, tmp_path):
    from pers.core.contracts import LabelSet
    from pers.evaluation.metrics import evaluate
    from pers.models.hybrid import train_hybrid
    from pers.recommendation.service import recommend_many
    profiles = {user: content_profile(user) for user in ('u1', 'u2', 'u4')}
    config = hybrid_config(tmp_path)
    hybrid = train_hybrid(view, profiles, config, bpr_bundle(view, tmp_path))
    requests = [request('u1', k=3, filters={'rating_min': 1000}, model_id='hybrid'), request('u5', k=10, model_id='hybrid'),
                request('u4', k=2, model_id='hybrid'), request('u1', k=10, model_id='hybrid')]
    results = recommend_many(requests, hybrid, view)
    assert results == recommend_many(requests, hybrid, view)
    for result in results:
        ids = [item.problem_id for item in result.ranked.items]
        assert len(ids) == len(set(ids))  # no duplicates
    assert not {'1/A', '1/B'} & {i.problem_id for i in results[3].ranked.items}  # u1 already solved A, B
    assert not {'1/C', '1/F'} & {i.problem_id for i in results[2].ranked.items}  # u4 already solved C, F
    assert {i.problem_id for i in results[3].ranked.items} == {'1/C', '1/D', '1/E', '1/F'}
    assert all(i.rating >= 1000 for i in results[0].ranked.items) and len(results[0].ranked.items) <= 3
    assert {i.score_source for i in results[1].ranked.items} == {'hybrid_missing_cf+difficulty+topics'}  # u5: no evidence
    assert [i.score for i in results[1].ranked.items] == [None] * len(results[1].ranked.items)
    assert results[1].fallback_flags == ('hybrid_missing_cf+difficulty+topics', 'missing_score')
    full = results[3].ranked.items
    assert all(item.score is not None and 0.0 <= item.score <= 1.0 for item in full)
    scores = [item.score for item in full]
    assert scores == sorted(scores, reverse=True)  # the service ranks the fused score, descending
    labels = LabelSet('label-u4', results[2].ranked.candidate_set_id, 'u4', CUTOFF,
                      datetime(2025, 3, 1, tzinfo=timezone.utc), ('1/B',), (), {})
    report = evaluate([results[2].ranked], [labels], {'u4': profiles['u4']}, config)  # same band block as the scorer
    assert report.users[0].list_length == 2 and report.users[0].positives == 1


# ---- Six-configuration Validation runner (P09b), schema 0.2. Fixture values only; weights, tau and cold_gap below are
# NOT research choices. Components are fixed by the scoring matrix, so they are the only non-placeholder part. ----

VARIANTS = ('cf_topics', 'cf_difficulty', 'cf_topics_difficulty')
VARIANT_COMPONENTS = {'cf_topics': dict(cf=True, topics=True, difficulty=False),
                      'cf_difficulty': dict(cf=True, topics=False, difficulty=True),
                      'cf_topics_difficulty': dict(cf=True, topics=True, difficulty=True)}
VARIANT_WEIGHTS = {'cf_topics': dict(alpha=0.6, beta=0.4, gamma=0), 'cf_difficulty': dict(alpha=0.7, beta=0, gamma=0.3),
                   'cf_topics_difficulty': dict(alpha=0.5, beta=0.3, gamma=0.2)}
ALL_RUNS = ['popularity', 'content', *(f'{label}/seed-{seed}' for seed in (11, 12, 13)
                                       for label in ('bpr', *VARIANTS))]


def _variant_config(tmp_path, variant, components=None, band=None, normalizer=None, weights=None):
    changes = {'hybrid': hb(components=VARIANT_COMPONENTS[variant] if components is None else components,
                            weights=VARIANT_WEIGHTS[variant] if weights is None else weights, tau=100 + 10 * VARIANTS.index(variant), normalizer=normalizer)}
    if band is not None:
        changes['challenge_band'] = band
    return hybrid_config(tmp_path, name=f'hybrid-{variant}.yaml', **changes)


def _pin_variant(write, config, variant, path):
    write(hybrid_configs=dict(config['hybrid_configs'], **{variant: dict(path=str(path), sha256=_sha(path))}))


def _hybrid_experiments_setup(run_path, tmp_path):
    path, config, write, paths = _experiments_setup(run_path, tmp_path)
    variant_paths = {variant: _variant_config(tmp_path, variant) for variant in VARIANTS}
    write(schema_version='0.2', hybrid_configs={variant: dict(path=str(p), sha256=_sha(p))
                                                for variant, p in variant_paths.items()})
    return path, config, write, {**paths, **{f'hybrid_config.{variant}': p for variant, p in variant_paths.items()}}


@pytest.fixture
def hybrid_experiments(multi_validation_run, tmp_path):
    """Schema 0.2 experiments config over the four-user synthetic frozen dataset (see MULTI_HISTORY in conftest)."""
    return _hybrid_experiments_setup(multi_validation_run[0], tmp_path)


@pytest.fixture
def hybrid_experiments_one(validation_run, tmp_path):
    """Schema 0.2 experiments config over the one-user synthetic frozen dataset (for tests that watch the label files)."""
    return _hybrid_experiments_setup(validation_run[0], tmp_path)


def test_schema_0_2_runs_the_six_scoring_configurations_in_order(hybrid_experiments):
    from pers.experiments import run_validation
    from pers.models.hybrid import SCORING_MATRIX
    path, config, _, paths = hybrid_experiments
    manifest_path = run_validation(path)
    manifest = _strict_json(manifest_path)
    assert manifest['schema_version'] == '0.2' and manifest['test_labels_loaded'] is False
    assert manifest['future_labels_used_by_trainers'] is False
    assert [m['run'] for m in manifest['models']] == ALL_RUNS
    labels = [m['model'] for m in manifest['models']]
    assert len(set(labels)) == 6 and {'cf' if label == 'bpr' else label for label in labels} == set(SCORING_MATRIX)
    assert [(e['name'], e['family'], e['components']) for e in manifest['scoring_matrix']] == [
        (name, family, sorted(components)) for name, (family, components) in SCORING_MATRIX.items()]
    assert list(_strict_json(manifest_path.parent / 'per_user.json')) == ALL_RUNS
    for model in manifest['models']:
        assert sum(model['fallback']['score_source_counts'].values()) == model['report']['total_items'] == 16
        assert model['fallback']['users_total'] == 4 and isinstance(model['fallback']['users_with_fallback'], int)
        assert model['variant'] == model['model']
        hybrid = model['model'] in VARIANTS
        assert (model['family'], model['primary_source']) == (('hybrid', 'hybrid') if hybrid else
                                                              (model['model'], model['model']))
        if model['model'] in ('popularity', 'content'):
            assert 'shared_bpr' not in model
        else:
            assert model['shared_bpr'] == {'seed': model['seed'], 'trained_once_per_seed': True}
        if hybrid:
            assert model['artifacts']['components'] == sorted(c for c, on in VARIANT_COMPONENTS[model['model']].items() if on)
            assert model['artifacts']['cf_seed'] == model['seed'] and model['artifacts']['cf_bpr']['factors'] == 4
    assert manifest['configs']['experiments_config']['sha256'] == _sha(path)
    for variant in VARIANTS:
        assert manifest['configs'][f'hybrid_config.{variant}']['sha256'] == config['hybrid_configs'][variant]['sha256']
    assert manifest['environment']['bpr_num_threads'] == 1
    for key in ('hybrid_score_sources', 'hybrid_fallback_flags', 'fallback_paths_differ'):
        assert key in manifest['definitions']
    assert 'once per seed' in manifest['timing_note']


def test_schema_0_1_manifest_keeps_its_shape_and_definitions(multi_experiments):
    from pers.experiments import run_validation
    manifest = _strict_json(run_validation(multi_experiments[0]))
    assert manifest['schema_version'] == '0.1'
    assert not {'scoring_matrix'} & set(manifest)
    for model in manifest['models']:
        assert not {'variant', 'shared_bpr'} & set(model)
    assert not {'hybrid_score_sources', 'hybrid_fallback_flags', 'fallback_paths_differ'} & set(manifest['definitions'])
    assert 'once per seed' not in manifest['timing_note']
    assert not [name for name in manifest['configs'] if name.startswith('hybrid_config')]


def test_bpr_is_trained_once_per_seed_and_shared_by_the_cf_bearing_variants(hybrid_experiments, monkeypatch):
    import pers.experiments as module
    trained, bundles = [], []
    original_train, original_rank = module.train_bpr, module.recommend_many

    def spy_train(as_of, config_path, seed, *args, **kwargs):
        bundle = original_train(as_of, config_path, seed, *args, **kwargs)
        trained.append((seed, kwargs.get('fallback', 'default'), bundle))
        return bundle

    def spy_rank(requests, bundle, *args, **kwargs):
        bundles.append(bundle)
        return original_rank(requests, bundle, *args, **kwargs)

    monkeypatch.setattr(module, 'train_bpr', spy_train)
    monkeypatch.setattr(module, 'recommend_many', spy_rank)
    module.run_validation(hybrid_experiments[0])
    assert [(seed, fallback) for seed, fallback, _ in trained] == [(11, None), (12, None), (13, None)]
    assert [bundle.model_id for bundle in bundles] == ['popularity', 'content', *['bpr', *VARIANTS] * 3]
    content = bundles[1]
    for index, (seed, _, shared) in enumerate(trained):
        bpr, *hybrids = bundles[2 + 4 * index: 6 + 4 * index]
        assert shared.artifacts['has_user_fallback'] is False and shared.scorer.fallback is None
        assert bpr.artifacts['has_user_fallback'] is True and bpr.scorer.fallback is content.scorer
        assert bpr.scorer.user_factors is shared.scorer.user_factors and bpr.scorer.item_factors is shared.scorer.item_factors
        assert bpr.scorer.user_index is shared.scorer.user_index and bpr.scorer.item_index is shared.scorer.item_index
        assert bpr.artifacts['seed'] == seed and bpr.model_id == 'bpr' and bpr.primary_source == 'bpr'
        assert bpr.artifacts['user_index'] is shared.artifacts['user_index']
        for variant, hybrid in zip(VARIANTS, hybrids):
            assert hybrid.model_id == variant and hybrid.family == 'hybrid' and hybrid.primary_source == 'hybrid'
            assert hybrid.scorer.cf is shared.scorer  # the no-fallback BPR scorer, never retrained
            assert hybrid.artifacts['cf_seed'] == seed and hybrid.artifacts['cf_model_id'] == 'bpr'


def test_schema_0_2_bpr_rows_equal_the_schema_0_1_bpr_rows(hybrid_experiments):
    from pers.experiments import run_validation
    path, config, write, _ = hybrid_experiments
    new_path = run_validation(path)
    config.pop('hybrid_configs')
    write(schema_version='0.1', run_id='v01-run')
    old_path = run_validation(path)
    new, old = _strict_json(new_path), _strict_json(old_path)
    new_per_user, old_per_user = (_strict_json(p.parent / 'per_user.json') for p in (new_path, old_path))
    new_models, old_models = ({m['run']: m for m in manifest['models']} for manifest in (new, old))
    for run in ('popularity', 'content', 'bpr/seed-11', 'bpr/seed-12', 'bpr/seed-13'):
        assert new_per_user[run] == old_per_user[run]
        for field in ('report', 'fallback', 'artifacts'):
            assert new_models[run][field] == old_models[run][field]


@pytest.mark.parametrize('case', ['band', 'normalizer_id', 'cold_gap', 'cf_topics_enables_difficulty',
                                  'cf_difficulty_drops_difficulty', 'cf_topics_difficulty_drops_topics'])
def test_cross_config_mismatch_fails_before_any_model_is_trained(hybrid_experiments, tmp_path, monkeypatch, case):
    import pers.experiments as module
    path, config, write, _ = hybrid_experiments
    mismatch = {
        'band': ('cf_difficulty', dict(band=dict(delta_low=-100, delta_high=250)), 'challenge_band'),
        'normalizer_id': ('cf_topics', dict(normalizer=dict(id='min_max', cold_gap=GAP)), 'normalizer'),
        'cold_gap': ('cf_topics_difficulty', dict(normalizer=dict(id='rank_percentile', cold_gap=0.2)), 'normalizer'),
        'cf_topics_enables_difficulty': ('cf_topics', dict(components=VARIANT_COMPONENTS['cf_topics_difficulty']),
                                         'components'),
        'cf_difficulty_drops_difficulty': ('cf_difficulty', dict(components=VARIANT_COMPONENTS['cf_topics'],
                                                                 weights=VARIANT_WEIGHTS['cf_topics']), 'components'),
        'cf_topics_difficulty_drops_topics': ('cf_topics_difficulty', dict(components=VARIANT_COMPONENTS['cf_difficulty'],
                                                                           weights=VARIANT_WEIGHTS['cf_difficulty']),
                                              'components')}[case]
    variant, changes, message = mismatch
    other = _variant_config(tmp_path, variant, **changes)
    _pin_variant(write, config, variant, other)
    for name in ('train_popularity', 'train_content', 'train_bpr', 'train_hybrid', 'execute_validation'):
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('reached heavy work after a config mismatch'))
    with pytest.raises(ValueError, match=message):
        module.run_validation(path)
    assert not (tmp_path / 'out').exists()


def test_different_weights_and_tau_per_variant_are_allowed(hybrid_experiments):
    from pers.experiments import run_validation
    path, _, _, paths = hybrid_experiments
    taus = {yaml.safe_load(paths[f'hybrid_config.{variant}'].read_text(encoding='utf-8'))['hybrid']['tau']
            for variant in VARIANTS}
    assert len(taus) == 3  # the fixture tunes tau and weights per variant; the run accepts it
    assert len(_strict_json(run_validation(path))['models']) == 14


@pytest.mark.parametrize('variant', VARIANTS)
def test_hybrid_config_changed_after_pinning_blocks_before_training(hybrid_experiments, monkeypatch, variant):
    import pers.experiments as module
    path, _, _, paths = hybrid_experiments
    with paths[f'hybrid_config.{variant}'].open('a', encoding='utf-8') as stream:
        stream.write('\n# changed after pinning\n')
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match=f'hybrid_config.{variant} changed'):
        module.run_validation(path)


@pytest.mark.parametrize('variant', VARIANTS)
def test_hybrid_config_changed_during_ranking_blocks_before_labels_load(hybrid_experiments_one, validation_run, monkeypatch,
                                                                       variant, tmp_path):
    from pathlib import Path
    import pers.experiments as module
    path, _, _, paths = hybrid_experiments_one
    changed = paths[f'hybrid_config.{variant}']
    labels_root = Path(validation_run[2][4]['validation_manifest']['path']).parent / 'labels'
    original, original_open = module.recommend_many, Path.open
    opened = []

    def restricted(p, *args, **kwargs):
        if p.resolve().is_relative_to(labels_root.resolve()):
            opened.append(p)
        return original_open(p, *args, **kwargs)

    def mutate_then_rank(*args, **kwargs):
        with changed.open('a', encoding='utf-8') as stream:
            stream.write('\n# changed during ranking\n')
        return original(*args, **kwargs)

    monkeypatch.setattr(Path, 'open', restricted)
    monkeypatch.setattr(module, 'recommend_many', mutate_then_rank)
    monkeypatch.setattr(module, 'evaluate', lambda *a, **k: pytest.fail('changed config reached the evaluator'))
    with pytest.raises(ValueError, match=f'hybrid_config.{variant} changed'):
        module.run_validation(path)
    assert not opened and not (tmp_path / 'out').exists()


def test_schema_0_2_runner_trains_and_ranks_before_any_label_file_is_opened(hybrid_experiments_one, validation_run, monkeypatch):
    from pathlib import Path
    import pers.experiments as module
    labels_root = Path(validation_run[2][4]['validation_manifest']['path']).parent / 'labels'
    events = []
    original = Path.open

    def restricted(p, *args, **kwargs):
        if p.resolve().is_relative_to(labels_root.resolve()):
            events.append('labels')
        return original(p, *args, **kwargs)

    def spy(name):
        function = getattr(module, name)

        def wrapper(*args, **kwargs):
            events.append(name)
            return function(*args, **kwargs)
        return wrapper

    monkeypatch.setattr(Path, 'open', restricted)
    for name in ('train_popularity', 'train_content', 'train_bpr', 'train_hybrid', 'recommend_many'):
        monkeypatch.setattr(module, name, spy(name))
    module.run_validation(hybrid_experiments_one[0])
    assert events.count('train_bpr') == 3 and events.count('train_hybrid') == 9 and events.count('recommend_many') == 14
    assert events.count('labels') >= 1
    assert events.index('labels') > max(i for i, name in enumerate(events) if name != 'labels')


def _write_raw(path, data):
    _write_yaml(path, data)


@pytest.mark.parametrize('change', [
    'missing_hybrid_configs', 'hybrid_configs_not_a_mapping', 'extra_variant', 'missing_variant', 'renamed_variant',
    'variant_missing_sha256', 'variant_bad_sha256', 'variant_blank_path', 'variant_extra_field', 'unknown_version',
    'hybrid_configs_in_schema_0_1', 'extra_top_level_key'])
def test_schema_0_2_config_fails_closed(hybrid_experiments, monkeypatch, change):
    import pers.experiments as module
    path, config, _, _ = hybrid_experiments
    data = {**config, 'hybrid_configs': dict(config['hybrid_configs'])}
    reference = data['hybrid_configs']['cf_topics']
    if change == 'missing_hybrid_configs':
        del data['hybrid_configs']
    elif change == 'hybrid_configs_not_a_mapping':
        data['hybrid_configs'] = [reference]
    elif change == 'extra_variant':
        data['hybrid_configs']['cf'] = reference
    elif change == 'missing_variant':
        del data['hybrid_configs']['cf_topics_difficulty']
    elif change == 'renamed_variant':
        data['hybrid_configs']['hybrid'] = data['hybrid_configs'].pop('cf_topics')
    elif change == 'variant_missing_sha256':
        data['hybrid_configs']['cf_topics'] = dict(path=reference['path'])
    elif change == 'variant_bad_sha256':
        data['hybrid_configs']['cf_topics'] = dict(reference, sha256='XYZ')
    elif change == 'variant_blank_path':
        data['hybrid_configs']['cf_topics'] = dict(reference, path=' ')
    elif change == 'variant_extra_field':
        data['hybrid_configs']['cf_topics'] = dict(reference, note='x')
    elif change == 'unknown_version':
        data['schema_version'] = '0.3'
    elif change == 'hybrid_configs_in_schema_0_1':
        data['schema_version'] = '0.1'
    elif change == 'extra_top_level_key':
        data['extra_key'] = 1
    _write_raw(path, data)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError):
        module.run_validation(path)


def test_schema_0_2_pending_template_is_refused_before_any_run(hybrid_experiments, monkeypatch):
    import pers.experiments as module
    path, config, _, _ = hybrid_experiments
    _write_raw(path, {**config, 'pending_user_approval': ['hybrid_configs.cf_topics']})
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('template reached the guarded runner'))
    with pytest.raises(ValueError, match='pending user approval'):
        module.run_validation(path)


def test_hybrid_fallback_paths_differ_from_the_bpr_content_fallback_for_a_user_without_an_embedding(
        hybrid_experiments, multi_validation_run):
    """Dave has a profile but no BPR factor: `bpr` answers via the Content fallback while the hybrid variants renormalise
    over the components they still have, so their fallback paths (and flags) are different (Architecture 11.5)."""
    from pers.experiments import run_validation
    users = multi_validation_run[1]
    alice, dave = users['Alice'], users['Dave']
    manifest_path = run_validation(hybrid_experiments[0])
    per_user = _strict_json(manifest_path.parent / 'per_user.json')

    def row(run, user):
        return next(item for item in per_user[run] if item['user_id'] == user)

    for seed in (11, 12, 13):
        assert row(f'bpr/seed-{seed}', dave)['score_sources'] == ['user_fallback_content_topic_only'] * 5
        assert row(f'bpr/seed-{seed}', dave)['fallback_flags'] == ['user_fallback_content_topic_only']
        for variant in VARIANTS:
            run = f'{variant}/seed-{seed}'
            missing = 'hybrid_missing_cf' if variant == 'cf_topics' else 'hybrid_missing_cf+difficulty'
            assert row(run, dave)['score_sources'] == [missing] * 5
            assert row(run, dave)['fallback_flags'] == [missing] + ([] if variant != 'cf_difficulty' else ['missing_score'])
            assert row(run, alice)['score_sources'] == ['hybrid', 'hybrid_cold_item', 'hybrid_cold_item', 'hybrid_cold_item']
            assert row(run, alice)['fallback_flags'] == ['hybrid_cold_item']
    manifest = _strict_json(manifest_path)
    definitions = manifest['definitions']
    assert 'user_fallback_content' in definitions['fallback_paths_differ'] and 'renormalis' in definitions['fallback_paths_differ']
    runs = {m['run']: m for m in manifest['models']}
    assert runs['cf_topics/seed-11']['fallback']['score_source_counts'] == {
        'hybrid': 2, 'hybrid_cold_item': 9, 'hybrid_missing_cf': 5}
    assert runs['bpr/seed-11']['fallback']['score_source_counts'] == {
        'bpr': 2, 'cold_item': 9, 'user_fallback_content_topic_only': 5}
