"""Synthetic fixtures only: profile builder behaviour, never real data or experiment results.

Estimator values below are FIXTURE values chosen for hand-computable expectations.
They are not tuned, selected or approved parameters.
"""
from datetime import datetime, timezone
import math

import pytest
import yaml

# Fixture estimator (cutoff in the `case` fixture is 2025-01-01T00:00:00Z).
FIXTURE = dict(estimator_version='fixture-estimator', quantile=0.5, window='all', min_evidence=2,
               quantile_method='linear', skill_smoothing_strength=1.5, tag_min_evidence=1.5)


def write_config(tmp_path, **overrides):
    estimator = {**FIXTURE, **overrides}
    path = tmp_path / 'profiles-fixture.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', estimator=estimator)), encoding='utf-8')
    return path


def set_problems(problems, specs):
    """specs: {index: (rating, tags)} replaces or appends fixture catalog rows (contest 10)."""
    by_index = {p['index']: p for p in problems}
    for index, (rating, tags) in specs.items():
        row = dict(contestId=10, index=index, name='fixture', tags=list(tags))
        if rating is not None:
            row['rating'] = rating
        if index in by_index:
            problems[problems.index(by_index[index])] = row
        else:
            problems.append(row)


def build(case, tmp_path, events, specs, **overrides):
    """Create fixture events/catalog, build the as-of view and return (user, view, config, profile)."""
    from pers.profiles import build_profile
    user, event, make, problems, *_ = case
    set_problems(problems, specs)
    for number, args in enumerate(events, 1):
        event(number, **{'when': '2024-12-01T00:00:00Z', **args})  # default is after the cutoff
    _, view, _ = make()
    config = write_config(tmp_path, **overrides)
    return user, view, config, build_profile(view, user, config)


LADDER = {i: (r, ['dp']) for i, r in zip('ABCDE', (800, 1000, 1200, 1400, 1600))}


@pytest.mark.parametrize('method,expected', [('linear', 1360.0), ('lower', 1200.0)])
def test_global_proficiency_is_quantile_of_distinct_rated_accepted(case, tmp_path, method, expected):
    events = [dict(problem=f'10/{i}') for i in 'ABCDE'] + [dict(problem='10/A')]  # repeated AC of A
    _, _, _, profile = build(case, tmp_path, events, LADDER, quantile=0.7, quantile_method=method)
    assert profile.global_proficiency == pytest.approx(expected)
    assert profile.evidence_counts['accepted_problems'] == 5
    assert profile.evidence_counts['accepted_with_rating'] == 5
    assert profile.evidence_counts['accepted_missing_rating'] == 0
    assert profile.missing_flags == frozenset()


def test_repeated_accepted_adds_no_evidence(case, tmp_path):
    events = [dict(problem='10/A'), dict(problem='10/A'), dict(problem='10/B')]
    user, view, _, enough = build(case, tmp_path, events, LADDER, min_evidence=2)
    assert enough.global_proficiency == pytest.approx(900.0)
    assert enough.evidence_counts['accepted_with_rating'] == 2
    from pers.profiles import build_profile
    # 3 AC events but only 2 distinct problems: a threshold of 3 is not met
    assert build_profile(view, user, write_config(tmp_path, min_evidence=3)).global_proficiency is None


def test_accepted_without_rating_is_counted_but_not_used(case, tmp_path):
    specs = {**LADDER, 'A': (None, ['dp'])}
    events = [dict(problem=f'10/{i}') for i in 'ABC']
    _, _, _, profile = build(case, tmp_path, events, specs)
    assert profile.global_proficiency == pytest.approx(1100.0)  # median of B=1000, C=1200 only
    assert profile.evidence_counts['accepted_problems'] == 3
    assert profile.evidence_counts['accepted_with_rating'] == 2
    assert profile.evidence_counts['accepted_missing_rating'] == 1


def test_too_little_evidence_is_unknown_not_zero(case, tmp_path):
    from pers.profiles import effective_proficiency
    _, _, _, profile = build(case, tmp_path, [dict(problem='10/A')], LADDER, min_evidence=2)
    assert profile.global_proficiency is None
    assert 'no_global_proficiency' in profile.missing_flags
    assert dict(profile.skills) == {}
    assert effective_proficiency(profile, ['dp']) == (None, True)
    assert profile.evidence_counts['accepted_with_rating'] == 1


SKILL_SPECS = {'A': (1000, ['dp']), 'B': (1200, ['dp', 'math']), 'C': (1400, ['math']), 'D': (1600, ['graphs']),
               'E': (1200, [])}


