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


@pytest.mark.parametrize('include_ablations', [False, True])
def test_g3_validation_replays_fixed_factors_and_reports_common_warm_subset(
        multi_experiments, tmp_path, include_ablations):
    from pathlib import Path

    from pers.core.provenance import _digest
    from pers.experiments.analysis.g3_validation import run
    from pers.experiments.temporal.runner import run_validation

    path, config, _, _ = multi_experiments
    profile = yaml.safe_load(Path(config['profiles_config']['path']).read_text())
    hybrid = path.with_name('g3-hybrid.yaml')
    hybrid.write_text(yaml.safe_dump(dict(schema_version='0.1', challenge_band=profile['challenge_band'],
        hybrid=dict(variant='hybrid', transform='minmax', tau=200, weights=[.8, .1, .1]))))
    config.update(models=['content', 'bpr', 'hybrid'], relevances=['solved', 'attempted'],
                  save_factors=True, hybrid_config=dict(path=str(hybrid), sha256=_digest(hybrid)))
    path.write_text(yaml.safe_dump(config))
    source = run_validation(path)
    audit = path.with_name('g3-audit.yaml')
    audit_config = dict(source_manifest=dict(path=str(source), sha256=_digest(source)),
                        output=str(tmp_path/'output/g3-audit'))
    if include_ablations:
        audit_config['include_ablations'] = True
    audit.write_text(yaml.safe_dump(audit_config))
    manifest = _strict_json(run(audit))
    assert manifest['stage'] == 'validation' and not manifest['test_labels_loaded']
    assert manifest['new_training_runs'] == 0
    report = _strict_json(tmp_path/'output/g3-audit/summary.json')
    families = ['bpr', 'hybrid', 'cf_topics', 'cf_difficulty'] if include_ablations else ['bpr', 'hybrid']
    assert set(report['runs']) == {f'{family}/seed-{seed}' for family in families for seed in config['seeds']}
    if include_ablations:
        assert report['ablation_weights']['cf_topics'] == pytest.approx([8/9, 1/9, 0])
        assert report['ablation_weights']['cf_difficulty'] == pytest.approx([8/9, 0, 1/9])
    for seed in config['seeds']:
        bpr = report['runs'][f'bpr/seed-{seed}']['solved']
        hybrid_run = report['runs'][f'hybrid/seed-{seed}']['solved']
        assert bpr['warm_user_warm_item']['candidate_pairs'] == hybrid_run['warm_user_warm_item']['candidate_pairs']
        assert bpr['warm_user_warm_item']['total_positives'] < bpr['all']['total_positives']
        assert bpr['no_user_factor']['users_evaluated'] > 0
        if include_ablations:
            for family in ('cf_topics', 'cf_difficulty'):
                row = report['runs'][f'{family}/seed-{seed}']
                for truth in ('solved', 'attempted'):
                    for group in ('all', 'warm_user_warm_item'):
                        expected = report['runs'][f'bpr/seed-{seed}'][truth][group]
                        assert row[truth][group]['candidate_pairs'] == expected['candidate_pairs']
                        assert row[truth][group]['total_positives'] == expected['total_positives']
    with pytest.raises(ValueError, match='must be new'):
        run(audit)


def test_relocated_run_cannot_be_recreated_at_old_path(experiments, monkeypatch):
    import json
    import pers.experiments.temporal.runner as module
    path, config, _, _ = experiments
    root = path.parents[1]
    config['output_root'] = 'artifacts/runs'
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    (root/'configs/artifact-relocations.json').write_text(json.dumps(dict(schema_version='0.1', aliases=[dict(
        source='artifacts/runs/'+config['run_id'], target='output/validation/baselines/'+config['run_id'])])))
    (root/'output/validation/baselines'/config['run_id']).mkdir(parents=True)
    monkeypatch.setattr(module, 'execute_validation', lambda *a, **k: pytest.fail('existing run was missed'))
    with pytest.raises(ValueError, match='already exists'):
        module.run_validation(path)


