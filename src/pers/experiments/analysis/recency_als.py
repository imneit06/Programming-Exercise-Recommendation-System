"""Gate 0 repeated on implicit ALS: do recent interactions predict better than random or old ones?

Same pseudo-cutoff, users, candidates, targets and profile arms as `recency_gate0` (ItemKNN). One ALS model
per seed is fitted on history before the pseudo-cutoff only; every profile is folded in against those fixed
item factors, so only the profile changes. No Validation or Test label is opened. Supplementary and run after
Test was opened: item factors use all history before the pseudo-cutoff, and "recent is better" can also
reflect growing skill or contemporaneous problems, not only drifting interest.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from implicit.cpu.als import AlternatingLeastSquares
import numpy as np
from scipy.sparse import csr_matrix
from threadpoolctl import threadpool_limits
import yaml

from pers.core.contracts import utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys, _json, _path
from pers.experiments.analysis.challenge_preference_probe import (
    VALIDATION_END, _accepted_rows, history_problems, pseudo_cutoff)
from pers.experiments.analysis.recency_gate0 import ARMS, METRICS, _summarise, metrics, profile_arms, top_columns
from pers.models._cf_common import load_config
from pers.recommendation.candidates import _candidate_catalog, _read_view, load_as_of

PAIRS = (('recent', 'random'), ('recent', 'oldest'))


def fit_als(matrix, config, seed):
    """The published ALS settings, fitted on whatever binary user-item matrix is given."""
    with threadpool_limits(limits=1, user_api='blas'):
        model = AlternatingLeastSquares(**config, dtype=np.float32, use_cg=True, random_state=seed)
        model.fit(matrix, show_progress=False)
    if not np.isfinite(model.item_factors).all():
        raise ValueError('nonfinite ALS factors')
    return model


def fold_in_scores(model, profiles, warm):
    """One row of item scores per profile (item columns), from a user vector solved against the fixed items.

    `recalculate_user` applies alpha itself. ALS scores can be negative, so cold items go to -inf.
    """
    cells = [(row, column) for row, profile in enumerate(profiles) for column in profile]
    matrix = csr_matrix((np.ones(len(cells), dtype=np.float32), tuple(np.array(cells).T)),
                        shape=(len(profiles), len(warm)))
    with threadpool_limits(limits=1, user_api='blas'):
        factors = model.recalculate_user(np.arange(len(profiles)), matrix)
        scores = factors @ model.item_factors.T
    scores[:, ~warm] = -np.inf
    return scores


def run_recency_als(config_path):
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'label_config', 'cohort', 'earlier_cohort',
                       'models', 'gate0_summary', 'gate0_per_user', 'profile_size', 'min_history',
                       'half_min_history', 'random_seeds', 'model_seeds', 'bootstrap_samples', 'seed'),
                'recency ALS config')
    if data['schema_version'] != '0.1' or not isinstance(data['run_id'], str) \
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
        raise ValueError('invalid recency ALS config')
    if data['min_history'] < data['profile_size'] or len(set(data['model_seeds'])) < 3:
        raise ValueError('need min_history >= profile_size and at least 3 model seeds')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('output escapes workspace or already exists')
    names = ('label_config', 'cohort', 'models', 'gate0_summary', 'gate0_per_user', 'earlier_cohort')
    refs = {name: _reference(root, data[name], name) for name in names if data[name] is not None}
    pins = {path: _digest(path), **{p: sha for p, sha in refs.values()}}
    sources = {p: _digest(p) for p in source_files()}
    started = datetime.now(timezone.utc).isoformat()
    environment = _environment(root)

    recipe = yaml.safe_load(refs['label_config'][0].read_text(encoding='utf-8'))
    if utc_datetime(recipe['window_end'], 'window_end') != VALIDATION_END:
        raise ValueError('diagnostic is tied to the Validation window')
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

    # Same history, candidates and targets as recency_gate0.
    tables = _read_view(view, include_events=False)
    eligible, _, _ = _candidate_catalog(view, tables)
    contests = {row['contest_id']: row for row in tables['contests']}
    ratings = {row['problem_id']: row['rating'] for row in tables['problems']}
    contest_starts = {row['problem_id']: utc_datetime(contests[row['contest_id']]['start_time'], 'start')
                      for row in tables['problems']
                      if row['contest_id'] in contests and contests[row['contest_id']]['start_time'] is not None}
    open_before = [pid for pid, problem in eligible.items()
                   if contest_starts[pid].timestamp() + contests[problem['contest_id']]['duration_seconds']
                   < start.timestamp()]
    print(f'Reading history before {view.cutoff.date()}; pseudo-cutoff {start.date()}.', flush=True)
    accepted = _accepted_rows(view.views['events'], cohort)
    before, excluded = {}, {}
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
        before[user] = [pid for pid, _ in sorted(first.items(), key=lambda pair: (pair[1], pair[0]))]
        excluded[user] = ever
    items = sorted({pid for history in before.values() for pid in history} | set(open_before))
    column = {pid: i for i, pid in enumerate(items)}
    cells = [(row, column[pid]) for row, user in enumerate(cohort) for pid in before[user]]
    matrix = csr_matrix((np.ones(len(cells), dtype=np.float32), tuple(np.array(cells).T)),
                        shape=(len(cohort), len(items)))
    reference = json.loads(refs['gate0_summary'][0].read_text(encoding='utf-8'))
    found = dict(pseudo_cutoff=start.isoformat(), items=len(items), interactions_before_pseudo_cutoff=len(cells),
                 cohort_users=len(cohort), profile_size=data['profile_size'])
    if any(reference[key] != value for key, value in found.items()):
        raise ValueError('inputs differ from Gate 0; the two methods would not be comparable')

    warm = np.asarray(matrix.sum(axis=0)).ravel() > 0
    als_config = load_config(refs['models'][0])['als']
    models = []
    for seed in data['model_seeds']:
        print(f'Fitting ALS seed {seed} on {len(cells)} interactions and {len(items)} items.', flush=True)
        models.append(fit_als(matrix, als_config, seed))
    open_columns = np.array(sorted(column[pid] for pid in open_before), dtype=np.intp)

    variants = {'fixed_size': (data['min_history'], lambda n: data['profile_size']),
                'half_history': (data['half_min_history'], lambda n: n // 2)}
    results = {name: {} for name in variants}
    for index, user in enumerate(cohort, 1):
        allowed = open_columns[~np.isin(open_columns, [column[p] for p in excluded[user] if p in column])]
        later = history_problems(accepted.get(user, []), start, view.cutoff, ratings, contest_starts)
        targets = {column[pid] for pid in later if pid in column} & set(allowed.tolist())
        if targets:
            for name, (minimum, size_of) in variants.items():
                if len(before[user]) < minimum:
                    continue
                arms = profile_arms(before[user], size_of(len(before[user])), seeds=data['random_seeds'], user=user)
                arms['full'] = before[user]
                profiles = [[column[p] for p in profile] for profile in arms.values()]
                per_seed = [[metrics(top_columns(scores, allowed), targets)
                             for scores in fold_in_scores(model, profiles, warm)] for model in models]
                scored = {arm: dict(zip(METRICS, map(float, row)))
                          for arm, row in zip(arms, np.mean(per_seed, axis=0))}
                scored['random'] = {m: float(np.mean([scored[f'random_{s}'][m] for s in data['random_seeds']]))
                                    for m in METRICS}
                results[name][user] = {arm: scored[arm] for arm in ARMS}
        if index % 500 == 0 or index == len(cohort):
            print(f'Scored {index}/{len(cohort)} users.', flush=True)

    expected = json.loads(refs['gate0_per_user'][0].read_text(encoding='utf-8'))
    for name in variants:
        if set(results[name]) != {row['user_id'] for row in expected if row[name] is not None}:
            raise ValueError(f'{name}: scored users differ from Gate 0')

    groups = {'all': set(cohort)}
    if earlier:
        groups['not_in_earlier_cohort'] = set(cohort) - earlier
    options = dict(samples=data['bootstrap_samples'], seed=data['seed'])
    summary = dict(found, cutoff=view.cutoff.isoformat(), model_seeds=data['model_seeds'], als=als_config,
        variants={name: {group: _summarise({u: r for u, r in results[name].items() if u in members}, ARMS,
                                           PAIRS, **options)
                         for group, members in groups.items()} for name in variants},
        validation_labels_loaded=False, test_labels_loaded=False)
    primary = summary['variants']['fixed_size']['all']
    summary['primary_supported'] = bool(primary['users']) and primary['recent_minus_random']['ci95'][0] > 0
    if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
        raise ValueError('input/source checksum mismatch')
    output.mkdir(parents=True)
    (output / 'summary.json').write_bytes((_json(summary) + '\n').encode('utf-8'))
    per_user = [dict(user_id=u, **{name: results[name].get(u) for name in variants})
                for u in sorted(set().union(*results.values()))]
    (output / 'per_user.json').write_bytes((_json(per_user) + '\n').encode('utf-8'))
    (output / 'report.md').write_bytes((_report(summary, reference) + '\n').encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='recency_als', status='complete', started_at=started,
        finished_at=datetime.now(timezone.utc).isoformat(), environment=environment,
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in sources.items()},
        outputs={name: _digest(output / name) for name in ('summary.json', 'per_user.json', 'report.md')},
        validation_labels_loaded=False, test_labels_loaded=False)
    (output / 'manifest.json').write_bytes((_json(record) + '\n').encode('utf-8'))
    return summary


def _difference_text(result, key):
    value = result[key]
    return f"{value['mean']:+.4f} [{value['ci95'][0]:+.4f}; {value['ci95'][1]:+.4f}]"


def _report(summary, reference):
    lines = ['# Biến động theo thời gian: lặp lại Cổng 0 trên ALS', '',
        f"Chỉ dùng lịch sử trước cutoff {summary['cutoff'][:10]}; mốc giả {summary['pseudo_cutoff'][:10]}. "
        'Không mở nhãn Validation/Test. Phân tích bổ sung, chạy sau khi Test đã mở. Cùng user, candidates, '
        'nhãn và cách chia hồ sơ với Cổng 0 (ItemKNN); ALS được fit trước mốc giả, mỗi hồ sơ được fold-in '
        f"trên cùng vector bài; trung bình seed {summary['model_seeds']}.", '',
        'Tiêu chí chính (chốt trước khi chạy): `fixed_size`, nhóm `all`, gần − ngẫu nhiên có CI 95% > 0. '
        f"Kết quả: **{'đạt' if summary['primary_supported'] else 'không đạt'}**."]
    for name, groups in summary['variants'].items():
        lines += ['', f'## Hồ sơ `{name}` (NDCG@10)', '',
            '| Nhóm | Phương pháp | User | Gần | Ngẫu nhiên | Cũ | Đủ lịch sử | Gần − ngẫu nhiên (CI 95%) '
            '| Gần − cũ (CI 95%) |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |']
        for group, result in groups.items():
            for method, found in (('ItemKNN', reference['variants'][name].get(group)), ('ALS', result)):
                if not found or not found['users']:
                    lines.append(f'| {group} | {method} | 0 | — | — | — | — | — | — |')
                    continue
                values = [f"{found['ndcg'][arm]:.4f}" for arm in ARMS]
                deltas = [_difference_text(found, f'{first}_minus_{second}') for first, second in PAIRS]
                lines.append(f"| {group} | {method} | {found['users']} | " + ' | '.join(values + deltas) + ' |')
    lines += ['', '## Giới hạn', '',
        'Vector bài học từ toàn bộ lịch sử trước mốc giả. "Gần tốt hơn" cũng có thể do trình độ tăng hoặc '
        'do bài ra cùng thời kỳ, nên không riêng chứng minh sở thích thay đổi.']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    summary = run_recency_als(parser.parse_args().config)
    print(f"primary_supported: {summary['primary_supported']}")


if __name__ == '__main__':
    main()