def test_skills_smooth_toward_global_and_split_weight_across_tags(case, tmp_path):
    events = [dict(problem=f'10/{i}') for i in 'ABCDE']
    _, _, _, profile = build(case, tmp_path, events, SKILL_SPECS, min_evidence=3)
    # Rated AC: A1000 B1200 C1400 D1600 E1200 -> median 1200 (E has no tags: global only)
    assert profile.global_proficiency == pytest.approx(1200.0)
    dp, math_, graphs = profile.skills['dp'], profile.skills['math'], profile.skills['graphs']
    assert dp.evidence_weight == pytest.approx(1.5) and math_.evidence_weight == pytest.approx(1.5)
    assert graphs.evidence_weight == pytest.approx(1.0)  # not multiplied by anything
    # (sum(w*r) + k*global) / (sum(w) + k), k=1.5
    assert dp.value == pytest.approx((1000 + 0.5 * 1200 + 1.5 * 1200) / 3)
    assert math_.value == pytest.approx((0.5 * 1200 + 1400 + 1.5 * 1200) / 3)
    assert graphs.value == pytest.approx((1600 + 1.5 * 1200) / 2.5)
    assert (dp.sufficient, math_.sufficient, graphs.sufficient) == (True, True, False)
    assert 'E' not in profile.skills and set(profile.skills) == {'dp', 'math', 'graphs'}
    assert profile.evidence_counts['tags_sufficient'] == 2
    assert profile.evidence_counts['tags_insufficient'] == 1


def test_effective_proficiency_falls_back_to_global_with_uncertainty(case, tmp_path):
    from pers.profiles import effective_proficiency
    events = [dict(problem=f'10/{i}') for i in 'ABCD']
    _, _, _, profile = build(case, tmp_path, events, SKILL_SPECS, min_evidence=3)
    assert profile.global_proficiency == pytest.approx(1300.0)  # median of 1000,1200,1400,1600
    dp, math_ = profile.skills['dp'].value, profile.skills['math'].value
    assert effective_proficiency(profile, ['dp', 'math']) == (pytest.approx((dp + math_) / 2), False)
    # graphs is insufficient: uses global 1300, not its own smoothed value
    assert profile.skills['graphs'].value != pytest.approx(1300.0)
    assert effective_proficiency(profile, ['dp', 'graphs']) == (pytest.approx((dp + 1300) / 2), True)
    assert effective_proficiency(profile, ['unseen_tag']) == (pytest.approx(1300.0), True)
    assert effective_proficiency(profile, []) == (pytest.approx(1300.0), True)


def test_twelve_month_window_limits_accepted_evidence_but_not_preferences(case, tmp_path):
    specs = {'A': (800, ['old']), 'B': (1000, ['b']), 'C': (1200, ['c']), 'D': (1600, ['older']), 'E': (1400, ['e'])}
    events = [dict(problem='10/A', when='2023-06-01T00:00:00Z'),            # AC before the window
              dict(problem='10/B', when='2024-06-01T00:00:00Z'),
              dict(problem='10/C', when='2024-07-01T00:00:00Z'),
              dict(problem='10/D', when='2023-06-01T00:00:00Z', verdict='WRONG_ANSWER'),  # old failed attempt
              dict(problem='10/E', when='2024-01-01T00:00:00Z')]            # exactly at the window start
    _, view, _, windowed = build(case, tmp_path, events, specs, window='12_months', min_evidence=3)
    assert windowed.evidence_counts['accepted_problems'] == 4
    assert windowed.evidence_counts['accepted_in_window'] == 3
    assert windowed.global_proficiency == pytest.approx(1200.0)  # median of B, C, E
    assert set(windowed.skills) == {'b', 'c', 'e'}
    assert set(windowed.topic_preferences) == {'old', 'b', 'c', 'older', 'e'}  # preferences ignore the window
    assert windowed.evidence_counts['interacted_problems'] == 5
    from pers.profiles import build_profile
    user = windowed.user_id
    everything = build_profile(view, user, write_config(tmp_path, window='all', min_evidence=3))
    assert everything.global_proficiency == pytest.approx(1100.0)  # median of A, B, C, E
    assert everything.evidence_counts['accepted_in_window'] == 4


def test_window_is_decided_by_first_accepted_event(case, tmp_path):
    specs = {'A': (800, ['a']), 'B': (1000, ['b']), 'C': (1200, ['c'])}
    events = [dict(problem='10/A', when='2023-06-01T00:00:00Z'),
              dict(problem='10/A', when='2024-06-01T00:00:00Z'),            # repeat AC inside the window
              dict(problem='10/B', when='2024-06-01T00:00:00Z'),
              dict(problem='10/C', when='2024-07-01T00:00:00Z')]
    _, _, _, profile = build(case, tmp_path, events, specs, window='12_months')
    assert profile.evidence_counts['accepted_problems'] == 3
    assert profile.evidence_counts['accepted_in_window'] == 2
    assert profile.global_proficiency == pytest.approx(1100.0)  # B and C only
    assert 'a' not in profile.skills