def test_corrupt_saved_factors_block_labels_and_publication(experiments, monkeypatch):
    import pers.experiments.temporal.runner as module
    import pers.evaluation.run_inputs as inputs
    path, config, _, _ = experiments
    config.update(models=['bpr'], save_factors=True)
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    target = path.parents[1]/config['output_root']/config['run_id']
    original = module.recommend_many
    def corrupt(*args, **kwargs):
        result = original(*args, **kwargs)
        factor = target/f"seed-{config['seeds'][0]}-factors.npz"
        factor.write_bytes(b'corrupt synthetic factor file')
        return result
    monkeypatch.setattr(module, 'recommend_many', corrupt)
    monkeypatch.setattr(inputs, 'load_validation_labels', lambda *a, **k: pytest.fail('labels opened'))
    with pytest.raises(ValueError, match='factor_seed_'):
        module.run_validation(path)
    assert not (target/'manifest.json').exists()
    with pytest.raises(ValueError, match='already exists'):
        module.run_validation(path)


@pytest.mark.parametrize('value', ['yes', 1, None])
def test_save_factors_requires_boolean(experiments, value):
    from pers.experiments.temporal.runner import _load_experiments
    path, config, _, _ = experiments
    config['save_factors'] = value
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(ValueError, match='save_factors'):
        _load_experiments(path)


def test_bpr_only_saves_reusable_factors_before_labels(experiments, monkeypatch):
    import json
    import numpy as np
    import pers.experiments.temporal.runner as module
    import pers.evaluation.run_inputs as inputs
    from pers.experiments.selection.bpr import _reuse_bundle
    from pers.data.run_inputs import load_validation_features
    path, config, _, _ = experiments
    config.update(models=['bpr'], relevances=['solved', 'attempted'], save_factors=True)
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    target = path.parents[1]/config['output_root']/config['run_id']
    original = inputs.load_validation_labels
    ranked = []
    recommend = module.recommend_many
    bundles = {}
    train = module.train_bpr
    def trained(asof, config_path, seed, **kwargs):
        bundle = train(asof, config_path, seed, **kwargs)
        bundles[seed] = bundle
        return bundle
    def score(requests, bundle, *args):
        assert bundle.family == 'bpr'
        ranked.append(bundle.artifacts['seed'])
        return recommend(requests, bundle, *args)
    def labels(*args, **kwargs):
        assert ranked == config['seeds']
        assert not (target/'manifest.json').exists()
        assert all((target/f'seed-{seed}-factors.npz').exists() for seed in config['seeds'])
        relevance = kwargs.pop('relevance', 'solved')
        return replace(original(*args, **kwargs), relevance=relevance)
    monkeypatch.setattr(module, 'train_bpr', trained)
    monkeypatch.setattr(module, 'train_popularity', lambda *a: pytest.fail('Popularity was retrained'))
    monkeypatch.setattr(module, 'recommend_many', score)
    monkeypatch.setattr(inputs, 'load_validation_labels', labels)
    result = module.run_validation(path)
    manifest = json.loads(result.read_text())
    features = load_validation_features(config['run_config'])
    for model in manifest['models']:
        seed = model['seed']
        source = target/f'seed-{seed}-factors.npz'
        bundle = bundles[seed]
        reused = _reuse_bundle(source, features.as_of, bundle.scorer.user_index, bundle.scorer.item_index,
                               bundle.artifacts, bundle.scorer.fallback)
        assert reused.scorer.score('u1', ['10/B']) == bundle.scorer.score('u1', ['10/B'])
        with np.load(source, allow_pickle=False) as factors:
            assert np.array_equal(factors['user_factors'], bundle.scorer.user_factors)
        assert manifest['outputs'][source.name] == _sha(source)
    summary = json.loads((target/'summary.json').read_text())
    values = [m['reports']['solved']['macro_ndcg'] for m in manifest['models']]
    assert summary['bpr']['solved']['macro_ndcg']['mean'] == pytest.approx(np.mean(values))
    assert summary['bpr']['solved']['macro_ndcg']['std'] == pytest.approx(np.std(values, ddof=1))
    assert 'mean' in (target/'report.md').read_text()


