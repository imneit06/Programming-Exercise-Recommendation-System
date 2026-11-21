"""Fixed-budget CF selection: Architecture 11.6, Validation only.

The trainer writes cutoff-only factors and top-10 records before labels load.
One previously reproduced point is rescored from saved factors, never selected
from its future metrics. No Test, epoch sweep, grid expansion or G3 freeze.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import gzip
import itertools
import json
import math
from pathlib import Path
import re
import statistics
import time

import numpy as np
import yaml

from pers.core.contracts import RankedItem, RankedList, RecommendationRequest
from pers.core.execution import execute_validation
from pers.core.paths import config_root, record_path
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.experiments import (_load_experiments, _reference, _artifacts, _check_profiles,
    _candidate_summary, _environment, _fallback_stats, _jsonable, _report_summary, _user_rows)
from pers.models.base import ModelBundle
from pers.models.bpr import BprScorer, _interaction_matrix, _load_config, train_bpr
from pers.models.content import train_content
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import recommend_many

GRID_ID = 'architecture-11.6-bpr-v1'


def grid_points():
    return [dict(factors=f, regularization=r, learning_rate=lr)
            for f, r, lr in itertools.product((32, 64, 128), (0.001, 0.01), (0.01, 0.05))]


def config_id(point):
    return f"f{point['factors']:03d}-r{point['regularization']}-lr{point['learning_rate']}".replace('.', 'p')


def score_trials(trials, seeds):
    if (not isinstance(seeds, (list, tuple)) or len(seeds) != 3
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != 3 or not trials):
        raise ValueError('three distinct seeds and complete trials required')
    table = []
    for cid, records in trials.items():
        if (len(records) != 3 or any(type(r['seed']) is not int or r['seed'] < 0 for r in records)
                or {r['seed'] for r in records} != set(seeds)):
            raise ValueError('incomplete or duplicate seed records')
        ndcg = [r['report']['macro_ndcg'] for r in records]
        recall = [r['report']['macro_recall'] for r in records]
        if any(v is None or isinstance(v, bool) or not math.isfinite(v) for v in ndcg + recall):
            raise ValueError('ranking metrics must be finite and applicable')
        row=dict(config_id=cid, mean_ndcg=statistics.mean(ndcg), std_ndcg=statistics.stdev(ndcg),
                 mean_recall=statistics.mean(recall), std_recall=statistics.stdev(recall), seeds=records)
        for name in ('hit_rate','mrr'):
            values=[r['report'].get('macro_'+name) for r in records]
            if any(v is not None and (isinstance(v,bool) or not isinstance(v,(int,float))
                                      or not math.isfinite(v) or not 0<=v<=1) for v in values):
                raise ValueError('invalid supplementary ranking metric')
            row['mean_'+name]=statistics.mean(values) if all(v is not None for v in values) else None
            row['std_'+name]=statistics.stdev(values) if all(v is not None for v in values) else None
        table.append(row)
    return sorted(table, key=lambda r: (-r['mean_ndcg'], r['config_id']))


def _write(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(_jsonable(data), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def _gzip_write(path, data):
    with gzip.open(path, 'xt', encoding='utf-8') as stream:
        json.dump(_jsonable(data), stream, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def _read_rankings(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        data = json.load(stream)
    return [(RankedList(row['ranked']['user_id'], row['ranked']['candidate_set_id'],
                        tuple(RankedItem(**item) for item in row['ranked']['items'])),
             tuple(row['fallback_flags'])) for row in data]


def _reuse_bundle(path, as_of, users, items, record, fallback):
    with np.load(path, allow_pickle=False) as data:
        if data['users'].tolist() != list(users) or data['items'].tolist() != list(items):
            raise ValueError('reused factor mappings differ from Train')
        uf, itf = data['user_factors'], data['item_factors']
    if (uf.shape != (len(users), record['bpr']['factors'] + 1)
            or itf.shape != (len(items), uf.shape[1]) or not np.isfinite(uf).all() or not np.isfinite(itf).all()):
        raise ValueError('invalid reused factor dimensions or values')
    uf.setflags(write=False)
    itf.setflags(write=False)
    return ModelBundle('bpr', 'bpr', as_of.cutoff, as_of.snapshot_id, as_of.view_id, 'bpr',
        BprScorer(uf, itf, users, items, fallback), {**record, 'user_index': users, 'item_index': items})


def run_selection(config_path):
    config_path = Path(config_path).resolve()
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'grid_id', 'experiments_config', 'reuse_manifest', 'run_id', 'output_root'), 'selection config')
    if data['schema_version'] != '0.1' or data['grid_id'] != GRID_ID:
        raise ValueError('unsupported selection grid/config')
    if not isinstance(data['run_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
        raise ValueError('invalid selection run ID')
    root = config_root(config_path)
    target = _path(root, _path(root, data['output_root']) / data['run_id'])
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError('output must remain inside workspace')
    if target.exists():
        raise ValueError('selection output already exists; use a new run ID')
    refs = {name: _reference(root, data[name], name) for name in ('experiments_config', 'reuse_manifest')}
    pinned = {config_path: _digest(config_path), **{p: h for p, h in refs.values()}}

    def verify():
        if any(_digest(path) != digest for path, digest in pinned.items()):
            raise ValueError('pinned input or source checksum mismatch')

    verify()
    exp_path = refs['experiments_config'][0]
    exp_root = config_root(exp_path)
    exp = _load_experiments(exp_path)
    if len(exp['seeds']) != 3:
        raise ValueError('selection requires exactly three seeds')
    sub = {name: _reference(exp_root, exp[name], name) for name in ('profiles_config', 'content_config', 'bpr_config')}
    pinned.update({p: h for p, h in sub.values()})
    verify()
    profiles_path, content_path, bpr_path = (sub[name][0] for name in ('profiles_config', 'content_config', 'bpr_config'))
    base = _load_config(bpr_path)
    if base['iterations'] != 20 or base['num_threads'] != 1:
        raise ValueError('fixed P08 epochs/thread count must remain 20/1')
    if _load_band(profiles_path) != _load_band(content_path):
        raise ValueError('reference profiles and Content bands differ')
    points = grid_points()
    base_point = {k: base[k] for k in ('factors', 'regularization', 'learning_rate')}
    if base_point not in points or len({config_id(p) for p in points}) != len(points):
        raise ValueError('baseline must occur exactly once in the declared grid')
    reuse_path = refs['reuse_manifest'][0]
    reuse = json.loads(reuse_path.read_text(encoding='utf-8'))
    if (reuse['status'] != 'complete' or reuse['stage'] != 'validation' or not reuse['reproduction_matches']
            or reuse['test_labels_loaded'] or reuse['future_labels_used_by_trainers']):
        raise ValueError('reuse requires complete, matched Validation reproduction')
    source_manifest = reuse_path.parent / 'manifest.json'
    pinned[source_manifest] = reuse['outputs']['manifest.json']
    source_outcomes = reuse_path.parent / 'per_user.json'
    pinned[source_outcomes] = reuse['outputs']['per_user.json']
    verify()
    source = json.loads(source_manifest.read_text(encoding='utf-8'))
    run_config = _path(exp_root, exp['run_config'])
    pinned[run_config] = source['configs']['run_config']['sha256']
    if source['seeds'] != exp['seeds']:
        raise ValueError('reuse seeds differ')
    if any(exp[name]['sha256'] != source['configs'][name]['sha256'] for name in sub):
        raise ValueError('reuse profiles/Content/BPR config differs')
    # Strip future outcome reports before constructing any trainer callback.
    train_source = {row['seed']: row['artifacts'] for row in source['models'] if row['model'] == 'bpr'}
    context_id = source['features']['context_id']
    reused_files = {seed: reuse_path.parent / f'seed-{seed}-factors.npz' for seed in exp['seeds']}
    for seed, path in reused_files.items():
        pinned[path] = reuse['outputs'][path.name]
        if train_source[seed]['bpr'] != base:
            raise ValueError('reused seed config differs')
    source_root = Path(__file__).resolve().parents[2]
    source_names = ['src/pers/bpr_selection.py', 'src/pers/experiments.py', 'src/pers/models/bpr.py',
                    'src/pers/models/content.py', 'src/pers/profiles.py', 'src/pers/evaluation/metrics.py',
                    'src/pers/recommendation/service.py', 'src/pers/recommendation/candidates.py',
                    'src/pers/core/execution.py', 'src/pers/core/contracts.py']
    code_hashes = {name: _digest(source_root/name) for name in source_names}
    for name in source_names:
        if name in reuse['source_sha256'] and code_hashes[name] != reuse['source_sha256'][name]:
            raise ValueError('reuse source code differs; review before pooling trials')
    pinned.update({source_root/name: h for name, h in code_hashes.items()})
    verify()
    environment = _environment(source_root)
    if environment['dependencies'] != source['environment']['dependencies']:
        raise ValueError('reuse dependency versions differ; review before pooling trials')
    target.mkdir(parents=True)
    for folder in ('configs', 'factors', 'rankings'):
        (target/folder).mkdir()
    generated = {}
    for point in points:
        cid = config_id(point)
        path = target/'configs'/(cid+'.yaml')
        path.write_text(yaml.safe_dump(dict(schema_version='0.1', bpr={**base, **point}), sort_keys=False), encoding='utf-8')
        pinned[path] = _digest(path)
        generated[cid] = path
    started = datetime.now(timezone.utc)
    _write(target/'run-plan.json', dict(schema_version='0.1', status='planned', run_id=data['run_id'],
        started_at=started.isoformat(), grid_id=GRID_ID, points=points, fixed_epochs=20, num_threads=1,
        seeds=exp['seeds'], reused_point=base_point, expected_context_id=context_id,
        environment=environment, source_sha256=code_hashes,
        pinned_inputs={record_path(path, root): digest for path,digest in pinned.items()},
        note='Pre-run provenance only; completion requires manifest.json. Keep partial outputs for diagnosis.'))
    state = {}

    def train_and_score(features):
        if features.context_id != context_id:
            raise ValueError('reuse feature context differs')
        profiles = build_profiles(features.as_of, features.user_ids, profiles_path)
        _check_profiles(profiles, features.as_of)
        candidates = list(build_candidate_sets(features.as_of, features.user_ids))
        counts = {c.user_id: len(c.problem_ids) for c in candidates}
        fallback = train_content(features.as_of, profiles, content_path).scorer
        matrix, users, items = _interaction_matrix(features.as_of)
        probe = _artifacts(dict(matrix_shape=matrix.shape, matrix_nnz=matrix.nnz, user_index=users, item_index=items))
        for record in train_source.values():
            if any(record[key] != probe[key] for key in probe):
                raise ValueError('reuse Train matrix/mappings differ')
        state.update(features=features, profiles=profiles, counts=counts)
        requests = [RecommendationRequest(uid, K, {}, 'bpr') for uid in features.user_ids]
        print(f'Validation grid: {len(points)} points x 3 seeds; features ready; labels not loaded.', flush=True)
        for index, point in enumerate(points, 1):
            cid = config_id(point)
            for seed in exp['seeds']:
                verify()
                began = time.perf_counter()
                reused = point == base_point
                if reused:
                    bundle = _reuse_bundle(reused_files[seed], features.as_of, users, items, train_source[seed], fallback)
                    factor_file = reused_files[seed]
                else:
                    bundle = train_bpr(features.as_of, generated[cid], seed, fallback=fallback)
                    scorer = bundle.scorer
                    if not np.isfinite(scorer.user_factors).all() or not np.isfinite(scorer.item_factors).all():
                        raise ValueError('nonfinite trained factors')
                    factor_file = target/'factors'/f'{cid}-seed-{seed}.npz'
                    np.savez_compressed(factor_file, user_factors=scorer.user_factors, item_factors=scorer.item_factors,
                        users=np.array(sorted(scorer.user_index, key=scorer.user_index.get), dtype=str),
                        items=np.array(sorted(scorer.item_index, key=scorer.item_index.get), dtype=str))
                trained = time.perf_counter()
                results = recommend_many(requests, bundle, features.as_of, candidates)
                rank_file = target/'rankings'/f'{cid}-seed-{seed}.json.gz'
                _gzip_write(rank_file, [dict(ranked=asdict(result.ranked), fallback_flags=result.fallback_flags) for result in results])
                record = dict(config_id=cid, seed=seed, reused=reused,
                    factor=dict(path=record_path(factor_file, root), sha256=_digest(factor_file)),
                    ranking=dict(path=record_path(rank_file, root), sha256=_digest(rank_file)),
                    artifacts=_artifacts(bundle.artifacts),
                    train_or_load_seconds=trained-began, score_and_export_seconds=time.perf_counter()-trained)
                print(f'[{index}/{len(points)}] {cid} seed={seed}: {"reused" if reused else "trained"}, ranking saved.', flush=True)
                yield record
        verify()  # exhaust before guarded dispatcher loads labels

    def evaluator(records, labels):
        verify()
        # Outcome metrics from the old run are consulted here only.
        old = json.loads(source_manifest.read_text(encoding='utf-8'))
        old_reports = {r['seed']: r['report'] for r in old['models'] if r['model'] == 'bpr'}
        old_users = json.loads(source_outcomes.read_text(encoding='utf-8'))
        trials, per_user = {}, {}
        for record in records:
            rank_file = _path(root, record['ranking']['path'])
            if _digest(rank_file) != record['ranking']['sha256']:
                raise ValueError('ranking file changed')
            rows = _read_rankings(rank_file)
            report = evaluate([ranked for ranked, _ in rows], labels.labels, state['profiles'], profiles_path)
            summary = _report_summary(report)
            user_rows = _user_rows(report, state['counts'], rows)
            if record['reused']:
                if any(abs(summary[k] - old_reports[record['seed']][k]) > 1e-12 for k in ('macro_ndcg', 'macro_recall')):
                    raise ValueError('reused point metrics differ; inspect reproduction before selecting')
                reference_users = {r['user_id']: r for r in old_users[f"bpr/seed-{record['seed']}"]}
                if set(reference_users) != {r['user_id'] for r in user_rows}:
                    raise ValueError('reused user cohort differs')
                for row in user_rows:
                    old_row = reference_users[row['user_id']]
                    if any(row[k] != old_row[k] for k in ('candidate_set_id', 'positives', 'list_length', 'candidates', 'fallback_flags', 'score_sources')):
                        raise ValueError('reused candidate sets or score sources differ')
                    if [p[0] for p in row['item_gaps']] != [p[0] for p in old_row['item_gaps']]:
                        raise ValueError('reused top 10 differs')
                    for k in ('recall', 'ndcg'):
                        a, b = row[k], old_row[k]
                        if (a != b if a is None or b is None else abs(a-b) > 1e-12):
                            raise ValueError('reused per-user metrics differ')
            record.update(report=summary, fallback=_fallback_stats(rows))
            trials.setdefault(record['config_id'], []).append(record)
            per_user[f"{record['config_id']}/seed-{record['seed']}"] = user_rows
        if set(trials) != set(generated):
            raise ValueError('incomplete grid')
        table = score_trials(trials, exp['seeds'])
        _gzip_write(target/'per_user.json.gz', per_user)
        return table

    print('Preparing guarded Validation features; no Test access. Existing run outputs will not be overwritten.', flush=True)
    table = execute_validation(run_config, train_and_score, evaluator)
    verify()
    for trial in table:
        for row in trial['seeds']:
            for key in ('factor', 'ranking'):
                if _digest(_path(root, row[key]['path'])) != row[key]['sha256']:
                    raise ValueError('factor/ranking changed before publication')
    for row in table:
        row['parameters'] = _load_config(generated[row['config_id']])
    selection = dict(status='validation_candidate', g3_locked=False, config_id=table[0]['config_id'],
        parameters=table[0]['parameters'], mean_ndcg=table[0]['mean_ndcg'],
        reference_config_id=config_id(base_point),
        difference_vs_reference=table[0]['mean_ndcg']-next(r['mean_ndcg'] for r in table if r['config_id']==config_id(base_point)),
        factor_references=[dict(seed=r['seed'], **r['factor']) for r in table[0]['seeds']],
        rule='Maximum mean Validation NDCG@10 over 3 seeds; exact ties by config ID ascending; no Recall/Test tiebreak')
    _write(target/'scoreboard.json', table)
    _write(target/'selection.json', selection)
    lines = ['# Chọn cấu hình BPR trên Validation', '',
        'Giữ 20 epochs, 1 thread, ba seed; Solved và toàn bộ candidates hợp lệ. Không mở Test hoặc khóa G3.', '',
        '| Cấu hình | NDCG trung bình | SD NDCG | Recall trung bình | Hit Rate@10 trung bình | MRR@10 trung bình |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for row in table:
        first_hit=['N/A' if row['mean_'+name] is None else f"{row['mean_'+name]:.8f}" for name in ('hit_rate','mrr')]
        lines.append(f"| {row['config_id']} | {row['mean_ndcg']:.8f} | {row['std_ndcg']:.8f} | {row['mean_recall']:.8f} | "+' | '.join(first_hit)+' |')
    lines += ['', f"Ứng viên CF được chọn: `{selection['config_id']}`. Đây là kết quả chọn trên Validation, chưa là khóa G3 hoặc bằng chứng cải thiện trên Test.",
        'SD là độ lệch chuẩn mẫu giữa seed, không phải khoảng tin cậy theo user. Không gộp seed thành ensemble.',
        'Xem scoreboard.json cho từng seed, per_user.json.gz cho số liệu từng user; factors mới lưu một lần, factors tái sử dụng tham chiếu nguồn cũ.',
        'Không đổi estimator/band/fallback hoặc mở rộng lưới trong lượt này. Tất cả cấu hình đã thử đều được lưu, gồm cấu hình không chọn.']
    (target/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    features = state['features']
    verify()
    manifest = dict(schema_version='0.1', status='complete', run_id=data['run_id'], grid_id=GRID_ID,
        stage='validation', test_labels_loaded=False, future_labels_used_by_trainers=False, g3_locked=False,
        started_at=started.isoformat(), finished_at=datetime.now(timezone.utc).isoformat(),
        configs=len(points), seeds=exp['seeds'], newly_trained_runs=sum(not r['reused'] for t in table for r in t['seeds']),
        reused_runs=sum(r['reused'] for t in table for r in t['seeds']),
        context_id=features.context_id, freeze_id=features.freeze_id, snapshot_id=features.as_of.snapshot_id,
        view_id=features.as_of.view_id, cutoff=features.as_of.cutoff.isoformat(),
        candidates=_candidate_summary(state['counts']), environment=environment,
        inputs={record_path(path, root): digest for path, digest in pinned.items() if not path.is_relative_to(target)},
        source_sha256=code_hashes,
        outputs={p.relative_to(target).as_posix(): _digest(p) for p in sorted(target.rglob('*')) if p.is_file()})
    _write(target/'manifest.json', manifest)
    return target/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    print(run_selection(args.config))


if __name__ == '__main__':
    main()