def test_null_verdict_is_an_interaction_but_not_accepted(case, tmp_path):
    specs = {'A': (1000, ['a']), 'B': (1200, ['b'])}
    _, _, _, profile = build(case, tmp_path, [dict(problem='10/A', verdict=None), dict(problem='10/B')], specs,
                             min_evidence=1)
    assert profile.evidence_counts['accepted_problems'] == 1
    assert profile.evidence_counts['interacted_problems'] == 2
    assert set(profile.topic_preferences) == {'a', 'b'}


def test_feb_29_cutoff_fails_closed_for_twelve_month_window():
    from pers.profiles import _window_start
    with pytest.raises(ValueError):
        _window_start(datetime(2024, 2, 29, tzinfo=timezone.utc), '12_months')
    assert _window_start(datetime(2024, 2, 29, tzinfo=timezone.utc), 'all') == '-infinity'


def test_empty_user_ids_return_empty_mapping(case, tmp_path):
    from pers.profiles import build_profiles
    _, _, make, *_ = case
    _, view, _ = make()
    assert build_profiles(view, [], write_config(tmp_path)) == {}


def test_noneligible_and_skipped_events_do_not_count(case, tmp_path):
    specs = {'A': (1000, ['a']), 'B': (1200, ['b']), 'C': (1400, ['c']), 'D': (1600, ['d'])}
    events = [dict(problem='10/A'),
              dict(problem='10/B', ptype='VIRTUAL'),            # not train_activity_eligible
              dict(problem='10/C', verdict='SKIPPED'),          # not an interaction
              dict(problem='10/D', verdict='WRONG_ANSWER')]
    _, _, _, profile = build(case, tmp_path, events, specs, min_evidence=1)
    assert profile.evidence_counts['accepted_problems'] == 1
    assert profile.global_proficiency == pytest.approx(1000.0)
    assert profile.evidence_counts['interacted_problems'] == 2
    assert set(profile.topic_preferences) == {'a', 'd'}


def test_topic_preferences_include_failed_attempts_and_sum_to_one(case, tmp_path):
    specs = {'A': (1000, ['dp', 'math']), 'B': (1200, ['dp'])}
    events = [dict(problem='10/A'), dict(problem='10/A'), dict(problem='10/B', verdict='WRONG_ANSWER')]
    _, _, _, profile = build(case, tmp_path, events, specs)
    assert dict(profile.topic_preferences) == pytest.approx({'dp': 0.75, 'math': 0.25})
    assert math.isclose(sum(profile.topic_preferences.values()), 1.0)
    assert profile.evidence_counts['interacted_problems'] == 2
    assert 'no_topic_preferences' not in profile.missing_flags


def test_empty_history_has_empty_preferences_and_flags(case, tmp_path):
    from pers.profiles import build_profile
    _, _, make, *_ = case
    _, view, _ = make()
    profile = build_profile(view, 'u_unknown', write_config(tmp_path))
    assert dict(profile.topic_preferences) == {} and dict(profile.skills) == {}
    assert profile.global_proficiency is None
    assert profile.missing_flags == {'no_global_proficiency', 'no_topic_preferences'}
    assert all(count == 0 for count in profile.evidence_counts.values())


def test_batch_profiles_equal_single_user_profiles(case, tmp_path):
    from pers.profiles import build_profile, build_profiles
    events = [dict(problem=f'10/{i}') for i in 'ABC'] + [dict(problem='10/D', verdict='WRONG_ANSWER')]
    user, view, config, _ = build(case, tmp_path, events, SKILL_SPECS)
    profiles = build_profiles(view, [user, 'u_empty'], config)
    assert list(profiles) == [user, 'u_empty']
    assert profiles[user] == build_profile(view, user, config)
    assert profiles['u_empty'] == build_profile(view, 'u_empty', config)
    assert profiles[user].source == {'view_id': view.view_id, 'snapshot_id': view.snapshot_id}
    assert profiles[user].cutoff == view.cutoff
    assert profiles[user].estimator_version == 'fixture-estimator'
    assert profiles[user].estimator_params['quantile_method'] == 'linear'