def test_two_baselines_dual_report_never_trains_bpr(experiments, monkeypatch):
    import json
    import pers.experiments.temporal.runner as module
    import pers.evaluation.run_inputs as inputs
    path, config, _, _ = experiments
    config.update(models=['popularity', 'content'], relevances=['solved', 'attempted'])
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    monkeypatch.setattr(module, 'train_bpr', lambda *a, **k: pytest.fail('BPR must not run'))
    original = inputs.load_validation_labels
    loaded = []
    scored = []
    recommend = module.recommend_many
    def score(*args, **kwargs):
        assert not loaded
        result = recommend(*args, **kwargs)
        scored.append(True)
        return result
    monkeypatch.setattr(module, 'recommend_many', score)
    def labels(*args, **kwargs):
        assert len(scored) == 2
        relevance = kwargs.pop('relevance', 'solved')
        loaded.append(relevance)
        result = original(*args, **kwargs)
        if relevance == 'attempted':
            return replace(result, relevance=relevance, labels=tuple(
                replace(label, problem_ids=(), sensitivity_problem_ids=()) for label in result.labels))
        return result
    monkeypatch.setattr(inputs, 'load_validation_labels', labels)
    target = module.run_validation(path)
    manifest = json.loads(target.read_text(encoding='utf-8'))
    assert [m['model'] for m in manifest['models']] == ['popularity', 'content']
    assert loaded == ['solved', 'attempted']
    for model in manifest['models']:
        assert model['reports']['solved']['macro_precision'] == .1
        assert model['reports']['attempted']['macro_precision'] is None
        assert model['reports']['solved']['macro_hit_rate'] == 1
        assert model['reports']['solved']['macro_mrr'] == 1
        assert model['reports']['attempted']['macro_hit_rate'] is None
        assert model['reports']['attempted']['macro_mrr'] is None
    assert manifest['environment']['bpr_num_threads'] is None
    report = (target.parent/'report.md').read_text(encoding='utf-8')
    assert 'Solved' in report and 'Attempted' in report and 'Precision@10' in report
    assert 'Hit Rate@10' in report and 'MRR@10' in report
    rankings = json.loads((target.parent/'rankings.json').read_text(encoding='utf-8'))
    assert set(rankings) == {'popularity', 'content'}
    for name, digest in manifest['outputs'].items():
        assert _sha(target.parent/name) == digest


