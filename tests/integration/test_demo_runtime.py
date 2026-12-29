"""Demo runtime over a synthetic bundle: shared-service parity, gap definition, fallback flags and filters."""
import json
from types import SimpleNamespace

import duckdb
import pytest

from pers.core.contracts import RecommendationRequest
from pers.demo.bundle import CONTEXTS, MODELS, load_bundle, package_demo
from pers.demo.runtime import DemoRuntime, UnknownModel, UnknownSample, _reasons, band_position
from pers.profiles import effective_proficiency
from pers.recommendation.candidates import _build_candidates, build_candidates
from pers.recommendation.service import recommend

FILTERS = ({}, {'tags': ['dp'], 'rating_min': 900}, {'rating_max': 1000})
CF_MODELS = ('hybrid', 'als', 'bpr')  # models with user/item factors: cold users and cold items exist for these only
TIME_MODELS = ('time_bpr', 'time_als')  # the fixture has factors for them in Temporal only
RANDOM_MODELS = tuple(m for m in MODELS if m not in TIME_MODELS)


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


def _unmasked_history(context):
    """(user, verdict, problem) rows of the full, unmasked history shipped with the bundle."""
    with duckdb.connect() as db:
        return db.execute('SELECT user_id, verdict, problem_id FROM read_parquet(?)', [str(context.history)]).fetchall()


def test_random_never_returns_full_history_accepted(runtime, bundle):
    context, state = bundle.contexts['random_ac'], runtime._contexts['random_ac']
    history = _unmasked_history(context)
    solved = {}
    for user, verdict, problem in history:
        if verdict == 'OK':
            solved.setdefault(user, set()).add(problem)
    with duckdb.connect() as db:
        masked_rows = db.execute("SELECT user_id, verdict, problem_id FROM read_parquet(?) WHERE verdict IN ('OK', 'SKIPPED')",
                                 [str(context.view_manifest.parent / 'events.parquet')]).fetchall()
    masked_ok = {(user, problem) for user, verdict, problem in masked_rows if verdict == 'OK'}
    held_out = {(user, problem) for user, problems in solved.items() for problem in problems
                if (user, problem) not in masked_ok and problem in context.catalog_ids}
    assert held_out
    for user, problem in held_out:
        rows = [dict(user_id=u, verdict=v, problem_id=p) for u, v, p in masked_rows if u == user]
        # The rule bites: built from the masked view alone, this held-out pair would be a candidate.
        assert problem in _build_candidates(state.view, user, {}, {'events': rows}, catalog=state.partition).problem_ids
        for model in RANDOM_MODELS:
            ids = {i.problem_id for i in runtime.recommend('random_ac', model, user, 10, {}).items}
            assert ids and problem not in ids
    for user in context.users:
        for model in RANDOM_MODELS:
            ids = {i.problem_id for i in runtime.recommend('random_ac', model, user, 10, {}).items}
            assert ids and not ids & solved.get(user, set())


def test_random_ranking_matches_shared_service_on_unmasked_history(runtime, bundle):
    state = runtime._contexts['random_ac']
    history = _unmasked_history(bundle.contexts['random_ac'])
    for user in ('u_hist', 'u_few', 'u_cold'):
        rows = [dict(user_id=u, verdict=v, problem_id=p) for u, v, p in history if u == user]
        for model in RANDOM_MODELS:
            for filters in FILTERS:
                result = runtime.recommend('random_ac', model, user, 10, filters)
                bundle_ = state.models[model]
                candidates = _build_candidates(state.view, user, filters, {'events': rows}, catalog=state.partition)
                expected = recommend(RecommendationRequest(user, 10, filters, bundle_.model_id), bundle_, state.view, candidates)
                assert [i.problem_id for i in result.items] == [i.problem_id for i in expected.ranked.items]
                assert result.candidates_after_filter == expected.candidate_count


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
            results = [runtime.recommend(context, model, user, 10, {}) for model in runtime._contexts[context].models]
            assert len({(r.proficiency_estimate, r.challenge_band) for r in results}) == 1
            assert results[0].proficiency_estimate is not None and results[0].challenge_band is not None