def test_sample_profile_output(case, tmp_path, capsys):
    """Prints a fixture profile so evidence coverage and missing counts can be inspected (pytest -s)."""
    from pers.profiles import build_profiles
    events = [dict(problem=f'10/{i}') for i in 'ABC'] + [dict(problem='10/D', verdict='WRONG_ANSWER')]
    user, view, config, _ = build(case, tmp_path, events, SKILL_SPECS)
    profiles = build_profiles(view, [user, 'u_empty'], config)
    with capsys.disabled():
        print('\nFIXTURE sample profiles (synthetic data)')
        for who, profile in profiles.items():
            print(who[:8], 'global=', profile.global_proficiency, 'missing=', sorted(profile.missing_flags))
            print('   evidence=', dict(profile.evidence_counts))
            print('   skills=', {t: (round(s.value, 1), s.evidence_weight, s.sufficient) for t, s in profile.skills.items()})
            print('   prefs=', {t: round(v, 3) for t, v in profile.topic_preferences.items()})
    assert profiles['u_empty'].missing_flags


def grid_only_config(tmp_path, **extra):
    data = dict(schema_version='0.1', candidate_grid=dict(quantile=[0.5]), pending_user_approval=['quantile_method'])
    data.update(extra)
    path = tmp_path / 'bad.yaml'
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    return path


def bad_estimator(tmp_path, **changes):
    estimator = {**FIXTURE, **changes}
    estimator = {k: v for k, v in estimator.items() if v is not ...}
    path = tmp_path / 'bad.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', estimator=estimator)), encoding='utf-8')
    return path


@pytest.mark.parametrize('make_config', [
    lambda t: grid_only_config(t),                                          # no resolved estimator block
    lambda t: grid_only_config(t, mystery=1, estimator=dict(FIXTURE)),      # unknown top-level key
    lambda t: bad_estimator(t, surprise=1),                                 # unknown estimator key
    lambda t: bad_estimator(t, quantile_method='not-a-numpy-method'),
    lambda t: bad_estimator(t, quantile_method=...),                        # required key missing
    lambda t: bad_estimator(t, skill_smoothing_strength=...),
    lambda t: bad_estimator(t, tag_min_evidence=...),
    lambda t: bad_estimator(t, quantile=1.0),
    lambda t: bad_estimator(t, window='6_months'),
    lambda t: bad_estimator(t, min_evidence=0),
    lambda t: bad_estimator(t, min_evidence=True),
    lambda t: bad_estimator(t, skill_smoothing_strength=-1),
    lambda t: bad_estimator(t, skill_smoothing_strength=float('inf')),
    lambda t: bad_estimator(t, tag_min_evidence=float('nan')),
    lambda t: bad_estimator(t, tag_min_evidence=-0.5),
    lambda t: bad_estimator(t, estimator_version=' '),
])
def test_invalid_estimator_config_fails_closed(case, tmp_path, make_config):
    from pers.profiles import build_profile
    user, _, make, *_ = case
    _, view, _ = make()
    with pytest.raises(ValueError):
        build_profile(view, user, make_config(tmp_path))


def test_checked_in_config_declares_grid_and_is_not_runnable(case, project_root):
    from pers.profiles import build_profile
    path = project_root / 'configs' / 'templates' / 'profiles.yaml'
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    assert 'estimator' not in config
    assert config['candidate_grid'] == dict(quantile=[0.5, 0.7, 0.8, 0.9], window=['all', '12_months'],
                                            min_evidence=[5, 10])
    assert config['pending_user_approval'] == ['quantile_method', 'skill_smoothing_strength', 'tag_min_evidence',
                                                  'challenge_band']
    assert b'\r\n' in path.read_bytes()
    user, _, make, *_ = case
    _, view, _ = make()
    with pytest.raises(ValueError, match='estimator'):
        build_profile(view, user, path)


def test_user_profile_contract_is_validated():
    from pers.core.contracts import TagSkill, UserProfile
    base = dict(user_id='u', cutoff=datetime(2025, 1, 1, tzinfo=timezone.utc), global_proficiency=1200.0,
                skills={'dp': TagSkill(1200.0, 2.0, True)}, topic_preferences={'dp': 1.0},
                evidence_counts={'accepted_problems': 2}, missing_flags=frozenset(),
                estimator_version='fixture-estimator', estimator_params={'quantile': 0.5},
                source={'view_id': 'v', 'snapshot_id': 's'})
    assert UserProfile(**base).skills['dp'].sufficient
    for change in (dict(cutoff=datetime(2025, 1, 1)),                          # naive timestamp
                   dict(topic_preferences={'dp': 0.4}),                        # does not sum to 1
                   dict(global_proficiency=None),                              # skills need a global value
                   dict(global_proficiency=float('nan')),
                   dict(evidence_counts={'accepted_problems': -1}),
                   dict(source={'view_id': 'v'}),
                   dict(estimator_version='')):
        with pytest.raises(ValueError):
            UserProfile(**{**base, **change})