@pytest.mark.parametrize('include_ablations', [False, True])
def test_four_methods_retrain_bpr_once_per_seed_and_share_raw_factors_with_hybrid(experiments,monkeypatch,include_ablations):
    import json
    from pathlib import Path
    import pers.experiments.temporal.runner as module
    import pers.evaluation.run_inputs as inputs
    path,config,_,_=experiments
    profile=yaml.safe_load(Path(config['profiles_config']['path']).read_text())
    hybrid_path=path.parent/'hybrid.yaml'
    hybrid_path.write_text(yaml.safe_dump(dict(schema_version='0.1',challenge_band=profile['challenge_band'],
        hybrid=dict(variant='hybrid',transform='minmax',tau=200,weights=[.8,.1,.1]))))
    config.update(models=['popularity','content','bpr','hybrid'],relevances=['solved','attempted'],
        save_factors=True,hybrid_config=dict(path=str(hybrid_path),sha256=_sha(hybrid_path)))
    families = {'popularity', 'content', 'bpr', 'hybrid'}
    expected_runs = 8
    if include_ablations:
        config.update(include_ablations=True, exploratory_top50=True)
        families.update(('cf_topics', 'cf_difficulty'))
        expected_runs += 6
    path.write_text(yaml.safe_dump(config))
    fits=[]; ranked=[]; raw={}; factors_seen=[]
    original_train=module.train_bpr
    def fit(asof,config_path,seed,**kwargs):
        assert kwargs.get('fallback') is None
        bundle=original_train(asof,config_path,seed,**kwargs)
        raw[seed]=bundle
        fits.append(seed)
        return bundle
    from pers.models.hybrid import train_hybrid
    original_hybrid=train_hybrid
    def hybrid(asof,profiles,bundle,*args,**kwargs):
        assert bundle is raw[bundle.artifacts['seed']]
        assert bundle.scorer.fallback is None
        result=original_hybrid(asof,profiles,bundle,*args,**kwargs)
        assert result.scorer.cf.user_factors is bundle.scorer.user_factors
        factors_seen.append(bundle.artifacts['seed'])
        return result
    from pers.recommendation import service
    original_score=service.rank_offline if include_ablations else module.recommend_many
    def score(requests,bundle,*args,**kwargs):
        if include_ablations:
            requests, bundle = bundle, requests
        ranked.append(bundle.family)
        if bundle.family=='bpr':
            assert bundle.scorer.fallback is not None
            assert bundle.scorer.user_factors is raw[bundle.artifacts['seed']].scorer.user_factors
        if bundle.family in ('cf_topics', 'cf_difficulty'):
            seed = bundle.artifacts['cf_parameters']['seed']
            assert bundle.scorer.cf is raw[seed].scorer
        if include_ablations:
            return original_score(bundle, requests, *args, **kwargs)
        return original_score(requests, bundle, *args, **kwargs)
    original_labels=inputs.load_validation_labels
    def labels(*args,**kwargs):
        assert fits==config['seeds']==factors_seen
        assert len(ranked)==expected_runs
        return original_labels(*args,**kwargs)
    monkeypatch.setattr(module,'train_bpr',fit)
    monkeypatch.setattr(module,'train_hybrid',hybrid,raising=False)
    if include_ablations:
        monkeypatch.setattr(service, 'rank_offline', score)
    else:
        monkeypatch.setattr(module,'recommend_many',score)
    monkeypatch.setattr(inputs,'load_validation_labels',labels)
    result=module.run_validation(path)
    manifest=json.loads(result.read_text())
    assert len(manifest['models'])==expected_runs
    assert {r['model'] for r in manifest['models']}==families
    assert manifest['test_labels_loaded'] is False
    for model in manifest['models']:
        for truth in ('solved','attempted'):
            report=model['reports'][truth]
            assert all(key in report for key in ('macro_precision','macro_recall','macro_ndcg',
                'macro_hit_rate','macro_mrr','macro_band_ratio','gap_mean','gap_quantiles'))
    assert len(list(result.parent.glob('seed-*-factors.npz')))==3
    summary=json.loads((result.parent/'summary.json').read_text())
    assert set(summary)==families
    if include_ablations:
        assert manifest['exploratory_ks'] == [10, 20, 50]
        top_k = json.loads((result.parent/'top-k-summary.json').read_text())
        assert set(top_k) == {'solved', 'attempted'}
        assert all(set(rows) == families for rows in top_k.values())
    assert 'MRR@10' in (result.parent/'report.md').read_text(encoding='utf-8')
    for name,digest in manifest['outputs'].items():assert _sha(result.parent/name)==digest


def test_hybrid_band_mismatch_stops_before_training(experiments,monkeypatch):
    import pers.experiments.temporal.runner as module
    path,config,_,_=experiments
    hybrid=path.parent/'hybrid.yaml'
    hybrid.write_text(yaml.safe_dump(dict(schema_version='0.1',challenge_band=dict(delta_low=0,delta_high=99999),
        hybrid=dict(variant='hybrid',transform='minmax',tau=200,weights=[.8,.1,.1]))))
    config.update(models=['popularity','content','bpr','hybrid'],
        hybrid_config=dict(path=str(hybrid),sha256=_sha(hybrid)))
    path.write_text(yaml.safe_dump(config))
    monkeypatch.setattr(module,'train_bpr',lambda *a,**k:pytest.fail('training before config check'))
    monkeypatch.setattr(module,'train_popularity',lambda *a,**k:pytest.fail('training before config check'))
    with pytest.raises(ValueError,match='same challenge_band'):
        module.run_validation(path)


@pytest.mark.parametrize('field,value', [('models', []), ('models', ['oops']),
    ('models', ['content', 'content']), ('relevances', ['test']), ('relevances', ['attempted'])])
def test_baseline_selection_rejects_invalid_scope(experiments, field, value):
    from pers.experiments.temporal.runner import _load_experiments
    path, config, _, _ = experiments
    config[field] = value
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(ValueError):
        _load_experiments(path)


