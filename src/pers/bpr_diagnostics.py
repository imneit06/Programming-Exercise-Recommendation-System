"""Fixed-config BPR reproduction. Full scores precede evaluator-only labels.

Run with ``python -m pers.bpr_diagnostics --config ...``. No epoch sweep,
hyperparameter selection or Test access. Existing Validation runner is reused.
"""
import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics

import numpy as np
import yaml

from pers.core.paths import config_root, record_path
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _digest
from pers.evaluation.metrics import K
from pers.experiments import (_load_experiments, _reference, _jsonable, _report_summary, _artifacts,
                              run_validation)


def label_ranks(candidate_ids, scores, positives):
    """Exact service order: finite score descending, missing last, ID ties.

    NaN in stored scores represents None only; Inf is always invalid.
    Complexity O(candidates * labels); no label-based candidate filtering.
    """
    scores = np.asarray(scores)
    if (list(candidate_ids) != sorted(set(candidate_ids)) or scores.shape != (len(candidate_ids),)
            or np.isinf(scores).any()):
        raise ValueError('invalid candidate/score alignment')
    positions = {pid: i for i, pid in enumerate(candidate_ids)}
    if not set(positives) <= set(positions):
        raise ValueError('positive outside candidates')
    finite = ~np.isnan(scores)
    rows = []
    for pid in positives:
        index = positions[pid]
        score = scores[index]
        if np.isnan(score):
            rank = int(finite.sum() + np.isnan(scores[:index]).sum()) + 1
        else:
            rank = int(np.count_nonzero(scores > score) + np.count_nonzero(scores[:index] == score)) + 1
        rows.append(dict(problem_id=pid, rank=rank, score=None if np.isnan(score) else float(score)))
    return rows