# ---- P07b: evaluator metrics (synthetic data only; band values are FIXTURE values, not approved parameters) ----

CUTOFF = datetime(2025, 1, 1, tzinfo=timezone.utc)
WINDOW_END = datetime(2025, 3, 1, tzinfo=timezone.utc)


def band_config(tmp_path, **band):
    """FIXTURE band: delta_low=-100, delta_high=200 are chosen for hand-computable gaps, never approved."""
    path = tmp_path / 'band-fixture.yaml'
    block = dict(delta_low=-100, delta_high=200)
    block.update(band)
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', challenge_band=block)), encoding='utf-8')
    return path


def make_profile(user_id, global_proficiency=1000.0, skills=None):
    from pers.core.contracts import TagSkill, UserProfile
    skills = {tag: TagSkill(*spec) for tag, spec in (skills or {}).items()}
    return UserProfile(user_id, CUTOFF, global_proficiency, skills, {}, {}, frozenset(), 'fixture-estimator', {},
                       {'view_id': 'v', 'snapshot_id': 's'})


def item(problem_id, rating=1000, tags=('dp',), score=None):
    from pers.core.contracts import RankedItem
    return RankedItem(problem_id, score, 'fixture-scorer', rating, tuple(tags))


def ranked(user_id, items, candidate_set_id='c'):
    from pers.core.contracts import RankedList
    return RankedList(user_id, candidate_set_id, tuple(items))


def labelled(user_id, positives=(), candidate_set_id='c'):
    from pers.core.contracts import LabelSet
    return LabelSet(f'l-{user_id}', candidate_set_id, user_id, CUTOFF, WINDOW_END, tuple(positives), (), {})


def run_evaluate(tmp_path, rankings, labels, profiles, **band):
    from pers.evaluation.metrics import evaluate
    return evaluate(rankings, labels, profiles, band_config(tmp_path, **band))


def test_ranking_metrics_match_hand_calculation(tmp_path):
    rankings = [ranked('u1', [item('x'), item('p')]), ranked('u2', [item('x')])]
    labels = [labelled('u1', ['p']), labelled('u2')]
    profiles = {'u1': make_profile('u1'), 'u2': make_profile('u2')}
    report = run_evaluate(tmp_path, rankings, labels, profiles)
    by_user = {record.user_id: record for record in report.users}
    assert by_user['u1'].recall == pytest.approx(1.0)
    assert by_user['u1'].ndcg == pytest.approx(1 / math.log2(3))
    assert by_user['u2'].recall is None and by_user['u2'].ndcg is None
    assert report.k == 10
    assert report.macro_recall == pytest.approx(1.0)
    assert report.macro_ndcg == pytest.approx(1 / math.log2(3))
    assert report.ranking_users == 1 and report.users_without_labels == 1 and report.users_evaluated == 2
    assert by_user['u1'].precision == pytest.approx(.1)  # fixed 10, not returned length 2
    assert by_user['u2'].precision is None
    assert report.macro_precision == pytest.approx(.1)
    assert by_user['u1'].hit==1 and by_user['u1'].reciprocal_rank==.5
    assert by_user['u2'].hit is by_user['u2'].reciprocal_rank is None
    assert report.macro_hit_rate==1 and report.macro_mrr==.5


def test_ndcg_with_multiple_positives_and_recall_denominator(tmp_path):
    rankings = [ranked('u1', [item('x'), item('a'), item('y'), item('b'), item('z')])]
    labels = [labelled('u1', ['a', 'b', 'c'])]  # c is never ranked
    report = run_evaluate(tmp_path, rankings, labels, {'u1': make_profile('u1')})
    dcg = 1 / math.log2(3) + 1 / math.log2(5)
    idcg = 1 + 1 / math.log2(3) + 1 / math.log2(4)
    assert report.users[0].recall == pytest.approx(2 / 3)
    assert report.users[0].ndcg == pytest.approx(dcg / idcg)
    assert report.users[0].precision == pytest.approx(.2)


def test_recall_denominator_is_all_positives_even_above_ten(tmp_path):
    positives = [f'p{i}' for i in range(12)]
    rankings = [ranked('u1', [item(p) for p in positives])]
    report = run_evaluate(tmp_path, rankings, [labelled('u1', positives)], {'u1': make_profile('u1')})
    assert report.users[0].recall == pytest.approx(10 / 12)
    assert report.users[0].ndcg == pytest.approx(1.0)  # ideal list is capped at 10 hits
    assert report.macro_precision == pytest.approx(1.0)


