"""Exploratory Validation probe: does a user's own choice of problem difficulty persist over time?

A pseudo-cutoff one Validation window before the cutoff splits history. The user's gap (rating minus
Proficiency at the pseudo-cutoff) on later Practice first-AC problems is used to predict their median
Validation gap (rating minus Proficiency at the cutoff). Predictors are fitted on history only:
M0 one constant, M1 ability only, M2 the user's own median gap shrunk to M1. M2 is judged against
whichever of M0 and M1 has the lower error. No training, no Test.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re

import duckdb
import numpy as np
from scipy.stats import spearmanr
import yaml

from pers.core.contracts import utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys, _json, _path
from pers.profiles import _load_estimator, build_profiles
from pers.recommendation.candidates import _read_view, load_as_of

VALIDATION_END = datetime(2025, 7, 1, tzinfo=timezone.utc)
METHODS = ('M0_constant', 'M1_ability', 'M2_personal')


def pseudo_cutoff(cutoff, window_end):
    """The month start as far before the cutoff as the Validation window is long."""
    months = (window_end.year - cutoff.year) * 12 + window_end.month - cutoff.month
    if months < 1 or cutoff.day != 1 or window_end.day != 1:
        raise ValueError('window must be whole months')
    year, month = divmod(cutoff.year * 12 + cutoff.month - 1 - months, 12)
    return cutoff.replace(year=year, month=month + 1)


def proficiency(first_accepted, ratings, boundary, estimator):
    """Same quantile as the profile estimator, over distinct problems first accepted before the boundary."""
    values = sorted(ratings[pid] for pid, time in first_accepted.items()
                    if time < boundary and ratings.get(pid) is not None)
    if len(values) < estimator['min_evidence']:
        return None
    return float(np.quantile(values, estimator['quantile'], method=estimator['quantile_method']))


def history_problems(accepted_rows, start, cutoff, ratings, contest_starts):
    """Label-like history: first Accepted over all activities is personal Practice inside [start, cutoff).

    Problems whose contest began at or after start are dropped, as Validation labels hold no new problems.
    """
    by_problem = defaultdict(list)
    for row in accepted_rows:
        by_problem[row['problem_id']].append(row)
    found = []
    for pid, rows in sorted(by_problem.items()):
        first_time = min(row['time'] for row in rows)
        if not (start <= first_time < cutoff and ratings.get(pid) is not None
                and pid in contest_starts and contest_starts[pid] < start):
            continue
        if all(row['participant_type'] == 'PRACTICE' and row['is_team'] is False and row['ghost'] is not True
               and row['attribution_verified'] for row in rows if row['time'] == first_time):
            found.append(pid)
    return found


def target_gap(problem_ids, ratings, ability, minimum):
    values = [ratings[pid] - ability for pid in problem_ids if ratings.get(pid) is not None]
    return float(np.median(values)) if len(values) >= minimum else None


def predict(records, *, shrinkage):
    """records: user -> history_gap, n, ability_then, ability_now. Only history enters the fits."""
    users = sorted(records)
    gaps = np.array([records[u]['history_gap'] for u in users], dtype=float)
    then = np.array([records[u]['ability_then'] for u in users], dtype=float)
    now = np.array([records[u]['ability_now'] for u in users], dtype=float)
    counts = np.array([records[u]['n'] for u in users], dtype=float)
    centre = then.mean()
    design = np.column_stack([np.ones(len(users)), then - centre])
    intercept, slope = np.linalg.lstsq(design, gaps, rcond=None)[0]
    constant = float(np.median(gaps))
    by_ability = intercept + slope * (now - centre)
    personal = (counts * gaps + shrinkage * by_ability) / (counts + shrinkage)
    return {user: dict(history_gap=float(gaps[i]), M0_constant=constant, M1_ability=float(by_ability[i]),
                       M2_personal=float(personal[i])) for i, user in enumerate(users)}


def evaluate(predictions, truth, *, threshold, samples, seed):
    users = sorted(set(predictions) & set(truth))
    if len(users) < 2:
        raise ValueError('at least two eligible users required')
    target = np.array([truth[u] for u in users], dtype=float)
    errors = {name: np.abs(np.array([predictions[u][name] for u in users]) - target) for name in METHODS}
    baseline = min(('M0_constant', 'M1_ability'), key=lambda name: errors[name].mean())
    difference = errors[baseline] - errors['M2_personal']
    draws = np.random.default_rng(seed).integers(0, len(users), size=(samples, len(users)))
    low, high = np.quantile(difference[draws].mean(axis=1), [0.025, 0.975])
    mae = {name: float(values.mean()) for name, values in errors.items()}
    relative = float(difference.mean() / mae[baseline]) if mae[baseline] else 0.0
    history = np.array([predictions[u]['history_gap'] for u in users])
    correlation = None
    if len(users) > 2 and np.ptp(history) and np.ptp(target):
        correlation = float(spearmanr(history, target).statistic)
    levels = [0.1, 0.25, 0.5, 0.75, 0.9]

    def spread(values):
        return {str(q): float(v) for q, v in zip(levels, np.quantile(values, levels))}
    return dict(users=len(users), mae=mae, baseline=baseline, baseline_minus_m2=float(difference.mean()),
                baseline_minus_m2_ci95=[float(low), float(high)], relative_improvement=relative,
                spearman_history_future=correlation, history_gap_quantiles=spread(history),
                future_gap_quantiles=spread(target), go=bool(relative >= threshold and low > 0))


def _accepted_rows(events, users):
    with duckdb.connect() as db:
        cursor = db.execute(
            "SELECT user_id, problem_id, epoch_ms(event_time), participant_type, is_team, ghost, "
            "attribution_verified, train_activity_eligible FROM read_parquet(?) "
            "WHERE verdict = 'OK' AND problem_id IS NOT NULL AND event_time IS NOT NULL "
            "AND user_id IN (SELECT unnest(?::VARCHAR[]))", [str(events), users])
        rows = defaultdict(list)
        for uid, pid, millis, kind, team, ghost, verified, train in cursor.fetchall():
            rows[uid].append(dict(problem_id=pid, time=datetime.fromtimestamp(millis / 1000, timezone.utc),
                                  participant_type=kind, is_team=team, ghost=ghost,
                                  attribution_verified=verified, train=train))
    return rows


def _labels(folder, manifest, user, cutoff):
    name = f'solved/{user}.json.gz'
    path = folder / name
    if _digest(path) != manifest['outputs'][name]:
        raise ValueError('published label checksum mismatch')
    body = json.loads(gzip.decompress(path.read_bytes()))
    if (body['user_id'] != user or utc_datetime(body['cutoff'], 'cutoff') != cutoff
            or utc_datetime(body['window_end'], 'window_end') != VALIDATION_END):
        raise ValueError('published label does not match the Validation view')
    return body['problem_ids']


def run_probe(config_path):
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'label_config', 'cohort',
                       'published_preparation', 'profiles_config', 'earlier_cohort', 'min_problems',
                       'shrinkage', 'go_relative_improvement', 'bootstrap_samples', 'seed'),
                'challenge preference probe config')
    if data['schema_version'] != '0.1' or not isinstance(data['run_id'], str) \
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
        raise ValueError('invalid challenge preference probe config')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('probe output escapes workspace or already exists')
    names = ('label_config', 'cohort', 'published_preparation', 'profiles_config')
    refs = {name: _reference(root, data[name], name) for name in names}
    if data['earlier_cohort'] is not None:
        refs['earlier_cohort'] = _reference(root, data['earlier_cohort'], 'earlier_cohort')
    pins = {path: _digest(path), **{p: sha for p, sha in refs.values()}}
    sources = {p: _digest(p) for p in source_files()}
    started = datetime.now(timezone.utc).isoformat()
    environment = _environment(root)

    label_config = yaml.safe_load(refs['label_config'][0].read_text(encoding='utf-8'))
    if utc_datetime(label_config['window_end'], 'window_end') != VALIDATION_END:
        raise ValueError('probe is Validation only; window must end 2025-07-01')
    view_path = _path(root, label_config['as_of_manifest'])
    pins[view_path] = _digest(view_path)
    view = load_as_of(view_path, include_events=False)
    start = pseudo_cutoff(view.cutoff, VALIDATION_END)
    estimator = _load_estimator(refs['profiles_config'][0])
    if estimator['window'] != 'all':
        raise ValueError('probe supports the all-history estimator only')
    cohort = json.loads(refs['cohort'][0].read_text(encoding='utf-8'))['user_ids']

    tables = _read_view(view, include_events=False)
    ratings = {row['problem_id']: row['rating'] for row in tables['problems']}
    starts_by_contest = {row['contest_id']: utc_datetime(row['start_time'], 'start_time')
                         for row in tables['contests'] if row['start_time'] is not None}
    contest_starts = {row['problem_id']: starts_by_contest[row['contest_id']]
                      for row in tables['problems'] if row['contest_id'] in starts_by_contest}

    print(f'Reading history before {view.cutoff.date()}; pseudo-cutoff {start.date()}.', flush=True)
    accepted = _accepted_rows(view.views['events'], cohort)
    profiles = build_profiles(view, cohort, refs['profiles_config'][0])
    records = {}
    for user in cohort:
        first = {}
        for row in accepted.get(user, ()):
            if row['train'] and (row['problem_id'] not in first or row['time'] < first[row['problem_id']]):
                first[row['problem_id']] = row['time']
        now = proficiency(first, ratings, view.cutoff, estimator)
        if now != profiles[user].global_proficiency:
            raise ValueError('proficiency differs from the pinned profile estimator')
        then = proficiency(first, ratings, start, estimator)
        history = history_problems(accepted.get(user, []), start, view.cutoff, ratings, contest_starts)
        gap = None if then is None else target_gap(history, ratings, then, data['min_problems'])
        if now is not None and gap is not None:
            records[user] = dict(history_gap=gap, n=len(history), ability_then=then, ability_now=now)
    predictions = predict(records, shrinkage=data['shrinkage'])
    print(f'{len(predictions)}/{len(cohort)} users have enough history; reading Validation labels.', flush=True)

    # Predictions are fixed before any label is opened.
    manifest_path = refs['published_preparation'][0]
    published = json.loads(manifest_path.read_text(encoding='utf-8'))
    summary_path = manifest_path.parent / 'summary.json'
    if _digest(summary_path) != published['outputs']['summary.json']:
        raise ValueError('published summary checksum mismatch')
    published_summary = json.loads(summary_path.read_text(encoding='utf-8'))
    truth, labelled, positives = {}, set(), 0
    for index, user in enumerate(cohort, 1):
        labels = _labels(manifest_path.parent, published, user, view.cutoff)
        positives += len(labels)
        if labels:
            labelled.add(user)
        if user in predictions:
            gap = target_gap(labels, ratings, records[user]['ability_now'], data['min_problems'])
            if gap is not None:
                truth[user] = gap
        if index % 1000 == 0 or index == len(cohort):
            print(f'Read labels {index}/{len(cohort)}.', flush=True)
    if positives != published_summary['solved']['positive_pairs']:
        raise ValueError('label total differs from the published preparation')

    options = dict(threshold=data['go_relative_improvement'], samples=data['bootstrap_samples'],
                   seed=data['seed'])
    groups = {'all': evaluate(predictions, truth, **options)}
    if data['earlier_cohort'] is not None:
        earlier = set(json.loads(refs['earlier_cohort'][0].read_text(encoding='utf-8'))['user_ids'])
        if not earlier <= set(cohort):
            raise ValueError('earlier cohort is not contained in this cohort')
        groups['not_in_earlier_cohort'] = evaluate(
            predictions, {u: g for u, g in truth.items() if u not in earlier}, **options)
    if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
        raise ValueError('probe input/source checksum mismatch')

    summary = dict(cohort_users=len(cohort), users_with_labels=len(labelled),
        users_with_enough_history=len(predictions), eligible_users=len(truth),
        cutoff=view.cutoff.isoformat(), pseudo_cutoff=start.isoformat(), window_end=VALIDATION_END.isoformat(),
        min_problems=data['min_problems'], shrinkage=data['shrinkage'],
        go_rule=f"MAE of M2 at least {data['go_relative_improvement']:.0%} below the better of M0/M1 and 95% CI above 0",
        groups=groups, test_labels_loaded=False)
    output.mkdir(parents=True)
    (output / 'summary.json').write_bytes((_json(summary) + '\n').encode('utf-8'))
    per_user = [dict(user_id=u, **predictions[u], future_gap=truth[u]) for u in sorted(truth)]
    (output / 'per_user.json').write_bytes((_json(per_user) + '\n').encode('utf-8'))
    lines = ['# Probe thói quen chọn độ khó theo user', '',
        'Validation only, thăm dò. Đo độ ổn định của độ khó user tự chọn; không đo hiệu quả học tập '
        'và không chứng minh xếp lại danh sách sẽ cải thiện gợi ý.', '',
        f"Cutoff {view.cutoff.date()}, mốc giả {start.date()}. Đủ điều kiện: {len(truth)}/{len(labelled)} "
        f"user có nhãn. Quy tắc GO: {summary['go_rule']}.", '',
        '| Nhóm | User | MAE M0 | MAE M1 | MAE M2 | Mốc − M2 (CI 95%) | Cải thiện | Spearman | GO |',
        '| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |']
    for name, result in groups.items():
        low, high = result['baseline_minus_m2_ci95']
        rho = result['spearman_history_future']
        lines.append(f"| {name} | {result['users']} | " + ' | '.join(f"{result['mae'][m]:.1f}" for m in METHODS)
            + f" | {result['baseline'][:2]}: {result['baseline_minus_m2']:.1f} [{low:.1f}; {high:.1f}] | {result['relative_improvement']:.1%} | "
            + ('N/A' if rho is None else f'{rho:.3f}') + f" | {'GO' if result['go'] else 'NO-GO'} |")
    (output / 'report.md').write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='challenge_preference_probe', status='complete',
        started_at=started, finished_at=datetime.now(timezone.utc).isoformat(), environment=environment,
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in sources.items()},
        outputs={name: _digest(output / name) for name in ('summary.json', 'per_user.json', 'report.md')},
        test_labels_loaded=False)
    (output / 'manifest.json').write_bytes((_json(record) + '\n').encode('utf-8'))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    print(json.dumps(run_probe(parser.parse_args().config), indent=2))


if __name__ == '__main__':
    main()
