"""Demo runtime over a synthetic bundle: shared-service parity, gap definition, fallback flags and filters."""
import json
from types import SimpleNamespace

import duckdb
import pytest

from pers.core.contracts import RecommendationRequest
from pers.demo.bundle import CONTEXTS, MODELS, load_bundle, package_demo
from pers.demo.runtime import DemoRuntime, UnknownSample, _reasons, band_position
from pers.profiles import effective_proficiency
from pers.recommendation.candidates import build_candidates
from pers.recommendation.service import recommend

FILTERS = ({}, {'tags': ['dp'], 'rating_min': 900}, {'rating_max': 1000})


@pytest.fixture
def bundle(demo_sources):
    return load_bundle(package_demo(demo_sources).parent)


@pytest.fixture
def runtime(bundle):
    return DemoRuntime.from_bundle(bundle)


def test_temporal_ranking_matches_shared_service(runtime):
    context = runtime._contexts['temporal']
    for user in ('u_hist', 'u_few', 'u_cold'):
        for model in MODELS:
            for filters in FILTERS:
                result = runtime.recommend('temporal', model, user, 10, filters)
                bundle = context.models[model]
                expected = recommend(RecommendationRequest(user, 10, filters, bundle.model_id), bundle, context.view,
                                     build_candidates(context.view, user, filters))
                assert [i.problem_id for i in result.items] == [i.problem_id for i in expected.ranked.items]
                assert result.candidates_after_filter == expected.candidate_count


def test_gap_matches_evaluator_definition(runtime):
    context = runtime._contexts['temporal']
    checked = 0
    for user in ('u_hist', 'u_few'):
        for model in MODELS:
            for item in runtime.recommend('temporal', model, user, 10, {}).items:
                proficiency, _ = effective_proficiency(context.profiles[user], item.tags)
                if item.rating is None or proficiency is None:
                    assert item.gap is None and item.band_position is None
                else:
                    assert item.gap == item.rating - proficiency
                    checked += 1
    assert checked


def test_random_never_returns_full_history_accepted(runtime, bundle):
    context = bundle.contexts['random_ac']
    with duckdb.connect() as db:
        solved = {}
        for user, problem in db.execute("SELECT user_id, problem_id FROM read_parquet(?) WHERE verdict = 'OK'",
                                        [str(context.history)]).fetchall():
            solved.setdefault(user, set()).add(problem)
        masked = {(u, p) for u, p in db.execute(
            "SELECT user_id, problem_id FROM read_parquet(?) WHERE verdict = 'OK'",
            [str(context.view_manifest.parent / 'events.parquet')]).fetchall()}
    assert any((user, problem) not in masked for user, problems in solved.items() for problem in problems)
    for user in context.users:
        for model in MODELS:
            ids = {i.problem_id for i in runtime.recommend('random_ac', model, user, 10, {}).items}
            assert not ids & solved.get(user, set())


def test_band_position_edges():
    assert band_position(1600, 1600.0, 0, 200) == 'within'
    assert band_position(1800, 1600.0, 0, 200) == 'within'
    assert band_position(1599, 1600.0, 0, 200) == 'below'
    assert band_position(1801, 1600.0, 0, 200) == 'above'
    assert band_position(None, 1600.0, 0, 200) is None
    assert band_position(1600, None, 0, 200) is None


def test_proficiency_and_band_same_for_all_models(runtime):
    for context in CONTEXTS:
        for user in ('u_hist', 'u_few'):
            results = [runtime.recommend(context, model, user, 10, {}) for model in MODELS]
            assert len({(r.proficiency_estimate, r.challenge_band) for r in results}) == 1
            assert results[0].proficiency_estimate is not None and results[0].challenge_band is not None


def test_cold_user_gets_fallback_without_band(runtime):
    for context in CONTEXTS:
        for model in MODELS:
            result = runtime.recommend(context, model, 'u_cold', 10, {})
            assert result.result_mode == 'fallback' and 'missing_user_factor' in result.fallback_flags
            assert result.proficiency_estimate is None and result.challenge_band is None
            assert result.items and all(i.band_position is None for i in result.items)


def test_warm_user_is_personalized_with_sorted_flags(runtime):
    result = runtime.recommend('temporal', 'hybrid', 'u_few', 10, {})
    assert result.result_mode == 'personalized' and 'missing_user_factor' not in result.fallback_flags
    assert list(result.fallback_flags) == sorted(set(result.fallback_flags))
    assert all(i.url.startswith('https://codeforces.com/problemset/problem/') for i in result.items)
    assert all(set(i.reasons) <= {'cf', 'topics', 'difficulty'} for i in result.items)