def test_sensitivity_labels_do_not_count_as_positives(tmp_path):
    from pers.core.contracts import LabelSet
    only_sensitivity = LabelSet('l', 'c', 'u1', CUTOFF, WINDOW_END, ('p', 'q'), ('q',), {})
    report = run_evaluate(tmp_path, [ranked('u1', [item('q')])],
                          [only_sensitivity], {'u1': make_profile('u1')})
    assert report.users[0].recall == pytest.approx(0.5)  # 1 hit of 2 positives; sensitivity set is not used


def test_items_beyond_top_ten_are_ignored(tmp_path):
    items = [item(f'i{n}') for n in range(10)] + [item('p', rating=None), item('q', rating=5000)]
    report = run_evaluate(tmp_path, [ranked('u1', items)], [labelled('u1', ['p', 'q'])],
                          {'u1': make_profile('u1')})
    record = report.users[0]
    assert record.recall == 0.0 and record.ndcg == 0.0  # positives sit at ranks 11-12
    assert record.precision == 0
    assert record.hit==0 and record.reciprocal_rank==0
    assert record.list_length == 10 and len(record.item_gaps) == 10
    assert record.valid_items == 10 and record.missing_items == 0
    assert report.total_items == 10 and report.short_lists == 0


def test_gap_preserves_sign_and_band_ratio_uses_valid_items(tmp_path):
    skills = {'dp': (1100.0, 3.0, True)}
    items = [item('a', 1000),             # gap -100: inside, lower end inclusive
             item('b', 1300),             # gap +200: inside, upper end inclusive
             item('c', 1500),             # gap +400: outside
             item('d', 900),              # gap -200: outside
             item('e', None),             # no rating: invalid, counted missing
             item('f', 1100, ('other',))]  # unknown tag -> global 1000, uncertain; gap +100, inside
    rankings = [ranked('u1', items), ranked('u2', [item('g', 1500), item('h', None)])]
    labels = [labelled('u1', ['a']), labelled('u2')]
    profiles = {'u1': make_profile('u1', 1000.0, skills), 'u2': make_profile('u2', None)}
    report = run_evaluate(tmp_path, rankings, labels, profiles)
    first, second = report.users
    assert [g for _, g in first.item_gaps] == pytest.approx([-100.0, 200.0, 400.0, -200.0, None, 100.0])
    assert [p for p, _ in first.item_gaps] == ['a', 'b', 'c', 'd', 'e', 'f']
    assert (first.list_length, first.valid_items, first.missing_items, first.uncertain_items) == (6, 5, 1, 1)
    assert first.band_ratio == pytest.approx(3 / 5)
    # u2: unknown proficiency makes every item invalid -> N/A (None), not 0, and not in the macro denominator
    assert [g for _, g in second.item_gaps] == [None, None]
    assert (second.valid_items, second.missing_items, second.band_ratio) == (0, 2, None)
    assert report.macro_band_ratio == pytest.approx(3 / 5) and report.band_ratio_users == 1
    assert report.users_with_na_ratio == 1 and report.users_evaluated == 2
    assert (report.total_items, report.valid_items, report.missing_items, report.uncertain_items) == (8, 5, 3, 1)
    assert report.short_lists == 2  # neither list is padded to 10
    assert (report.challenge_band_low, report.challenge_band_high) == (-100, 200)


def test_gap_reports_mean_and_quantiles(tmp_path):
    rankings = [ranked('u1', [item('a', 700), item('b', 1300)])]
    report = run_evaluate(tmp_path, rankings, [labelled('u1')], {'u1': make_profile('u1')})
    assert report.gap_mean == pytest.approx(0.0)  # the mean cancels ...
    assert set(report.gap_quantiles) == {0.1, 0.25, 0.5, 0.75, 0.9}
    assert report.gap_quantiles[0.1] == pytest.approx(-240.0)  # ... the quantiles do not
    assert report.gap_quantiles[0.5] == pytest.approx(0.0)
    assert report.gap_quantiles[0.9] == pytest.approx(240.0)


def test_empty_gap_sample_is_not_applicable(tmp_path):
    report = run_evaluate(tmp_path, [ranked('u1', [item('a', None)])], [labelled('u1', ['a'])],
                          {'u1': make_profile('u1')})
    assert report.gap_mean is None and report.gap_quantiles is None and report.macro_band_ratio is None
    assert report.macro_recall == pytest.approx(1.0)
    empty = run_evaluate(tmp_path, [], [], {})
    assert empty.users_evaluated == 0 and empty.macro_recall is None and empty.macro_ndcg is None
    assert empty.macro_precision is None
    assert empty.macro_hit_rate is empty.macro_mrr is None


