"""Gate 0 of the time-aware BPR study: do recent interactions predict better than older ones?

Everything happens before the real cutoff. A pseudo-cutoff one Validation window earlier splits history;
targets are personal Practice first Accepted problems in [pseudo-cutoff, cutoff). One cosine ItemKNN
neighbourhood is fitted on history before the pseudo-cutoff and only the profile fed into it changes:
the most recent, a random or the oldest interactions of the same size. Recent Popularity is compared with
Popularity on the same users and candidates. No Validation or Test label is opened. A diagnostic only:
it cannot by itself reject time-aware BPR.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
from scipy.sparse import csr_matrix, diags
import yaml

from pers.core.contracts import utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys, _json, _path
from pers.experiments.analysis.challenge_preference_probe import (
    VALIDATION_END, _accepted_rows, history_problems, pseudo_cutoff)
from pers.recommendation.candidates import _candidate_catalog, _read_view, load_as_of

K = 10
METRICS = ('ndcg', 'recall', 'hit')
ARMS = ('recent', 'random', 'oldest', 'full')


def profile_arms(history, size, *, seeds, user):
    """history is ordered oldest first; every arm holds exactly `size` interactions."""
    salt = int(hashlib.sha256(user.encode('utf-8')).hexdigest()[:8], 16)
    arms = {'recent': history[-size:], 'oldest': history[:size]}
    for seed in seeds:
        picked = np.random.default_rng([seed, salt]).choice(len(history), size=size, replace=False)
        arms[f'random_{seed}'] = [history[i] for i in sorted(picked)]
    return arms


def decayed_counts(interactions, items, reference, *, half_life=None):
    """Per item: number of (item, first-AC time) pairs, halved every half_life days before reference."""
    column = {item: i for i, item in enumerate(items)}
    counts = np.zeros(len(items))
    for item, time in interactions:
        age = (reference - time).total_seconds() / 86400
        counts[column[item]] += 1.0 if half_life is None else 2.0 ** (-age / half_life)
    return counts


def neighbor_similarity(matrix, k):
    """Binary cosine, top-k positive neighbours per item without itself (as the published ItemKNN)."""
    norms = np.sqrt(np.asarray(matrix.sum(axis=0)).ravel())
    inverse = np.divide(1.0, norms, out=np.zeros_like(norms, dtype=float), where=norms > 0)
    normalized = (matrix @ diags(inverse)).tocsr()
    transpose = normalized.T.tocsr()
    indices, data, indptr = [], [], [0]
    for item in range(matrix.shape[1]):
        row = (transpose[item] @ normalized).tocsr()
        keep = (row.indices != item) & (row.data > 0)
        columns, values = row.indices[keep], row.data[keep]
        selected = np.lexsort((columns, -values))[:k]
        indices.extend(columns[selected])
        data.extend(values[selected])
        indptr.append(len(indices))
    similarity = csr_matrix((np.asarray(data, dtype=np.float32), np.asarray(indices, dtype=np.int32),
                             np.asarray(indptr)), shape=(matrix.shape[1], matrix.shape[1]))
    similarity.sort_indices()
    return similarity


def top_columns(scores, columns):
    """Best K candidate columns; ties follow the column order, which follows problem IDs."""
    return columns[np.argsort(-scores[columns], kind='stable')[:K]]


def metrics(ranked, targets):
    hits = [rank for rank, column in enumerate(ranked, 1) if int(column) in targets]
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(len(targets), K) + 1))
    return (sum(1 / math.log2(rank + 1) for rank in hits) / ideal, len(hits) / len(targets), float(bool(hits)))


def _difference(rows, first, second, *, samples, seed):
    values = np.array([row[first]['ndcg'] - row[second]['ndcg'] for row in rows])
    draws = np.random.default_rng(seed).integers(0, len(values), size=(samples, len(values)))
    low, high = np.quantile(values[draws].mean(axis=1), [0.025, 0.975])
    return dict(mean=float(values.mean()), ci95=[float(low), float(high)])


def _summarise(per_user, arms, pairs, *, samples, seed):
    rows = [per_user[user] for user in sorted(per_user)]
    if not rows:
        return dict(users=0)
    result = dict(users=len(rows))
    for name in METRICS:
        result[name] = {arm: float(np.mean([row[arm][name] for row in rows])) for arm in arms}
    for first, second in pairs:
        result[f'{first}_minus_{second}'] = _difference(rows, first, second, samples=samples, seed=seed)
    return result


def run_gate0(config_path):
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'label_config', 'cohort', 'earlier_cohort',
                       'profile_size', 'min_history', 'half_min_history', 'random_seeds', 'neighbors',
                       'half_lives', 'bootstrap_samples', 'seed'), 'recency gate config')
    if data['schema_version'] != '0.1' or not isinstance(data['run_id'], str) \
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
        raise ValueError('invalid recency gate config')
    if data['min_history'] < data['profile_size']:
        raise ValueError('minimum history cannot be smaller than the profile')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('gate output escapes workspace or already exists')
    refs = {name: _reference(root, data[name], name) for name in ('label_config', 'cohort')}
    if data['earlier_cohort'] is not None:
        refs['earlier_cohort'] = _reference(root, data['earlier_cohort'], 'earlier_cohort')
    pins = {path: _digest(path), **{p: sha for p, sha in refs.values()}}
    sources = {p: _digest(p) for p in source_files()}
    started = datetime.now(timezone.utc).isoformat()
    environment = _environment(root)

    # Only the view location and the window length are read from the label recipe.
    recipe = yaml.safe_load(refs['label_config'][0].read_text(encoding='utf-8'))
    if utc_datetime(recipe['window_end'], 'window_end') != VALIDATION_END:
        raise ValueError('gate is tied to the Validation window')
    view_path = _path(root, recipe['as_of_manifest'])
    pins[view_path] = _digest(view_path)
    view = load_as_of(view_path, include_events=False)
    start = pseudo_cutoff(view.cutoff, VALIDATION_END)
    cohort = json.loads(refs['cohort'][0].read_text(encoding='utf-8'))['user_ids']
    earlier = set()
    if data['earlier_cohort'] is not None:
        earlier = set(json.loads(refs['earlier_cohort'][0].read_text(encoding='utf-8'))['user_ids'])
        if not earlier <= set(cohort):
            raise ValueError('earlier cohort is not contained in this cohort')

    tables = _read_view(view, include_events=False)
    eligible, _, _ = _candidate_catalog(view, tables)
    contests = {row['contest_id']: row for row in tables['contests']}
    ratings = {row['problem_id']: row['rating'] for row in tables['problems']}
    contest_starts = {row['problem_id']: utc_datetime(contests[row['contest_id']]['start_time'], 'start')
                      for row in tables['problems']
                      if row['contest_id'] in contests and contests[row['contest_id']]['start_time'] is not None}
    # Candidates at the pseudo-cutoff: today's eligible catalog restricted to contests already over then.
    open_before = [pid for pid, problem in eligible.items()
                   if contest_starts[pid].timestamp() + contests[problem['contest_id']]['duration_seconds']
                   < start.timestamp()]

    print(f'Reading history before {view.cutoff.date()}; pseudo-cutoff {start.date()}.', flush=True)
    accepted = _accepted_rows(view.views['events'], cohort)
    times, before, excluded, history = {}, {}, {}, []
    for user in cohort:
        first, ever = {}, set()
        for row in accepted.get(user, ()):
            if row['time'] >= view.cutoff:
                raise ValueError('future event in as-of view')
            if row['time'] >= start:
                continue
            ever.add(row['problem_id'])
            if row['train'] and (row['problem_id'] not in first or row['time'] < first[row['problem_id']]):
                first[row['problem_id']] = row['time']
        times[user] = first
        before[user] = [pid for pid, _ in sorted(first.items(), key=lambda pair: (pair[1], pair[0]))]
        excluded[user] = ever
        history += first.items()
    items = sorted({pid for pid, _ in history} | set(open_before))
    column = {pid: i for i, pid in enumerate(items)}
    cells = [(row, column[pid]) for row, user in enumerate(cohort) for pid in before[user]]
    matrix = csr_matrix((np.ones(len(cells), dtype=np.float32), tuple(np.array(cells).T)),
                        shape=(len(cohort), len(items)))
    print(f'Fitting neighbourhoods on {len(cells)} interactions and {len(items)} items.', flush=True)
    similarity = neighbor_similarity(matrix, data['neighbors'])
    warm = np.asarray(matrix.sum(axis=0)).ravel() > 0

    popularity = {'popularity': decayed_counts(history, items, start)}
    for half_life in data['half_lives']:
        popularity[f'recent_{half_life}'] = decayed_counts(history, items, start, half_life=half_life)
    open_columns = np.array(sorted(column[pid] for pid in open_before), dtype=np.intp)

    variants = {'fixed_size': (data['min_history'], lambda n: data['profile_size']),
                'half_history': (data['half_min_history'], lambda n: n // 2)}
    results = {name: {} for name in variants}
    ages = {name: {'recent': [], 'oldest': []} for name in variants}
    popular = {}
    for index, user in enumerate(cohort, 1):
        allowed = open_columns[~np.isin(open_columns, [column[p] for p in excluded[user] if p in column])]
        found = history_problems(accepted.get(user, []), start, view.cutoff, ratings, contest_starts)
        targets = {column[pid] for pid in found if pid in column} & set(allowed.tolist())
        if targets:
            popular[user] = {name: dict(zip(METRICS, metrics(top_columns(scores, allowed), targets)))
                             for name, scores in popularity.items()}
            for name, (minimum, size_of) in variants.items():
                if len(before[user]) < minimum:
                    continue
                arms = profile_arms(before[user], size_of(len(before[user])), seeds=data['random_seeds'],
                                    user=user)
                arms['full'] = before[user]
                scored = {}
                for arm, profile in arms.items():
                    row = csr_matrix((np.ones(len(profile), dtype=np.float32),
                                      (np.zeros(len(profile), dtype=int), [column[p] for p in profile])),
                                     shape=(1, len(items)))
                    scores = (row @ similarity).toarray().ravel()
                    scores[~warm] = -1.0
                    scored[arm] = dict(zip(METRICS, metrics(top_columns(scores, allowed), targets)))
                scored['random'] = {m: float(np.mean([scored[f'random_{s}'][m] for s in data['random_seeds']]))
                                    for m in METRICS}
                results[name][user] = {arm: scored[arm] for arm in ARMS}
                for arm in ('recent', 'oldest'):
                    ages[name][arm].append(float(np.median([(start - times[user][p]).days for p in arms[arm]])))
        if index % 500 == 0 or index == len(cohort):
            print(f'Scored {index}/{len(cohort)} users.', flush=True)

    groups = {'all': set(cohort)}
    if earlier:
        groups['not_in_earlier_cohort'] = set(cohort) - earlier
    options = dict(samples=data['bootstrap_samples'], seed=data['seed'])
    summary = dict(cohort_users=len(cohort), cutoff=view.cutoff.isoformat(), pseudo_cutoff=start.isoformat(),
        items=len(items), interactions_before_pseudo_cutoff=len(cells), profile_size=data['profile_size'],
        min_history=data['min_history'], half_min_history=data['half_min_history'],
        variants={name: {group: _summarise({u: r for u, r in results[name].items() if u in members}, ARMS,
                                           (('recent', 'random'), ('recent', 'oldest')), **options)
                         for group, members in groups.items()} for name in variants},
        median_profile_age_days={name: {arm: (float(np.median(v)) if v else None) for arm, v in by_arm.items()}
                                 for name, by_arm in ages.items()},
        popularity={group: _summarise({u: r for u, r in popular.items() if u in members}, list(popularity),
                                      [(f'recent_{h}', 'popularity') for h in data['half_lives']], **options)
                    for group, members in groups.items()},
        validation_labels_loaded=False, test_labels_loaded=False)
    if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
        raise ValueError('gate input/source checksum mismatch')
    output.mkdir(parents=True)
    (output / 'summary.json').write_bytes((_json(summary) + '\n').encode('utf-8'))
    per_user = [dict(user_id=u, popularity=popular[u],
                     **{name: results[name].get(u) for name in variants}) for u in sorted(popular)]
    (output / 'per_user.json').write_bytes((_json(per_user) + '\n').encode('utf-8'))
    (output / 'report.md').write_bytes((_report(summary) + '\n').encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='recency_gate0', status='complete', started_at=started,
        finished_at=datetime.now(timezone.utc).isoformat(), environment=environment,
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in sources.items()},
        outputs={name: _digest(output / name) for name in ('summary.json', 'per_user.json', 'report.md')},
        validation_labels_loaded=False, test_labels_loaded=False)
    (output / 'manifest.json').write_bytes((_json(record) + '\n').encode('utf-8'))
    return summary


def _report(summary):
    lines = ['# Cổng 0: tương tác gần có dự đoán tốt hơn không', '',
        f"Chỉ dùng lịch sử trước cutoff {summary['cutoff'][:10]}; mốc giả {summary['pseudo_cutoff'][:10]}. "
        'Không mở nhãn Validation/Test. Đây là chẩn đoán bằng ItemKNN, không đủ để một mình bác bỏ '
        'Time-aware BPR.']
    for name, groups in summary['variants'].items():
        ages = summary['median_profile_age_days'][name]
        lines += ['', f"## Hồ sơ `{name}` (tuổi trung vị: gần {ages['recent']}, cũ {ages['oldest']} ngày)", '',
            '| Nhóm | User | NDCG gần | NDCG ngẫu nhiên | NDCG cũ | NDCG đủ lịch sử | Gần − ngẫu nhiên (CI 95%) '
            '| Gần − cũ (CI 95%) |',
            '| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |']
        for group, result in groups.items():
            if not result['users']:
                lines.append(f'| {group} | 0 | — | — | — | — | — | — |')
                continue
            values = [f"{result['ndcg'][arm]:.4f}" for arm in ARMS]
            deltas = [f"{result[key]['mean']:+.4f} [{result[key]['ci95'][0]:+.4f}; {result[key]['ci95'][1]:+.4f}]"
                      for key in ('recent_minus_random', 'recent_minus_oldest')]
            lines.append(f"| {group} | {result['users']} | " + ' | '.join(values + deltas) + ' |')
    lines += ['', '## Recent Popularity so với Popularity', '',
              '| Nhóm | User | Phương pháp | NDCG@10 | Recall@10 | HitRate@10 |',
              '| --- | ---: | --- | ---: | ---: | ---: |']
    for group, result in summary['popularity'].items():
        for arm in result.get('ndcg', {}):
            lines.append(f"| {group} | {result['users']} | {arm} | "
                         + ' | '.join(f"{result[m][arm]:.4f}" for m in METRICS) + ' |')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    print(_report(run_gate0(parser.parse_args().config)))


if __name__ == '__main__':
    main()