def test_tag_filter_is_any_of(runtime):
    result = runtime.recommend('temporal', 'hybrid', None, 10, {'tags': ['dp', 'greedy']})
    tags = {i.tags for i in result.items}
    assert ('dp',) in tags and ('greedy',) in tags
    assert all({'dp', 'greedy'} & set(i.tags) for i in result.items)


def test_filters_can_empty_the_list(runtime):
    result = runtime.recommend('temporal', 'hybrid', 'u_few', 10, {'rating_min': 5000})
    assert result.items == () and result.candidates_after_filter == 0
    assert result.result_mode == 'personalized'


def test_unknown_user_is_unavailable_offline(runtime):
    result = runtime.recommend('temporal', 'bpr', 'not-in-cohort', 5, {})
    assert (result.result_mode, result.items, result.candidates_after_filter) == ('unavailable_offline', (), 0)
    assert runtime.unavailable('random_ac', 'als').result_mode == 'unavailable_offline'


def test_generic_list_has_no_band_and_no_accepted_claim(runtime):
    result = runtime.recommend('temporal', 'hybrid', None, 10, {})
    assert result.result_mode == 'generic_fallback' and len(result.items) == 10
    assert result.proficiency_estimate is None and result.challenge_band is None
    assert all(i.reasons == () and i.band_position is None and i.gap is None for i in result.items)


def test_handle_lookup_ignores_case(runtime):
    assert runtime.resolve('temporal', handle='HIST_USER', sample_id=None) == 'u_hist'
    assert runtime.resolve('temporal', handle='nobody', sample_id=None) is None
    sample = runtime.info()['contexts'][0]['samples'][0]
    assert runtime.resolve('temporal', handle=None, sample_id=sample['sample_id']) in {'u_hist', 'u_few', 'u_cold'}
    with pytest.raises(UnknownSample):
        runtime.resolve('temporal', handle=None, sample_id='random_ac-A')


def test_info_matches_demo_contract_without_user_ids(runtime):
    info = runtime.info()
    text = json.dumps(info, ensure_ascii=False)
    assert not any(user in text for user in ('u_hist', 'u_few', 'u_cold'))
    assert info['bundle_id'] == 'demo-fixture' and [c['id'] for c in info['contexts']] == list(CONTEXTS)
    assert info['rating_range'] == {'min': 800, 'max': 1300} and info['tags'] == ['dp', 'greedy', 'math']
    for context in info['contexts']:
        assert context['default_model'] == 'hybrid' and context['data_as_of'].endswith('Z')
        assert [m['id'] for m in context['models']] == list(MODELS)
        assert all(set(s) == {'sample_id', 'label', 'group'} for s in context['samples'])


def test_reasons_follow_score_source_and_evidence():
    profile = SimpleNamespace(topic_preferences={'dp': 1.0})
    assert _reasons('bpr', ('dp',), profile, 'within') == ('cf',)
    assert _reasons('als', ('dp',), profile, None) == ('cf',)
    assert _reasons('cold_item', ('dp',), profile, 'within') == ()
    assert _reasons('user_fallback_content', ('dp',), profile, 'within') == ('topics', 'difficulty')
    assert _reasons('user_fallback:content_topic_only', ('dp',), profile, 'within') == ('topics',)
    assert _reasons('user_fallback:content_difficulty_only', ('dp',), profile, 'above') == ()
    assert _reasons('hybrid', ('dp',), profile, 'within') == ('cf', 'topics', 'difficulty')
    assert _reasons('hybrid', ('math',), profile, 'below') == ('cf',)
    assert _reasons('hybrid_available_05', ('dp',), profile, 'within') == ('cf', 'difficulty')
    assert _reasons('hybrid_available_23', ('dp',), profile, 'within') == ('cf', 'topics', 'difficulty')
    assert _reasons('content_no_evidence', ('dp',), profile, 'within') == ()


def test_invalid_request_values_are_rejected(runtime):
    for kwargs in (dict(k=0), dict(k=11), dict(model='nope'), dict(context='nope')):
        args = dict(context='temporal', model='hybrid', user_id=None, k=5, filters={}) | kwargs
        with pytest.raises(ValueError):
            runtime.recommend(**args)