@pytest.mark.parametrize('limit', [20, 50])
def test_exploratory_top_k_publishes_same_prefix_and_separate_metrics(experiments, limit):
    import gzip
    import json

    from pers.experiments.temporal.runner import run_validation

    path, _, write, _ = experiments
    write(models=['popularity'], relevances=['solved', 'attempted'], **{f'exploratory_top{limit}': True})
    manifest_path = run_validation(path)
    manifest = _strict_json(manifest_path)
    assert manifest['k'] == 10 and manifest['exploratory_ks'] == ([10, 20, 50] if limit == 50 else [10, 20])
    assert manifest['test_labels_loaded'] is False
    folder = manifest_path.parent
    top10 = _strict_json(folder/'rankings.json')['popularity']
    if limit == 50:
        rankings_name, report_name = 'rankings-top50.json.gz', 'top-k'
        with gzip.open(folder/rankings_name, 'rt', encoding='utf-8') as stream:
            extended = json.load(stream)['popularity']
    else:
        rankings_name, report_name = 'rankings-top20.json', 'top20'
        extended = _strict_json(folder/rankings_name)['popularity']
    assert top10 == [dict(row, items=row['items'][:10]) for row in extended]
    comparison = _strict_json(folder/f'{report_name}-summary.json')
    assert set(comparison) == {'solved', 'attempted'}
    assert comparison['solved']['popularity']['per_seed_top20'][0]['k'] == 20
    assert comparison['attempted']['popularity'][f'per_seed_top{limit}'][0]['k'] == limit
    assert {rankings_name, f'{report_name}-summary.json', f'{report_name}-report.md'} <= set(manifest['outputs'])


def test_validation_run_writes_manifest_and_per_user_files(experiments, tmp_path):
    from pers.experiments.temporal.runner import run_validation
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
    from pers.experiments.temporal.runner import run_validation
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
    from pers.experiments.common import _peak_working_set
    value = _peak_working_set()
    assert (isinstance(value, int) and value > 0) if sys.platform == 'win32' else value is None


def test_fallback_statistics_count_returned_sources():
    from pers.core.contracts import RankedItem, RankedList
    from pers.experiments.common import _fallback_stats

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
    import pers.experiments.temporal.runner as module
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
    import pers.experiments.temporal.runner as module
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
    import pers.experiments.temporal.runner as module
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
    import pers.experiments.temporal.runner as module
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
    import pers.experiments.temporal.runner as module
    path, config, write, _ = experiments
    write(**{name: dict(config[name], sha256='0' * 64)})
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='checksum'):
        module.run_validation(path)


def test_profiles_and_content_challenge_bands_must_be_equal(experiments, tmp_path, monkeypatch):
    import pers.experiments.temporal.runner as module
    path, config, write, _ = experiments
    other = content_config(tmp_path, name='content-other-band.yaml', challenge_band=dict(delta_low=-100, delta_high=250))
    write(content_config=dict(path=str(other), sha256=_sha(other)))
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='challenge_band'):
        module.run_validation(path)


def test_an_existing_run_folder_is_never_overwritten(experiments):
    from pers.experiments.temporal.runner import run_validation
    manifest = run_validation(experiments[0])
    before = {file.name: file.read_bytes() for file in manifest.parent.iterdir()}
    with pytest.raises(ValueError, match='already exists'):
        run_validation(experiments[0])
    assert {file.name: file.read_bytes() for file in manifest.parent.iterdir()} == before


@pytest.mark.parametrize('absolute', [False, True])
def test_validation_output_must_stay_inside_workspace(experiments, tmp_path, monkeypatch, absolute):
    import pers.experiments.temporal.runner as module
    path, _, write, _ = experiments
    outside = tmp_path.parent / (tmp_path.name + '-outside')
    write(output_root=str(outside) if absolute else '../' + outside.name)
    monkeypatch.setattr(module, 'execute_validation', lambda *a, **kw: pytest.fail('reached dataset loading'))
    with pytest.raises(ValueError, match='output.*workspace'):
        module.run_validation(path)
    assert not outside.exists()


@pytest.mark.parametrize('seeds', [[1, 2], [1, 1, 2], [True, 2, 3], [1, 2, -3], [1, 2, '3'], [1.0, 2, 3], 'abc', None])
def test_seeds_must_be_three_distinct_non_negative_integers(experiments, monkeypatch, seeds):
    import pers.experiments.temporal.runner as module
    path, _, write, _ = experiments
    write(seeds=seeds)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='seeds'):
        module.run_validation(path)


