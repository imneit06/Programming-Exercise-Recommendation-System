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
    path = project_root / 'configs' / 'profiles.yaml'
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    assert 'estimator' not in config
    assert config['candidate_grid'] == dict(quantile=[0.5, 0.7, 0.8, 0.9], window=['all', '12_months'],
                                            min_evidence=[5, 10])
    assert config['pending_user_approval'] == ['quantile_method', 'skill_smoothing_strength', 'tag_min_evidence']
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