def test_profile_summary_matches_cutoff_profile_and_histogram(runtime):
    for name in CONTEXTS:
        state = runtime._contexts[name]
        for user in ('u_hist', 'u_few', 'u_cold'):
            result = runtime.recommend(name, 'hybrid', user, 3, {})
            summary, profile = result.profile, state.profiles[user]
            counts = profile.evidence_counts
            assert summary['counts']['accepted'] == counts['accepted_problems']
            assert summary['counts']['attempted'] == counts['interacted_problems']
            assert summary['counts']['accepted_rated'] + summary['counts']['accepted_unrated'] == counts['accepted_problems']
            assert sum(b['count'] for b in summary['rating_distribution']['buckets']) == summary['counts']['accepted_rated']
            assert summary['global_proficiency'] == result.proficiency_estimate
            assert {s['tag']: s['sufficient'] for s in summary['skills']}.items() <= {t: k.sufficient for t, k in profile.skills.items()}.items()
            assert abs(sum(t['share'] for t in summary['topic_preferences']) + (summary['topic_other_share'] or 0) - (1 if profile.topic_preferences else 0)) < 1e-3
            assert sorted(profile.missing_flags) == summary['flags']
            assert user not in json.dumps(summary)


def test_profile_without_proficiency_has_no_skills_and_missing_evidence_flag(runtime):
    summary = runtime.recommend('temporal', 'hybrid', 'u_cold', 3, {}).profile
    assert summary['global_proficiency'] is None and summary['skills'] == []
    assert 'no_global_proficiency' in summary['flags']


def test_profile_is_absent_for_generic_and_unavailable(runtime):
    assert runtime.recommend('temporal', 'hybrid', None, 3, {}).profile is None
    assert runtime.unavailable('temporal', 'hybrid').profile is None


def _panel_scores(runtime, context, model, user, filters):
    """Scores straight from the model's scorer on the same candidate set the runtime ranks."""
    state = runtime._contexts[context]
    rows = [dict(user_id=user, verdict=v, problem_id=p) for v, p in state.history.get(user, ())]
    candidates = _build_candidates(state.view, user, filters, {'events': rows}, catalog=state.partition)
    return state.models[model].scorer.score(user, list(candidates.problem_ids))


def test_hybrid_breakdown_reproduces_the_ranking_score(runtime):
    checked = 0
    for context in CONTEXTS:
        scorer = runtime._contexts[context].models['hybrid'].scorer
        for user in ('u_hist', 'u_few', 'u_cold'):
            for filters in FILTERS:
                scores = _panel_scores(runtime, context, 'hybrid', user, filters)
                for item in runtime.recommend(context, 'hybrid', user, 10, filters).items:
                    breakdown = item.breakdown
                    assert breakdown is not None and breakdown['model'] == 'hybrid'
                    assert [c['id'] for c in breakdown['components']] == ['cf', 'topics', 'difficulty']
                    assert breakdown['score'] == scores[item.problem_id][0]
                    applied = [c['applied_weight'] for c in breakdown['components']]
                    assert abs(sum(applied) - 1) < 1e-9
                    assert sum(c['contribution'] or 0 for c in breakdown['components']) == pytest.approx(breakdown['score'], abs=1e-9)
                    for component, weight in zip(breakdown['components'], scorer.weights):
                        assert component['weight'] == weight
                        assert (component['value'] is None) == (component['contribution'] is None)
                        assert component['value'] is None or 0 <= component['value'] <= 1
                        if component['value'] is None:
                            assert component['applied_weight'] == 0
                    checked += 1
    assert checked


def test_other_models_show_only_their_own_components(runtime):
    warm = runtime.recommend('temporal', 'bpr', 'u_hist', 10, {})
    assert warm.items
    for model in ('als', 'bpr'):
        for item in runtime.recommend('temporal', model, 'u_hist', 10, {}).items:
            assert item.breakdown['model'] == 'cf' and [c['id'] for c in item.breakdown['components']] == ['cf']
            assert item.breakdown['components'][0]['contribution'] is None
        for item in runtime.recommend('temporal', model, 'u_cold', 10, {}).items:  # no user factor: Content fallback
            assert item.breakdown['model'] == 'content'
            assert [c['id'] for c in item.breakdown['components']] == ['topics', 'difficulty']
            assert sum(c['contribution'] or 0 for c in item.breakdown['components']) == pytest.approx(item.breakdown['score'], abs=1e-9)