@pytest.mark.parametrize('change', [dict(run_id='../escape'), dict(run_id=''), dict(run_id=7), dict(schema_version='0.2'),
                                    dict(extra_key=1), dict(profiles_config=dict(path='x.yaml')),
                                    dict(bpr_config=dict(path='x.yaml', sha256='not-a-hash'))])
def test_experiments_config_fails_closed(experiments, monkeypatch, change):
    import pers.experiments.temporal.runner as module
    path, _, write, _ = experiments
    write(**change)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError):
        module.run_validation(path)


def test_experiments_config_requires_every_key(experiments, monkeypatch):
    import pers.experiments.temporal.runner as module
    path, config, _, _ = experiments
    config.pop('seeds')
    _write_yaml(path, config)
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('reached the guarded runner'))
    with pytest.raises(ValueError, match='experiments config'):
        module.run_validation(path)


def test_profiles_must_match_their_user_and_the_as_of_cutoff():
    from types import SimpleNamespace
    from pers.experiments.temporal.runner import _check_profiles
    as_of = SimpleNamespace(cutoff=CUTOFF)
    _check_profiles({'u1': content_profile('u1')}, as_of)
    with pytest.raises(ValueError, match='profile'):
        _check_profiles({'u2': content_profile('u1')}, as_of)
    with pytest.raises(ValueError, match='profile'):
        _check_profiles({'u1': content_profile('u1')}, SimpleNamespace(cutoff=datetime(2025, 7, 1, tzinfo=timezone.utc)))


def test_committed_pending_template_is_refused_before_any_run(project_root, monkeypatch):
    import pers.experiments.temporal.runner as module
    monkeypatch.setattr(module, 'execute_validation', lambda *a: pytest.fail('template reached the guarded runner'))
    template = project_root / 'configs' / 'templates' / 'experiments.yaml'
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
    from pers.experiments.temporal.runner import run_validation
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
    from pers.experiments.common import _candidate_summary
    assert _candidate_summary({}) == {'users_total': 0, 'users_with_empty_candidate_set': 0, 'total': 0,
                                      'min': None, 'median': None, 'max': None}
    assert _candidate_summary({'a': 0, 'b': 3, 'c': 5}) == {'users_total': 3, 'users_with_empty_candidate_set': 1,
                                                            'total': 8, 'min': 0, 'median': 3, 'max': 5}


def test_per_user_rows_carry_fallback_flags_and_ranked_score_sources(multi_experiments, multi_validation_run):
    from pers.experiments.temporal.runner import run_validation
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
    import pers.experiments.temporal.runner as module

    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, 'version', missing)
    for name in ('train_popularity', 'train_content', 'train_bpr', 'execute_validation'):
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('reached heavy work after a failed environment lookup'))
    with pytest.raises(metadata.PackageNotFoundError):
        module.run_validation(experiments[0])