def test_empty_recommendation_with_positive_labels_has_zero_precision(tmp_path):
    report=run_evaluate(tmp_path,[ranked('u',[])],[labelled('u',['p'])],{'u':make_profile('u')})
    assert report.users[0].precision==report.macro_precision==0


def test_precision_contract_preserves_legacy_records_and_rejects_invalid_values(tmp_path):
    from dataclasses import replace
    from pers.core.contracts import UserEvaluation, EvaluationReport
    report=run_evaluate(tmp_path,[ranked('u',[item('p')])],[labelled('u',['p'])],{'u':make_profile('u')})
    user=report.users[0]
    legacy_user=UserEvaluation(*[getattr(user,k) for k in user.__dataclass_fields__ if k not in ('precision','hit','reciprocal_rank')])
    legacy_report=EvaluationReport(**{k:getattr(report,k) for k in report.__dataclass_fields__ if k not in ('macro_precision','macro_hit_rate','macro_mrr')})
    assert legacy_user.precision is None and legacy_report.macro_precision is None
    assert legacy_user.hit is legacy_user.reciprocal_rank is None
    assert legacy_report.macro_hit_rate is legacy_report.macro_mrr is None
    for value in [-.1,.2,float('nan'),True]:
        with pytest.raises(ValueError):replace(user,precision=value)
    with pytest.raises(ValueError):replace(report,macro_precision=1.1)


def test_first_hit_contract_rejects_inconsistent_or_out_of_top10_values(tmp_path):
    from dataclasses import replace
    report=run_evaluate(tmp_path,[ranked('u',[item('p')])],[labelled('u',['p'])],{'u':make_profile('u')})
    user=report.users[0]
    for fields in (dict(hit=True),dict(hit=0),dict(reciprocal_rank=.5),dict(reciprocal_rank=float('nan')),
                   dict(hit=None),dict(reciprocal_rank=0),dict(reciprocal_rank=1/11)):
        with pytest.raises(ValueError):replace(user,**fields)
    for fields in (dict(macro_hit_rate=1.1),dict(macro_mrr=-.1),dict(macro_mrr=float('inf')),
                   dict(macro_hit_rate=.5,macro_mrr=.9)):
        with pytest.raises(ValueError):replace(report,**fields)


def test_first_hit_outside_top10_does_not_count(tmp_path):
    report=run_evaluate(tmp_path,[ranked('u',[item(str(i)) for i in range(11)])],
                        [labelled('u',['10'])],{'u':make_profile('u')})
    assert report.macro_hit_rate==report.macro_mrr==0


def test_sample_report_output(tmp_path, capsys):
    """Prints a fixture report (pytest -s): formulas, evidence coverage, missing counts, macro denominators."""
    rankings = [ranked('u1', [item('x', 1500), item('p', 1000), item('q', None)]), ranked('u2', [item('r', 1400)]),
                ranked('u3', [item('s', 900)])]
    labels = [labelled('u1', ['p', 'z']), labelled('u2'), labelled('u3', ['s'])]
    profiles = {'u1': make_profile('u1'), 'u2': make_profile('u2'), 'u3': make_profile('u3', None)}
    report = run_evaluate(tmp_path, rankings, labels, profiles)
    with capsys.disabled():
        print('\nFIXTURE sample EvaluationReport (synthetic data; band -100..200 is a fixture value)')
        print('k=', report.k, 'band=', (report.challenge_band_low, report.challenge_band_high))
        for record in report.users:
            print(record.user_id, 'len=', record.list_length, 'recall=', record.recall, 'ndcg=', record.ndcg,
                  'ratio=', record.band_ratio, 'valid/missing/uncertain=',
                  (record.valid_items, record.missing_items, record.uncertain_items), 'gaps=', record.item_gaps)
        print('macro recall/ndcg=', report.macro_recall, report.macro_ndcg, 'over', report.ranking_users, 'users;',
              'without labels=', report.users_without_labels)
        print('macro band ratio=', report.macro_band_ratio, 'over', report.band_ratio_users, 'users; N/A=',
              report.users_with_na_ratio)
        print('gap mean=', report.gap_mean, 'quantiles=', dict(report.gap_quantiles))
        print('items total/valid/missing/uncertain=', (report.total_items, report.valid_items, report.missing_items,
                                                       report.uncertain_items), 'short lists=', report.short_lists)
    assert report.users_evaluated == 3