def test_content_and_popularity_never_claim_collaborative_filtering(runtime):
    for context in CONTEXTS:
        for user in ('u_hist', 'u_few', 'u_cold'):
            for model in ('content', 'popularity'):
                result = runtime.recommend(context, model, user, 10, {})
                assert result.items and result.result_mode == 'personalized'
                assert not {'missing_user_factor', 'cold_item'} & set(result.fallback_flags)
            assert all(i.breakdown is None and i.reasons == () and i.score_source == 'popularity'
                       for i in runtime.recommend(context, 'popularity', user, 10, {}).items)
        for item in runtime.recommend(context, 'content', 'u_hist', 10, {}).items:
            assert item.breakdown['model'] == 'content' and 'cf' not in item.reasons
            assert sum(c['contribution'] or 0 for c in item.breakdown['components']) == pytest.approx(item.breakdown['score'], abs=1e-9)


def test_generic_list_has_no_breakdown(runtime):
    assert all(item.breakdown is None for item in runtime.recommend('temporal', 'hybrid', None, 5, {}).items)


def test_cold_user_gets_fallback_without_band(runtime):
    for context in CONTEXTS:
        for model in CF_MODELS:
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


def test_flags_partial_components_no_proficiency_and_cold_item(runtime):
    cold_user = runtime.recommend('temporal', 'hybrid', 'u_cold', 10, {})
    assert {'missing_user_factor', 'no_proficiency', 'partial_components'} <= set(cold_user.fallback_flags)
    for model in ('als', 'bpr'):
        assert 'no_proficiency' in runtime.recommend('temporal', model, 'u_cold', 10, {}).fallback_flags
    for context in CONTEXTS:
        for model in CF_MODELS:
            result = runtime.recommend(context, model, 'u_hist', 10, {})
            item = next(i for i in result.items if i.problem_id == '11/F')  # the fixture problem without a CF factor
            assert 'cold_item' in result.fallback_flags and 'missing_user_factor' not in result.fallback_flags
            if model == 'hybrid':
                # all three components exist; the cold bit alone is not "partial", and CF is only a floor, not a reason
                assert item.score_source.startswith('hybrid_available_') and 'partial_components' not in result.fallback_flags
                assert 'cf' not in item.reasons
            else:
                assert item.score_source == 'cold_item' and item.reasons == ()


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
    with pytest.raises(ValueError):
        runtime.resolve('temporal', handle=None, sample_id=None)


def test_info_matches_demo_contract_without_user_ids(runtime):
    info = runtime.info()
    text = json.dumps(info, ensure_ascii=False)
    assert not any(user in text for user in ('u_hist', 'u_few', 'u_cold'))
    assert info['bundle_id'] == 'demo-fixture' and [c['id'] for c in info['contexts']] == list(CONTEXTS)
    assert info['rating_range'] == {'min': 800, 'max': 1300} and info['tags'] == ['dp', 'greedy', 'math']
    for context in info['contexts']:
        assert context['default_model'] == 'hybrid' and context['data_as_of'].endswith('Z')
        assert [m['id'] for m in context['models']] == list(MODELS if context['id'] == 'temporal' else RANDOM_MODELS)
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
    assert _reasons('hybrid_available_23', ('dp',), profile, 'within') == ('topics', 'difficulty')  # cold item: CF is only a floor
    assert _reasons('hybrid_available_23', ('math',), profile, 'below') == ()
    assert _reasons('hybrid_available_21', ('dp',), profile, 'within') == ('cf', 'difficulty')  # cold bit, topics unavailable: unchanged
    assert _reasons('content_no_evidence', ('dp',), profile, 'within') == ()


def test_invalid_request_values_are_rejected(runtime):
    for kwargs in (dict(k=0), dict(k=11), dict(model='nope'), dict(context='nope')):
        args = dict(context='temporal', model='hybrid', user_id=None, k=5, filters={}) | kwargs
        with pytest.raises(ValueError):
            runtime.recommend(**args)


def test_time_aware_models_are_offered_only_where_factors_exist(runtime):
    for model in TIME_MODELS:
        warm = runtime.recommend('temporal', model, 'u_hist', 10, {})
        assert warm.items and warm.result_mode == 'personalized'
        cold = runtime.recommend('temporal', model, 'u_cold', 10, {})
        assert 'missing_user_factor' in cold.fallback_flags and cold.result_mode == 'fallback'
        with pytest.raises(UnknownModel):
            runtime.recommend('random_ac', model, 'u_hist', 10, {})
        with pytest.raises(UnknownModel):
            runtime.unavailable('random_ac', model)
