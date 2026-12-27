"""Stacked re-ranker on Temporal Validation (exploratory, extends beyond the locked models). No Test labels.

Weights are learned once on a pseudo-cutoff inside the train period: signals from history before it, targets are the
first-AC Practice problems between it and the real cutoff. The signals are then rebuilt at the real cutoff, every
variant is ranked, and only then are Validation labels opened. Baselines are the per-user rows of the pinned
time-aware fusion run (same protocol, seeds, candidates and labels).

Variants: full, one without each signal group, and bpr_only (sanity check against decay_180). `full+λ` adds λ times
the Difficulty score; λ is chosen on the pseudo window only. Problem ratings and tags at the pseudo-cutoff come from
the view of the real cutoff.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
from types import SimpleNamespace

import duckdb
import numpy as np
import yaml

from pers.core.contracts import utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files, source_root
from pers.data.datasets import _exact_keys, _json
from pers.experiments.analysis.recency_gate0 import metrics
from pers.experiments.analysis.time_bpr_validation import _family_means, _groups, _row, _summarise, _verified
from pers.experiments.execution import execute_validation
from pers.models.bpr import _load_config
from pers.models.hybrid import load_hybrid_config, top_indices
from pers.models.stacked import FEATURES, Signals, bpr_feature, entries, fit_weights, read_history
from pers.models.time_bpr import fit
from pers.profiles import _load_estimator, _profile, _window_start, build_profiles
from pers.recommendation.candidates import _candidate_catalog, _read_view, build_candidate_sets

K = 10
DIFFICULTY = FEATURES.index('difficulty')
BASELINES = ('decay_180', 'decay_180_difficulty')
VARIANTS = {'full': (), 'no_topics': ('topics', 'recent_topics'), 'no_recent_knn': ('recent_knn',),
            'no_retry': ('retry',), 'no_contest': ('contest',), 'no_difficulty': ('difficulty',)}


def pseudo_labels(events, users, start):
    """{user: problems} whose first Accepted over all activities is personal Practice at or after start."""
    with duckdb.connect() as db:
        rows = db.execute(
            "WITH ok AS (SELECT user_id, problem_id, event_time, coalesce(participant_type = 'PRACTICE' "
            "AND NOT is_team AND ghost IS NOT TRUE AND attribution_verified, false) AS personal "
            "FROM read_parquet(?) WHERE verdict = 'OK' AND problem_id IS NOT NULL "
            "AND user_id IN (SELECT unnest(?::VARCHAR[]))), "
            "earliest AS (SELECT user_id, problem_id, min(event_time) AS moment FROM ok "
            "GROUP BY user_id, problem_id) "
            "SELECT ok.user_id, ok.problem_id FROM ok JOIN earliest USING (user_id, problem_id) "
            "WHERE ok.event_time = earliest.moment AND earliest.moment >= ?::TIMESTAMPTZ "
            "GROUP BY ok.user_id, ok.problem_id HAVING bool_and(ok.personal)",
            [str(events), list(users), start.isoformat()]).fetchall()
    out = {}
    for user, problem in rows:
        out.setdefault(user, set()).add(problem)
    return out


def choose_lambda(curve, max_loss):
    """Highest band share among the λ whose pseudo NDCG stays within max_loss (relative) of λ = 0."""
    floor = curve[0]['ndcg'] * (1 - max_loss)
    return max((point for point in curve if point['ndcg'] >= floor),
               key=lambda point: (point['band'] or 0.0, point['ndcg']))['lambda']


def _mean(values):
    values = [v for v in values if v is not None]
    return float(np.mean(values)) if values else None


def _band_share(gaps, low, high):
    known = gaps[~np.isnan(gaps)]
    return float(np.mean((known >= low) & (known <= high))) if len(known) else None


def _train_bpr(history, reference, bpr, seed, half_life):
    users, items, ages, user_index, item_index = entries(history, reference)
    P, Q, _ = fit(users, items, ages, (len(user_index), len(item_index)), factors=bpr['factors'],
                  regularization=bpr['regularization'], learning_rate=bpr['learning_rate'],
                  iterations=bpr['iterations'], half_life=half_life, seed=seed)
    return P, Q, user_index, item_index


def _rank(signals, features, ids, profile, weights, extra=0.0):
    scores = features @ weights + extra * features[:, DIFFICULTY]
    top = [ids[i] for i in top_indices(scores, K)]
    return top, _band_share(signals.gaps(top, profile), *signals.band)


def _score(signals, ranked, positives):
    column = signals.column
    return metrics([column[p] for p in ranked], {column[p] for p in positives})


def _criteria(groups, earlier):
    name = 'not_in_earlier_cohort' if earlier else 'all'
    group = groups[name]
    result = dict(group=name)
    for base in BASELINES:
        ci = group['differences'][f'full_minus_{base}']['ci95']
        result[f'beats_{base}'] = ci[0] > 0
        result[f'recall_not_lower_than_{base}'] = group['recall']['full'] >= group['recall'][base]
    return result


def _report(summary):
    lines = ['# Stacked re-ranker, Temporal Validation (thăm dò)', '',
             f"Cùng protocol và seeds với `{summary['published_run_id']}`. Không mở Test. Trọng số học tại mốc giả "
             f"{summary['pseudo_cutoff'][:10]} ({summary['pseudo_users']} user). Cờ đã thử và contest dùng cả lần "
             'thử chưa AC, nên đây là nhánh mở rộng, không thay kết quả chính.', '', '## Trọng số đã học', '',
             '| Biến thể | ' + ' | '.join(FEATURES) + ' |', '| --- |' + ' ---: |' * len(FEATURES)]
    lines += [f'| {name} | ' + ' | '.join(f'{w:+.3f}' for w in weights) + ' |'
              for name, weights in summary['weights'].items()]
    lines += ['', f"## Đường cong λ (độ khó); chọn λ = {summary['lambda']} trên mốc giả", '',
              '| λ | NDCG giả | Band giả | NDCG Val | Band Val |', '| ---: | ---: | ---: | ---: | ---: |']
    for point, seen in zip(summary['lambda_curve_pseudo'], summary['lambda_curve_validation']):
        lines.append(f"| {point['lambda']} | {point['ndcg']:.5f} | {point['band']} | {seen['ndcg']:.5f} "
                     f"| {seen['band']} |")
    lines += ['', '## Tiêu chí chốt trước', '']
    lines += [f'- {key}: {value}' for key, value in summary['criteria'].items()]
    for name, group in summary['groups'].items():
        lines += ['', f"## {name} ({group['users']} user có nhãn)", '']
        if not group['users']:
            continue
        lines += ['| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 |', '| --- | ---: | ---: | ---: |']
        lines += [f'| {family} | ' + ' | '.join(f'{group[m][family]:.5f}' for m in ('ndcg', 'recall', 'hit')) + ' |'
                  for family in group['ndcg']]
        lines += ['', '| Chênh lệch NDCG@10 | Trung bình | CI 95% |', '| --- | ---: | --- |']
        lines += [f"| {key} | {v['mean']:+.5f} | [{v['ci95'][0]:+.5f}; {v['ci95'][1]:+.5f}] |"
                  for key, v in group['differences'].items()]
    lines += ['', '## Challenge-Band Ratio@10 và Recall theo loại nhãn', '',
              'Nhãn "đã thử" là bài user từng nộp chưa AC trước cutoff.', '',
              '| Phương pháp | Band ratio | Recall nhãn đã thử | Recall nhãn mới |', '| --- | ---: | ---: | ---: |']
    for family, values in summary['detail'].items():
        lines.append(f'| {family} | ' + ' | '.join(
            '—' if values[key] is None else f'{values[key]:.5f}' for key in ('band', 'retried', 'new')) + ' |')
    return '\n'.join(lines) + '\n'


def run_study(config_path) -> Path:
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'published', 'baseline', 'earlier_cohort',
                       'pseudo_cutoff', 'half_life', 'profile_size', 'neighbors', 'negatives', 'l2', 'lambdas',
                       'max_ndcg_loss', 'bootstrap_samples', 'seed'), 'stacked ranker config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid stacked ranker config')
    lambdas = data['lambdas']
    if not lambdas or lambdas[0] != 0 or any(v < 0 for v in lambdas):
        raise ValueError('lambdas must be nonnegative and start with 0')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('output escapes workspace or already exists')
    sources = {source: _digest(source) for source in source_files()}
    pins = {path: _digest(path)}

    def pin(ref, name):
        target, digest = _reference(root, ref, name)
        if _digest(target) != digest:
            raise ValueError(f'{name} checksum mismatch')
        pins[target] = digest
        return target

    published = json.loads(pin(data['published'], 'published').read_text(encoding='utf-8'))
    baseline_path = pin(data['baseline'], 'baseline')
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
    if (published['stage'] != 'validation' or published['test_labels_loaded'] is not False
            or baseline['test_labels_loaded'] is not False
            or baseline['published_sha256'] != data['published']['sha256']):
        raise ValueError('published run and baseline must be the same Test-free Validation protocol')
    configs = {name: pin(published['configs'][name], name)
               for name in ('run_config', 'profiles_config', 'bpr_config', 'hybrid_config')}
    earlier = set()
    if data['earlier_cohort'] is not None:
        cohort = pin(data['earlier_cohort'], 'earlier_cohort')
        earlier = set(json.loads(cohort.read_text(encoding='utf-8'))['user_ids'])

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
            raise ValueError('input or source checksum mismatch')

    verify()
    baseline_rows = {name: rows for name, rows in _verified(baseline_path, baseline, 'per_user.json')['runs'].items()
                     if name.split('/')[0] in BASELINES}
    band_config, hybrid = load_hybrid_config(configs['hybrid_config'])
    bpr = _load_config(configs['bpr_config'])
    estimator = _load_estimator(configs['profiles_config'])
    start = utc_datetime(data['pseudo_cutoff'], 'pseudo_cutoff')
    seeds, started = published['seeds'], datetime.now(timezone.utc).isoformat()
    options = dict(band=(band_config['delta_low'], band_config['delta_high']), tau=hybrid['tau'],
                   half_life=data['half_life'], profile_size=data['profile_size'], neighbors=data['neighbors'])
    state = {}

    def train_and_score(features):
        as_of = features.as_of
        if (features.context_id, as_of.view_id) != (published['features']['context_id'],
                                                    published['features']['view_id']):
            raise ValueError('features differ from the published run')
        if not start < as_of.cutoff:
            raise ValueError('pseudo cutoff must be before the real cutoff')
        users, events = list(features.user_ids), as_of.views['events']
        tables = _read_view(as_of, include_events=False)
        rows = {r['problem_id']: r for r in tables['problems']}
        catalog = {pid: (r['contest_id'], r['rating'], tuple(dict.fromkeys(r.get('tags') or ())))
                   for pid, r in rows.items()}
        contests = {r['contest_id']: r for r in tables['contests']}
        open_before = [
            pid for pid, problem in _candidate_catalog(as_of, tables)[0].items()
            if utc_datetime(contests[problem['contest_id']]['start_time'], 'contest start')
            + timedelta(seconds=contests[problem['contest_id']]['duration_seconds']) < start]

        print(f'Pseudo-cutoff {start.date()}: reading history and fitting BPR.', flush=True)
        history = read_history(events, users, start)
        window = _window_start(start, estimator['window'])
        floor = float('-inf') if window == '-infinity' else datetime.fromisoformat(window).timestamp()
        view = SimpleNamespace(cutoff=start, view_id=as_of.view_id, snapshot_id=as_of.snapshot_id)
        signals = Signals(history, start, catalog, **options)
        factors = _train_bpr(history, start, bpr, seeds[0], data['half_life'])
        found = pseudo_labels(events, users, start)
        rng = np.random.default_rng(data['seed'])

        def pseudo_users():
            for user in sorted(found):
                ids = [p for p in open_before if p not in history[user].solved]
                positives = found[user] & set(ids)
                if not positives:
                    continue
                record = history[user]
                profile = _profile(view, user, estimator, rows, list(record.seen), list(record.first_ac),
                                   [p for p, t in record.first_ac.items() if t >= floor])
                yield ids, positives, profile, signals.matrix(user, ids, profile, factors)

        groups = []
        for ids, positives, _, matrix in pseudo_users():
            mask = np.array([p in positives for p in ids])
            pool = np.flatnonzero(~mask)
            negatives = rng.choice(pool, size=min(data['negatives'], len(pool)), replace=False)
            chosen = np.concatenate((np.flatnonzero(mask), negatives))
            groups.append((matrix[chosen], mask[chosen]))
        print(f'Learning weights from {len(groups)} users.', flush=True)
        weights = {name: fit_weights(groups, data['l2'], [f for f in FEATURES if f not in dropped])
                   for name, dropped in VARIANTS.items()}

        points = {value: [] for value in lambdas}
        for ids, positives, profile, matrix in pseudo_users():
            for value in lambdas:
                top, share = _rank(signals, matrix, ids, profile, weights['full'], value)
                points[value].append((_score(signals, top, positives)[0], share))
        curve = [dict({'lambda': value}, ndcg=_mean(n for n, _ in found_), band=_mean(b for _, b in found_))
                 for value, found_ in points.items()]
        chosen_lambda = choose_lambda(curve, data['max_ndcg_loss'])
        weights['bpr_only'] = np.eye(len(FEATURES))[0]

        print(f'Cutoff {as_of.cutoff.date()}: reading history and fitting BPR per seed.', flush=True)
        history = read_history(events, users, as_of.cutoff)
        signals = Signals(history, as_of.cutoff, catalog, **options)
        models = {}
        for seed in seeds:
            print(f'seed {seed}: training.', flush=True)
            models[seed] = _train_bpr(history, as_of.cutoff, bpr, seed, data['half_life'])
        profiles = build_profiles(as_of, users, configs['profiles_config'])
        runs, lambda_tops = {}, {value: {} for value in lambdas}
        for index, candidate_set in enumerate(build_candidate_sets(as_of, users), 1):
            user, ids = candidate_set.user_id, list(candidate_set.problem_ids)
            profile = profiles.get(user)
            matrix = signals.matrix(user, ids, profile, models[seeds[0]])
            for seed in seeds:
                matrix[:, 0] = bpr_feature(models[seed], user, ids)
                for name, w in weights.items():
                    runs.setdefault(f'{name}/seed-{seed}', {})[user] = _rank(signals, matrix, ids, profile, w)
                for value in lambdas:
                    ranked = _rank(signals, matrix, ids, profile, weights['full'], value)
                    lambda_tops[value].setdefault(user, []).append(ranked)
                runs.setdefault(f'full+λ/seed-{seed}', {})[user] = lambda_tops[chosen_lambda][user][-1]
            if index % 250 == 0 or index == len(users):
                print(f'Scored {index}/{len(users)} users; Validation labels not loaded.', flush=True)
        verify()
        state.update(history=history, signals=signals, runs=runs, lambda_tops=lambda_tops,
                     curve=curve, chosen=chosen_lambda, weights=weights, pseudo_users=len(groups))
        yield from runs

    def evaluator(rankings, labels):
        verify()
        positives = {label.user_id: set(label.problem_ids) for label in labels.labels if label.problem_ids}
        history, signals = state['history'], state['signals']
        warm = {p for record in history.values() for p in record.first_ac}
        for run_rows in baseline_rows.values():
            if {r['user_id']: r['positives'] for r in run_rows} != {u: len(p) for u, p in positives.items()}:
                raise ValueError('labels differ from the baseline run')
        rows, detail = {}, {}
        for run, ranked in state['runs'].items():
            family = detail.setdefault(run.split('/')[0], dict(band=[], retried=[], new=[]))
            rows[run] = []
            for user, found in positives.items():
                top, share = ranked[user]
                rows[run].append(_row(user, *_score(signals, top, found), found, warm, top))
                tried = set(history[user].seen) - history[user].solved
                family['band'].append(share)
                for key, part in (('retried', found & tried), ('new', found - tried)):
                    family[key].append(len(part & set(top)) / len(part) if part else None)
        means = _family_means({**rows, **baseline_rows})
        count = {u: len(history[u].first_ac) for u in history}
        now = signals.reference.timestamp()
        age = {u: (now - max(history[u].first_ac.values())) / 86400 if history[u].first_ac else None for u in history}
        compare = [(name, base) for name in ('full', 'full+λ') for base in BASELINES]
        compare += [('full', name) for name in VARIANTS if name != 'full'] + [('bpr_only', 'decay_180')]
        members = _groups(sorted(positives), count, age, earlier)
        groups = {name: _summarise(means, found, compare, samples=data['bootstrap_samples'], seed=data['seed'])
                  for name, found in members.items()}
        validation_curve = []
        for value, by_user in state['lambda_tops'].items():
            ndcg = [_score(signals, top, positives[u])[0] for u in positives for top, _ in by_user[u]]
            validation_curve.append(dict({'lambda': value}, ndcg=_mean(ndcg),
                                         band=_mean(s for u in positives for _, s in by_user[u])))
        summary = dict(published_run_id=published['run_id'], seeds=seeds, pseudo_cutoff=start.isoformat(),
            pseudo_users=state['pseudo_users'], weights={k: v.tolist() for k, v in state['weights'].items()},
            lambda_curve_pseudo=state['curve'], lambda_curve_validation=validation_curve, groups=groups,
            criteria=_criteria(groups, earlier), test_labels_loaded=False, **{'lambda': state['chosen']},
            detail={name: {k: _mean(v) for k, v in values.items()} for name, values in detail.items()})
        rankings_out = {run: {u: top for u, (top, _) in ranked.items()} for run, ranked in state['runs'].items()}
        return summary, rows, rankings_out

    summary, rows, rankings = execute_validation(configs['run_config'], train_and_score, evaluator)
    verify()
    output.mkdir(parents=True)
    files = {'summary.json': _json(summary) + '\n', 'per_user.json': _json(dict(runs=rows)) + '\n',
             'rankings.json': _json(rankings) + '\n', 'report.md': _report(summary)}
    for name, body in files.items():
        (output / name).write_bytes(body.encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='stacked_ranker_validation', status='complete',
        started_at=started, finished_at=datetime.now(timezone.utc).isoformat(),
        environment=_environment(source_root()), published_sha256=data['published']['sha256'],
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in sources.items()},
        outputs={name: _digest(output / name) for name in files}, test_labels_loaded=False)
    (output / 'manifest.json').write_bytes((_json(record) + '\n').encode('utf-8'))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    output = run_study(parser.parse_args().config)
    print((output / 'report.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