def _write(path, data):
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(_jsonable(data), ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def _factor_stats(array):
    if array.ndim != 2 or not np.isfinite(array).all():
        raise ValueError('nonfinite or invalid factor array')
    norms = np.linalg.norm(array.astype(np.float64), axis=1)
    return dict(shape=list(array.shape), dtype=str(array.dtype), finite=True,
                minimum=float(array.min()), maximum=float(array.max()),
                norm_median=float(np.median(norms)), norm_max=float(norms.max()),
                zero_vectors=int(np.count_nonzero(norms == 0)))


class _RecordingScorer:
    def __init__(self, scorer, observer):
        self.scorer, self.observer = scorer, observer

    def score(self, user_id, candidate_ids):
        observer = self.observer
        ids, start, end = observer.users[user_id]
        if list(ids) != candidate_ids or user_id in observer.seen:
            raise ValueError('candidate order changed or user scored twice')
        result = self.scorer.score(user_id, candidate_ids)
        if set(result) != set(candidate_ids):
            raise ValueError('scorer candidate mismatch')
        values = [result[pid][0] for pid in candidate_ids]
        if any(v is not None and not np.isfinite(v) for v in values):
            raise ValueError('nonfinite full-candidate score')
        observer.buffer[start:end] = [np.nan if v is None else v for v in values]
        observer.seen.add(user_id)
        return result


class _Diagnostics:
    def __init__(self, directory, train_reference, baseline_paths):
        # Only train metadata reaches the recording scorer. Baseline per-user
        # outcomes/metrics are parsed later, exclusively in evaluate().
        self.directory, self.train_reference, self.baseline_paths = directory, train_reference, baseline_paths
        self.factor_stats = {}

    def prepare(self, features, candidates):
        if features.context_id != self.train_reference['context_id']:
            raise ValueError('baseline feature context mismatch')
        self.directory.mkdir(parents=True)  # exclusive staging: never resume/overwrite
        self.users = {}
        offsets = [0]
        problems = sorted({pid for c in candidates for pid in c.problem_ids})
        problem_index = {pid: i for i, pid in enumerate(problems)}
        for candidate in candidates:
            ids = candidate.problem_ids
            if list(ids) != sorted(set(ids)):
                raise ValueError('candidates must be sorted and unique')
            self.users[candidate.user_id] = (ids, offsets[-1], offsets[-1] + len(ids))
            offsets.append(offsets[-1] + len(ids))
        self.total = offsets[-1]
        print(f'Diagnostics: {len(self.users)} users, {self.total} candidate pairs; labels not loaded.', flush=True)
        np.savez_compressed(self.directory / 'candidates.npz',
            users=np.array(list(self.users), dtype=str), problems=np.array(problems, dtype=str),
            offsets=np.array(offsets, dtype=np.int64),
            indices=np.fromiter((problem_index[p] for c in candidates for p in c.problem_ids),
                                dtype=np.int32, count=self.total))

    def wrap(self, bundle, label, seed):
        if label != 'bpr':
            return bundle
        scorer = bundle.scorer
        expected = self.train_reference['artifacts'][seed]
        actual = _artifacts(bundle.artifacts)
        if any(actual[key] != expected[key] for key in ('matrix_shape', 'matrix_nnz', 'user_index', 'item_index')):
            raise ValueError('baseline train matrix/mappings mismatch')
        print(f'Diagnostics seed {seed}: training finished; saving factors and recording full scores.', flush=True)
        self.factor_stats[seed] = {name: _factor_stats(getattr(scorer, name))
                                  for name in ('user_factors', 'item_factors')}
        users = sorted(scorer.user_index, key=scorer.user_index.get)
        items = sorted(scorer.item_index, key=scorer.item_index.get)
        if len(users) != scorer.user_factors.shape[0] or len(items) != scorer.item_factors.shape[0]:
            raise ValueError('factor mapping shape mismatch')
        np.savez_compressed(self.directory / f'seed-{seed}-factors.npz',
            user_factors=scorer.user_factors, item_factors=scorer.item_factors,
            users=np.array(users, dtype=str), items=np.array(items, dtype=str))
        self.buffer = np.empty(self.total, dtype=np.float64)
        self.seen = set()
        return replace(bundle, scorer=_RecordingScorer(scorer, self))

    def after_score(self, label, seed):
        if label != 'bpr':
            return
        # Service doesn't call a scorer for an empty candidate list.
        expected = {uid for uid, (ids, _, _) in self.users.items() if ids}
        if self.seen != expected:
            raise ValueError('not all candidate scores recorded')
        np.savez_compressed(self.directory / f'seed-{seed}-scores.npz', scores=self.buffer)
        del self.buffer
        print(f'Diagnostics seed {seed}: full candidate scores saved; labels not loaded.', flush=True)

    def evaluate(self, results, labels):
        baseline = json.loads(self.baseline_paths[0].read_text(encoding='utf-8'))
        baseline_users = json.loads(self.baseline_paths[1].read_text(encoding='utf-8'))
        summaries, per_user = [], {}
        for (label, seed), (report, _, rankings) in results.items():
            if label != 'bpr':
                continue
            name = f'bpr/seed-{seed}'
            old_rows = {r['user_id']: r for r in baseline_users[name]}
            if set(old_rows) != set(self.users):
                raise ValueError('baseline user cohort mismatch')
            mismatches = []
            for ranked, _ in rankings:
                old = old_rows[ranked.user_id]
                ids, start, end = self.users[ranked.user_id]
                if old['candidates'] != end - start or ranked.candidate_set_id != old['candidate_set_id']:
                    raise ValueError('baseline candidate set mismatch')
                if ([x.problem_id for x in ranked.items] != [x[0] for x in old['item_gaps']]
                        or [x.score_source for x in ranked.items] != old['score_sources']):
                    mismatches.append(ranked.user_id)
            with np.load(self.directory / f'seed-{seed}-scores.npz', allow_pickle=False) as data:
                scores = data['scores']
            bins = Counter(dict(top10=0, ranks11_100=0, ranks101_1000=0, beyond1000=0))
            details = []
            ranked_by_user = {ranked.user_id: ranked for ranked, _ in rankings}
            for labels_for_user in labels.labels:
                uid = labels_for_user.user_id
                ids, start, end = self.users[uid]
                ranks = label_ranks(ids, scores[start:end], labels_for_user.problem_ids)
                expected_hits = set(labels_for_user.problem_ids) & {
                    item.problem_id for item in ranked_by_user[uid].items}
                if {r['problem_id'] for r in ranks if r['rank'] <= K} != expected_hits:
                    raise ValueError('full rank disagrees with service top 10')
                for row in ranks:
                    rank = row['rank']
                    bins['top10' if rank <= K else 'ranks11_100' if rank <= 100
                         else 'ranks101_1000' if rank <= 1000 else 'beyond1000'] += 1
                details.append(dict(user_id=uid, candidates=end-start, labels=len(ranks), label_ranks=ranks))
            old = next(x['report'] for x in baseline['models'] if x['run'] == name)
            current = _report_summary(report)
            differences = {key: None if old[key] is None or current[key] is None
                           else current[key] - old[key] for key in ('macro_recall', 'macro_ndcg')}
            matches = all(old[key] == current[key] if differences[key] is None
                          else abs(differences[key]) <= 1e-12 for key in differences)
            per_user_mismatches = []
            for row in report.users:
                old_row = old_rows[row.user_id]
                if any((old_row[key] != getattr(row, key) if old_row[key] is None or getattr(row, key) is None
                        else abs(old_row[key] - getattr(row, key)) > 1e-12)
                       for key in ('recall', 'ndcg', 'positives', 'list_length')):
                    per_user_mismatches.append(row.user_id)
            all_ranks = [r['rank'] for user in details for r in user['label_ranks']]
            summaries.append(dict(seed=seed, top10_mismatch_users=mismatches,
                per_user_metric_mismatch_users=per_user_mismatches,
                metrics_match=matches and not per_user_mismatches,
                metric_differences=differences, report=current, factors=self.factor_stats[seed],
                positive_pairs=len(all_ranks), rank_bins=dict(bins),
                pooled_label_rank_median=statistics.median(all_ranks) if all_ranks else None,
                ranking_users=sum(bool(u['labels']) for u in details)))
            per_user[name] = details
        self.summary = dict(candidate_pairs=self.total, users=len(self.users), seeds=summaries,
            rank_definition='1-based full candidate order; score descending, None last, ID ascending ties; bins count user-problem labels',
            convergence='Not established: same fixed epoch count, no epoch sweep or convergence criterion')
        _write(self.directory / 'label-ranks.json', per_user)
        _write(self.directory / 'diagnostics-summary.json', self.summary)


def run_diagnostics(config_path):
    config_path = Path(config_path).resolve()
    config_digest = _digest(config_path)
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    names = ('experiments_config', 'baseline_manifest', 'baseline_per_user')
    _exact_keys(config, ('schema_version', *names), 'diagnostics config')
    if config['schema_version'] != '0.1':
        raise ValueError('unsupported diagnostics config')
    root = config_root(config_path)
    refs = {name: _reference(root, config[name], name) for name in names}

    def verify():
        if _digest(config_path) != config_digest:
            raise ValueError('diagnostics config checksum changed')
        for name, (path, digest) in refs.items():
            if _digest(path) != digest:
                raise ValueError(f'{name} checksum mismatch')

    verify()
    experiment_path = refs['experiments_config'][0]
    experiment = _load_experiments(experiment_path)
    baseline = json.loads(refs['baseline_manifest'][0].read_text(encoding='utf-8'))
    if baseline['stage'] != 'validation' or baseline['test_labels_loaded'] or baseline['future_labels_used_by_trainers']:
        raise ValueError('baseline must be Validation without label leakage')
    if experiment['seeds'] != baseline['seeds']:
        raise ValueError('reproduction seeds must match baseline')
    experiment_root = config_root(experiment_path)
    for key in ('profiles_config', 'content_config', 'bpr_config'):
        if experiment[key]['sha256'] != baseline['configs'][key]['sha256']:
            raise ValueError('reproduction config differs from baseline')
    if _digest(_path(experiment_root, experiment['run_config'])) != baseline['configs']['run_config']['sha256']:
        raise ValueError('reproduction run config differs from baseline')
    target = _path(experiment_root, _path(experiment_root, experiment['output_root']) / experiment['run_id'])
    if not target.resolve().is_relative_to(experiment_root.resolve()):
        raise ValueError('diagnostics output must stay inside the workspace')
    stage = target.parent / ('.' + target.name + '-diagnostics-incomplete')
    if target.exists() or stage.exists():
        raise ValueError('diagnostics run folder already exists; use a new run ID')
    source_root = Path(__file__).resolve().parents[2]
    sources = [Path(__file__).resolve(), Path(__file__).with_name('experiments.py'),
               *[source_root / p for p in ('src/pers/models/bpr.py', 'src/pers/models/content.py',
                   'src/pers/profiles.py', 'src/pers/core/contracts.py', 'src/pers/evaluation/metrics.py',
                   'src/pers/recommendation/service.py',
                   'src/pers/recommendation/candidates.py', 'src/pers/core/execution.py')]]
    source_hashes = {p.relative_to(source_root).as_posix(): _digest(p) for p in sources}
    train_reference = dict(context_id=baseline['features']['context_id'], artifacts={
        row['seed']: {key: row['artifacts'][key] for key in
                      ('matrix_shape', 'matrix_nnz', 'user_index', 'item_index')}
        for row in baseline['models'] if row['model'] == 'bpr'})
    observer = _Diagnostics(stage, train_reference,
                            (refs['baseline_manifest'][0], refs['baseline_per_user'][0]))
    manifest_path = run_validation(experiment_path, diagnostics=observer)
    verify()
    if any(_digest(source_root / name) != digest for name, digest in source_hashes.items()):
        raise ValueError('source changed during diagnostics')
    for source in stage.iterdir():
        destination = target / source.name
        if destination.exists():
            raise ValueError('diagnostics destination already exists')
        source.rename(destination)
    stage.rmdir()  # empty staging directory created by this invocation only
    lines = ['# Tái lập BPR và thứ hạng nhãn Validation', '',
             'Giữ cấu hình và số vòng lặp; không tuning, mở Test hoặc kết luận hội tụ.', '',
             '| Seed | User khác top 10 | Metrics khớp | Nhãn top 10 | 11–100 | 101–1.000 | >1.000 |',
             '| --- | ---: | --- | ---: | ---: | ---: | ---: |']
    for row in observer.summary['seeds']:
        b = row['rank_bins']
        lines.append(f"| {row['seed']} | {len(row['top10_mismatch_users'])} | {row['metrics_match']} | {b['top10']} | {b['ranks11_100']} | {b['ranks101_1000']} | {b['beyond1000']} |")
    lines += ['', 'Các nhóm thứ hạng đếm cặp user–problem dương; không phải số user. Giữ user không nhãn trong cohort.',
              'Full scores biểu diễn missing (None) bằng NaN; toàn bộ factors đã học phải hữu hạn.',
              'Lần chạy có thêm chi phí ghi/nén chẩn đoán; không so sánh runtime trực tiếp với P08.',
              'Xem diagnostics-summary.json, label-ranks.json và NPZ của từng seed; không gộp seed thành ensemble.',
              'Nếu tái lập khác P08, kiểm tra môi trường/config/hiện thực trước khi diễn giải các nhóm thứ hạng.',
              'Bảng này chưa xác định nguyên nhân chất lượng ranking và không chứng minh hội tụ.']
    (target / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    manifest = dict(schema_version='0.1', status='complete', stage='validation',
        run_id=experiment['run_id'], test_labels_loaded=False, future_labels_used_by_trainers=False,
        reproduction_matches=all(not row['top10_mismatch_users'] and row['metrics_match']
                                 for row in observer.summary['seeds']),
        completed_at=datetime.now(timezone.utc).isoformat(),
        inputs={name: dict(path=record_path(path, root), sha256=digest) for name, (path, digest) in refs.items()},
        diagnostics_config=dict(path=record_path(config_path, root), sha256=config_digest),
        source_sha256=source_hashes,
        outputs={p.name: _digest(p) for p in sorted(target.iterdir()) if p.is_file()})
    _write(target / 'diagnostics-manifest.json', manifest)
    return target / 'diagnostics-manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    print(run_diagnostics(args.config))


if __name__ == '__main__':
    main()
