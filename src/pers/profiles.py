"""Cutoff-only user profiles (Architecture 9.1). Inputs: AsOfDataset views and an estimator config.

Never reads labels, rating history or current metadata; unknown values stay None/empty, never 0.
"""
from collections import defaultdict
import math
from pathlib import Path

import duckdb
import numpy as np
import yaml

from pers.core.contracts import AsOfDataset, TagSkill, UserProfile, require_text
from pers.recommendation.candidates import _read_view

# challenge_band is read only by the evaluator; the profile builder ignores it.
_TOP_LEVEL = {'schema_version', 'estimator', 'candidate_grid', 'pending_user_approval', 'challenge_band'}
_ESTIMATOR_KEYS = {'estimator_version', 'quantile', 'window', 'min_evidence', 'quantile_method',
                   'skill_smoothing_strength', 'tag_min_evidence'}


def _number(value, name, ok):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not ok(value):
        raise ValueError(f'invalid estimator {name}')
    return value


def _load_estimator(config_path: Path) -> dict:
    config = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    if not isinstance(config, dict) or config.get('schema_version') != '0.1' or set(config) - _TOP_LEVEL:
        raise ValueError('invalid profile config fields')
    estimator = config.get('estimator')
    if estimator is None:
        raise ValueError('profile config has no resolved estimator block (parameters pending approval)')
    if not isinstance(estimator, dict) or set(estimator) != _ESTIMATOR_KEYS:
        raise ValueError('invalid estimator fields')
    require_text(estimator['estimator_version'], 'estimator_version')
    _number(estimator['quantile'], 'quantile', lambda v: 0 < v < 1)
    if estimator['window'] not in ('all', '12_months'):
        raise ValueError('invalid estimator window')
    if type(estimator['min_evidence']) is not int or estimator['min_evidence'] < 1:
        raise ValueError('invalid estimator min_evidence')
    _number(estimator['skill_smoothing_strength'], 'skill_smoothing_strength', lambda v: v >= 0)
    _number(estimator['tag_min_evidence'], 'tag_min_evidence', lambda v: v >= 0)
    try:
        np.quantile([0.0, 1.0], 0.5, method=estimator['quantile_method'])
    except (ValueError, TypeError) as error:
        raise ValueError('invalid estimator quantile_method') from error
    return estimator


def _window_start(cutoff, window):
    # Calendar year back from cutoff; a Feb-29 cutoff has no same-day start and fails closed.
    return '-infinity' if window == 'all' else cutoff.replace(year=cutoff.year - 1).isoformat()


def _tags(problem):
    return list(dict.fromkeys((problem or {}).get('tags') or ()))


def build_profiles(as_of: AsOfDataset, user_ids, config_path: Path) -> dict[str, UserProfile]:
    """One events scan for all users; only train-eligible, non-SKIPPED events at/before the as-of cutoff."""
    estimator = _load_estimator(config_path)
    users = list(dict.fromkeys(user_ids))
    for user_id in users:
        require_text(user_id, 'user_id')
    catalog = {row['problem_id']: row for row in _read_view(as_of, include_events=False)['problems']}
    seen = defaultdict(lambda: ([], [], []))  # per user: interacted, accepted, first accepted in window
    with duckdb.connect() as db:
        rows = db.execute(
            "SELECT user_id, problem_id, bool_or(verdict = 'OK'), min(event_time) FILTER (WHERE verdict = 'OK') >= ?::TIMESTAMPTZ "
            "FROM read_parquet(?) WHERE train_activity_eligible AND verdict IS DISTINCT FROM 'SKIPPED' "
            "AND user_id IN (SELECT unnest(?::VARCHAR[])) GROUP BY user_id, problem_id",
            [_window_start(as_of.cutoff, estimator['window']), str(as_of.views['events']), users]).fetchall()
    for user_id, problem_id, accepted, in_window in rows:
        interacted, ever, windowed = seen[user_id]
        interacted.append(problem_id)
        if accepted:
            ever.append(problem_id)
        if in_window:
            windowed.append(problem_id)
    return {user_id: _profile(as_of, user_id, estimator, catalog, *seen[user_id])
            for user_id in users}


def build_profile(as_of: AsOfDataset, user_id: str, config_path: Path) -> UserProfile:
    return build_profiles(as_of, [user_id], config_path)[user_id]


def _profile(as_of, user_id, estimator, catalog, interacted, accepted, in_window):
    rated = {p: catalog[p]['rating'] for p in in_window if p in catalog and catalog[p]['rating'] is not None}
    flags = set()
    global_proficiency = None
    skills = {}
    if len(rated) >= estimator['min_evidence']:
        global_proficiency = float(np.quantile(sorted(rated.values()), estimator['quantile'],
                                               method=estimator['quantile_method']))
        weight, total = defaultdict(float), defaultdict(float)
        for problem_id, rating in sorted(rated.items()):
            tags = _tags(catalog[problem_id])
            for tag in tags:
                weight[tag] += 1 / len(tags)
                total[tag] += rating / len(tags)
        k = estimator['skill_smoothing_strength']
        skills = {tag: TagSkill(float((total[tag] + k * global_proficiency) / (weight[tag] + k)), float(weight[tag]),
                                bool(weight[tag] >= estimator['tag_min_evidence'])) for tag in weight}
    else:
        flags.add('no_global_proficiency')
    mass = defaultdict(float)
    for problem_id in sorted(interacted):
        tags = _tags(catalog.get(problem_id))
        for tag in tags:
            mass[tag] += 1 / len(tags)
    preferences = {tag: value / sum(mass.values()) for tag, value in mass.items()}
    if not preferences:
        flags.add('no_topic_preferences')
    # accepted_problems spans all pre-cutoff history; accepted_with_rating/accepted_missing_rating are over the
    # in-window set, which holds problems whose FIRST Accepted event is inside the window.
    counts = dict(accepted_problems=len(accepted), accepted_in_window=len(in_window),
                  accepted_with_rating=len(rated), accepted_missing_rating=len(in_window) - len(rated),
                  interacted_problems=len(interacted),
                  tags_sufficient=sum(s.sufficient for s in skills.values()),
                  tags_insufficient=sum(not s.sufficient for s in skills.values()))
    params = {key: value for key, value in estimator.items() if key != 'estimator_version'}
    return UserProfile(user_id, as_of.cutoff, global_proficiency, skills, preferences, counts, frozenset(flags),
                       estimator['estimator_version'], params,
                       {'view_id': as_of.view_id, 'snapshot_id': as_of.snapshot_id})


def effective_proficiency(profile: UserProfile, tags) -> tuple[float | None, bool]:
    """Mean skill over a problem's tags; (value, uncertain). Insufficient/unknown tags use global, uncertain."""
    if profile.global_proficiency is None:
        return None, True
    values, uncertain = [], not tags
    for tag in dict.fromkeys(tags):
        skill = profile.skills.get(tag)
        if skill is not None and skill.sufficient:
            values.append(skill.value)
        else:
            values.append(profile.global_proficiency)
            uncertain = True
    return (float(np.mean(values)) if values else profile.global_proficiency), uncertain