def fail_closed_inputs():
    rankings = [ranked('u1', [item('a')]), ranked('u2', [item('b')])]
    labels = [labelled('u1', ['a']), labelled('u2', ['b'])]
    return rankings, labels, {'u1': make_profile('u1'), 'u2': make_profile('u2')}


def test_evaluate_fail_closed_on_inconsistent_inputs(tmp_path):
    rankings, labels, profiles = fail_closed_inputs()
    assert run_evaluate(tmp_path, rankings, labels, profiles).users_evaluated == 2
    cases = {
        'duplicate ranking user': (rankings + [rankings[0]], labels, profiles),
        'duplicate label user': (rankings, labels + [labels[0]], profiles),
        'ranking without labels': (rankings, labels[:1], profiles),
        'labels without ranking': (rankings[:1], labels, profiles),
        'candidate set mismatch': (rankings, [labels[0], labelled('u2', ['b'], candidate_set_id='other')], profiles),
        'missing reference profile': (rankings, labels, {'u1': profiles['u1']}),
    }
    for name, (r, l, p) in cases.items():
        with pytest.raises(ValueError):
            run_evaluate(tmp_path, r, l, p)
        assert name


@pytest.mark.parametrize('band', [dict(delta_low=300, delta_high=200), dict(delta_low=float('nan')),
                                  dict(delta_high=float('inf')), dict(delta_low=True), dict(delta_low='1')])
def test_evaluate_rejects_invalid_band_values(tmp_path, band):
    rankings, labels, profiles = fail_closed_inputs()
    with pytest.raises(ValueError, match='challenge_band'):
        run_evaluate(tmp_path, rankings, labels, profiles, **band)


@pytest.mark.parametrize('config', [
    dict(schema_version='0.1'),                                                              # band missing
    dict(schema_version='0.2', challenge_band=dict(delta_low=-1, delta_high=1)),             # wrong schema
    dict(schema_version='0.1', challenge_band=dict(delta_low=-1)),                            # missing key
    dict(schema_version='0.1', challenge_band=dict(delta_low=-1, delta_high=1, extra=2)),     # unknown key
    dict(schema_version='0.1', challenge_band=[-1, 1]),                                       # wrong type
])
def test_evaluate_rejects_bad_config(tmp_path, config):
    from pers.evaluation.metrics import evaluate
    path = tmp_path / 'bad.yaml'
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    rankings, labels, profiles = fail_closed_inputs()
    with pytest.raises(ValueError):
        evaluate(rankings, labels, profiles, path)


def test_checked_in_config_has_no_resolved_band(project_root):
    from pers.evaluation.metrics import evaluate
    path = project_root / 'configs' / 'templates' / 'profiles.yaml'
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    assert 'challenge_band' not in config and 'challenge_band' in config['pending_user_approval']
    rankings, labels, profiles = fail_closed_inputs()
    with pytest.raises(ValueError, match='challenge_band'):
        evaluate(rankings, labels, profiles, path)


def test_profile_loader_allows_challenge_band_key_but_no_other_unknown_key(case, tmp_path):
    from pers.profiles import build_profile
    user, _, make, *_ = case
    _, view, _ = make()
    base = dict(schema_version='0.1', estimator=dict(FIXTURE))
    path = tmp_path / 'with-band.yaml'
    path.write_text(yaml.safe_dump({**base, 'challenge_band': dict(delta_low=-100, delta_high=200)}), encoding='utf-8')
    assert build_profile(view, user, path).user_id == user
    path.write_text(yaml.safe_dump({**base, 'challenge_band': dict(delta_low=-100, delta_high=200), 'mystery': 1}),
                    encoding='utf-8')
    with pytest.raises(ValueError, match='fields'):
        build_profile(view, user, path)


def test_ranked_contracts_are_validated():
    from pers.core.contracts import RankedItem, RankedList
    assert RankedItem('p', None, 'src', None, ['a', 'b']).tags == ('a', 'b')
    for kwargs in (dict(problem_id=' '), dict(score_source=''), dict(score=float('nan')), dict(score=True),
                   dict(rating=True), dict(rating=1200.5), dict(tags=['dp', ''])):
        base = dict(problem_id='p', score=0.5, score_source='src', rating=1200, tags=('dp',))
        with pytest.raises(ValueError):
            RankedItem(**{**base, **kwargs})
    with pytest.raises(ValueError):
        RankedList('u', 'c', (item('a'), item('a')))  # duplicate problem
    with pytest.raises(ValueError):
        RankedList('', 'c', ())
    assert RankedList('u', 'c', [item('a'), item('b')]).items[0].problem_id == 'a'