def test_bpr_diagnostics_reproduces_and_persists_before_labels(multi_experiments, tmp_path, monkeypatch):
    import json
    import numpy as np
    from pathlib import Path
    from pers.experiments.temporal.runner import run_validation
    from pers.experiments.analysis.bpr_diagnostics import run_diagnostics
    import pers.evaluation.run_inputs as label_module

    path, config, _, _ = multi_experiments
    baseline = run_validation(path)
    baseline_per_user = baseline.parent / 'per_user.json'
    original_hashes = (_sha(baseline), _sha(baseline_per_user))
    rerun = _write_yaml(tmp_path / 'configs' / 'rerun.yaml',
                        {**config, 'run_id': 'fixture-reproduction', 'output_root': 'out/diagnostics'})
    diagnostic = _write_yaml(tmp_path / 'configs' / 'diagnostics.yaml', dict(
        schema_version='0.1', **{name: dict(path=str(p), sha256=_sha(p)) for name, p in [
            ('experiments_config', rerun), ('baseline_manifest', baseline),
            ('baseline_per_user', baseline_per_user)]}))
    stage = tmp_path / 'out/diagnostics/.fixture-reproduction-diagnostics-incomplete'
    load = label_module.load_validation_labels
    label_state = {'loaded': False}
    original_read = Path.read_text

    def forbid_early_outcomes(self, *args, **kwargs):
        if self.resolve() == baseline_per_user.resolve():
            assert label_state['loaded'], 'baseline per-user outcomes parsed before evaluator'
        return original_read(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', forbid_early_outcomes)

    def check_before_labels(*args, **kwargs):
        for seed in config['seeds']:
            assert (stage / f'seed-{seed}-factors.npz').exists()
            assert (stage / f'seed-{seed}-scores.npz').exists()
        labels = load(*args, **kwargs)
        label_state['loaded'] = True
        return labels

    monkeypatch.setattr(label_module, 'load_validation_labels', check_before_labels)
    final = run_diagnostics(diagnostic)
    manifest = _strict_json(final)
    assert manifest['status'] == 'complete' and manifest['test_labels_loaded'] is False
    source_root = Path(__file__).resolve().parents[2]
    for name in ('src/pers/core/contracts.py', 'src/pers/evaluation/metrics.py'):
        assert manifest['source_sha256'][name] == _sha(source_root / name)
    summary = _strict_json(final.parent / 'diagnostics-summary.json')
    assert len(summary['seeds']) == 3
    for row in summary['seeds']:
        assert row['top10_mismatch_users'] == []
        assert row['metrics_match']
        assert sum(row['rank_bins'].values()) == row['positive_pairs']
        with np.load(final.parent / f"seed-{row['seed']}-factors.npz", allow_pickle=False) as saved:
            assert np.isfinite(saved['user_factors']).all()
            assert np.isfinite(saved['item_factors']).all()
            assert saved['user_factors'].shape[0] == len(saved['users'])
            users = {uid: i for i, uid in enumerate(saved['users'])}
            items = {pid: i for i, pid in enumerate(saved['items'])}
            uf, itf = saved['user_factors'], saved['item_factors']
        with np.load(final.parent / f"seed-{row['seed']}-scores.npz", allow_pickle=False) as saved:
            assert len(saved['scores']) == summary['candidate_pairs']
            scores = saved['scores']
        with np.load(final.parent / 'candidates.npz', allow_pickle=False) as saved:
            for i, uid in enumerate(saved['users']):
                start, end = saved['offsets'][i:i+2]
                ids = saved['problems'][saved['indices'][start:end]]
                for j, pid in enumerate(ids, start=int(start)):
                    if uid in users and pid in items:
                        assert scores[j] == pytest.approx(float(np.dot(uf[users[uid]], itf[items[pid]])), abs=1e-7)
    for name, digest in manifest['outputs'].items():
        assert _sha(final.parent / name) == digest
    assert (_sha(baseline), _sha(baseline_per_user)) == original_hashes
    assert not stage.exists()
    with pytest.raises(ValueError, match='already exists'):
        run_diagnostics(diagnostic)


def test_bpr_diagnostics_rejects_bad_reference_before_training(tmp_path, monkeypatch):
    import pers.experiments.analysis.bpr_diagnostics as module
    reference = tmp_path / 'source.json'
    reference.write_text('{}', encoding='utf-8')
    path = _write_yaml(tmp_path / 'bad.yaml', dict(schema_version='0.1',
        **{name: dict(path=str(reference), sha256='0' * 64) for name in
           ['experiments_config', 'baseline_manifest', 'baseline_per_user']}))
    monkeypatch.setattr(module, 'run_validation', lambda *a, **k: pytest.fail('training reached'))
    with pytest.raises(ValueError, match='checksum'):
        module.run_diagnostics(path)


def test_bpr_grid_reuses_one_point_without_early_labels(multi_experiments, tmp_path, monkeypatch):
    from pathlib import Path
    import gzip
    import numpy as np
    import pers.experiments.selection.bpr as module
    import pers.evaluation.run_inputs as label_module
    from pers.experiments.temporal.runner import run_validation
    from pers.experiments.analysis.bpr_diagnostics import run_diagnostics

    path, config, _, _ = multi_experiments
    baseline = run_validation(path)
    rerun = _write_yaml(tmp_path/'configs'/'reproduction.yaml', {**config, 'run_id': 'reproduction'})
    diagnostics = _write_yaml(tmp_path/'configs'/'diagnostics.yaml', dict(schema_version='0.1',
        **{k: dict(path=str(p), sha256=_sha(p)) for k,p in [
            ('experiments_config',rerun), ('baseline_manifest',baseline),
            ('baseline_per_user',baseline.parent/'per_user.json')]}))
    reuse = run_diagnostics(diagnostics)
    original_hash = _sha(reuse)
    select = _write_yaml(tmp_path/'configs'/'selection.yaml', dict(schema_version='0.1',
        grid_id=module.GRID_ID, run_id='selection', output_root='out/selection',
        experiments_config=dict(path=str(path), sha256=_sha(path)),
        reuse_manifest=dict(path=str(reuse), sha256=_sha(reuse))))
    # Two fixture points only. The separate unit test enforces the real 12-point grid.
    points = [dict(factors=4, regularization=0.01, learning_rate=0.05),
              dict(factors=2, regularization=0.01, learning_rate=0.05)]
    monkeypatch.setattr(module, 'grid_points', lambda: points)
    trained = []
    train = module.train_bpr

    def capture(*args, **kwargs):
        trained.append(args[2])
        return train(*args, **kwargs)

    monkeypatch.setattr(module, 'train_bpr', capture)
    destination = tmp_path/'out/selection/selection'
    load = label_module.load_validation_labels
    original_read = Path.read_text
    label_state = {'loaded': False}

    def read_after_labels(self, *args, **kwargs):
        if self.resolve() == (reuse.parent/'per_user.json').resolve():
            assert label_state['loaded'], 'old outcome records reached training phase'
        return original_read(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', read_after_labels)

    def load_after_scoring(*args, **kwargs):
        assert sorted(trained) == config['seeds']
        assert len(list((destination/'rankings').glob('*.gz'))) == 6
        assert len(list((destination/'factors').glob('*.npz'))) == 3
        result = load(*args, **kwargs)
        label_state['loaded'] = True
        return result

    monkeypatch.setattr(label_module, 'load_validation_labels', load_after_scoring)
    result = module.run_selection(select)
    manifest = _strict_json(result)
    assert manifest['source_sha256']['src/pers/core/contracts.py'] == _sha(
        Path(__file__).resolve().parents[2] / 'src/pers/core/contracts.py')
    assert manifest['configs'] == 2 and manifest['newly_trained_runs'] == 3 and manifest['reused_runs'] == 3
    assert manifest['status'] == 'complete' and manifest['g3_locked'] is False
    assert manifest['test_labels_loaded'] is False and manifest['future_labels_used_by_trainers'] is False
    table = _strict_json(result.parent/'scoreboard.json')
    selected = _strict_json(result.parent/'selection.json')
    assert selected['config_id'] == table[0]['config_id']
    assert table[0]['mean_ndcg'] >= table[1]['mean_ndcg']
    assert all(len(row['seeds']) == 3 for row in table)
    with gzip.open(result.parent/'per_user.json.gz', 'rt', encoding='utf-8') as stream:
        import json
        users = json.load(stream)
    assert len(users) == 6
    for row in table:
        for seed in row['seeds']:
            p = Path(seed['factor']['path'])
            p = p if p.is_absolute() else tmp_path/p
            with np.load(p, allow_pickle=False) as factors:
                assert factors['user_factors'].shape[1] == row['parameters']['factors'] + 1
                assert np.isfinite(factors['item_factors']).all()
    for name, digest in manifest['outputs'].items(): assert _sha(result.parent/name) == digest
    assert _sha(reuse) == original_hash
    with pytest.raises(ValueError, match='already exists'): module.run_selection(select)


def test_bpr_grid_bad_pins_stop_before_features(tmp_path, monkeypatch):
    import pers.experiments.selection.bpr as module
    p = tmp_path/'ref.yaml'
    p.write_text('{}', encoding='utf-8')
    config = _write_yaml(tmp_path/'selection.yaml', dict(schema_version='0.1', grid_id=module.GRID_ID,
        run_id='bad-pins', output_root='out', **{key:dict(path=str(p),sha256='0'*64)
            for key in ['experiments_config','reuse_manifest']}))
    monkeypatch.setattr(module, 'execute_validation', lambda *a, **k: pytest.fail('features reached'))
    with pytest.raises(ValueError, match='checksum'): module.run_selection(config)
