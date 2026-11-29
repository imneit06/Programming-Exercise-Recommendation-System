"""Compare fixed February and May Validation rankings using replayed Practice labels."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

import yaml

from pers.core.contracts import LabelSet, utc_datetime
from pers.core.paths import config_root, resolve_path, record_path
from pers.core.provenance import _digest, _reference, source_files
from pers.data.datasets import _exact_keys
from pers.evaluation.prepared import KIND, read_user
from pers.evaluation.relevance import evaluate_stored
from pers.experiments.analysis.temporal_label_audit import _write

METRICS = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate', 'macro_mrr')
END = '2025-07-01T00:00:00Z'


def compare_rankings(may_top, february_top, may_labels, february_labels):
    if set(may_labels) != set(february_labels):
        raise ValueError('Validation cohort differs between windows')
    common = {user for user in may_labels if may_labels[user] and february_labels[user]}
    if not common:
        raise ValueError('no common users with labels')

    def evaluate(top, labels, users=None):
        result = evaluate_stored(top, labels, users)
        del result['per_user']
        return result

    return dict(common_users=len(common),
                may_full=evaluate(may_top, may_labels),
                february_full=evaluate(february_top, february_labels),
                may_common=evaluate(may_top, may_labels, common),
                february_common=evaluate(february_top, february_labels, common))


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _pin(path, expected, pins):
    digest = _digest(path)
    if expected is not None and digest != expected:
        raise ValueError(f'input checksum mismatch: {path.name}')
    pins[path] = digest
    return path


def _labels(path, cutoff, cohort, expected_counts, pins):
    manifest = _read(path)
    if (manifest.get('status') != 'complete' or manifest.get('artifact_kind') != KIND
            or manifest.get('test_labels_loaded') is not False
            or _digest(cohort) != manifest.get('identity_replay', {}).get('cohort_sha256')
            or manifest['identity_replay'].get('policy') != 'verified-acmsguru-problemset-index-v1'
            or utc_datetime(manifest['config']['window_end'], 'window_end') != utc_datetime(END, 'end')):
        raise ValueError('expected completed Validation labels with acmsguru replay')
    directory = path.parent
    summary = _read(_pin(directory/'summary.json', manifest['outputs']['summary.json'], pins))
    if utc_datetime(summary['cutoff'], 'cutoff') != cutoff:
        raise ValueError('prepared label cutoff mismatch')
    labels = {}
    for user in _read(cohort)['user_ids']:
        relative = f'solved/{user}.json.gz'
        _pin(directory/relative, manifest['outputs'][relative], pins)
        label = LabelSet(**read_user(directory, 'solved', user))
        if label.user_id != user or label.cutoff != cutoff or label.window_end != utc_datetime(END, 'end'):
            raise ValueError('label scope mismatch')
        labels[user] = label
    if (sum(bool(r.problem_ids) for r in labels.values()),
            sum(len(r.problem_ids) for r in labels.values())) != expected_counts:
        raise ValueError('replayed label counts differ from verified Validation audit')
    return labels, summary['view_id']


def _rankings(path, cutoff, view_id, labels, pins):
    manifest = _read(path)
    features = manifest['features']
    if (manifest['stage'] != 'validation' or manifest['test_labels_loaded'] is not False
            or features['view_id'] != view_id or utc_datetime(features['cutoff'], 'cutoff') != cutoff
            or features['users'] != len(labels)):
        raise ValueError('ranking scope differs from prepared Validation')
    path = _pin(path.parent/'rankings.json', manifest['outputs']['rankings.json'], pins)
    rankings = _read(path)
    runs = {}
    for model in manifest['models']:
        key = model['model'], model['seed']
        rows = rankings[model['run']]
        if key in runs or len(rows) != len(labels) or {row['user_id'] for row in rows} != set(labels):
            raise ValueError('duplicate ranking run or mismatched cohort')
        if any(row['candidate_set_id'] != labels[row['user_id']].candidate_set_id for row in rows):
            raise ValueError('rankings and replayed labels refer to different candidate sets')
        runs[key] = [(row['user_id'], tuple(item['problem_id'] for item in row['items'])) for row in rows]
    return runs


def run_comparison(path):
    path = Path(path).resolve()
    root = config_root(path)
    config = yaml.safe_load(path.read_bytes())
    keys = ('cohort', 'february_labels', 'february_run', 'may_main_run', 'may_cf_run')
    _exact_keys(config, ('schema_version', *keys, 'may_labels', 'output'), 'window comparison config')
    if config['schema_version'] != '0.1':
        raise ValueError('unsupported window comparison config')
    out = resolve_path(root, config['output'])
    if out.exists() or not out.is_relative_to(root):
        raise ValueError('comparison requires a new output directory inside the workspace')
    pins = {path: _digest(path)}
    sources = {p: _digest(p) for p in source_files()}
    refs = {key: _pin(*_reference(root, config[key], key), pins) for key in keys}
    may_path = _pin(resolve_path(root, config['may_labels']), None, pins)
    may_cutoff = utc_datetime('2025-05-01T00:00:00Z', 'May cutoff')
    feb_cutoff = utc_datetime('2025-02-01T00:00:00Z', 'February cutoff')
    may, may_view = _labels(may_path, may_cutoff, refs['cohort'], (277, 5007), pins)
    feb, feb_view = _labels(refs['february_labels'], feb_cutoff, refs['cohort'], (419, 13449), pins)
    may_top = _rankings(refs['may_main_run'], may_cutoff, may_view, may, pins)
    may_cf = _rankings(refs['may_cf_run'], may_cutoff, may_view, may, pins)
    if set(may_top) & set(may_cf):
        raise ValueError('May ranking runs overlap')
    may_top.update(may_cf)
    feb_top = _rankings(refs['february_run'], feb_cutoff, feb_view, feb, pins)
    expected = {('popularity', None), ('content', None), ('itemknn', None)}
    expected.update((model, seed) for model in ('bpr', 'hybrid', 'als') for seed in (0, 1, 2))
    if set(feb_top) != expected or set(may_top) != expected:
        raise ValueError('expected the same six models and seeds in both windows')
    labels = lambda rows: {user: label.problem_ids for user, label in rows.items()}
    may_labels, feb_labels = labels(may), labels(feb)
    per_model = defaultdict(list)
    for (model, seed), top in may_top.items():
        results = compare_rankings(top, feb_top[model, seed], may_labels, feb_labels)
        if results['common_users'] != 268:
            raise ValueError('common labelled cohort differs from the verified 268 users')
        per_model[model].append(dict(seed=seed, **results))
    scopes = ('may_full', 'february_full', 'may_common', 'february_common')
    metrics = {}
    for model, runs in per_model.items():
        metrics[model] = {scope: {metric: statistics.mean(r[scope][metric] for r in runs)
                                 for metric in METRICS} for scope in scopes}
    summary = dict(common_users=268, may_users=277, february_users=419, ground_truth='solved',
                   metrics=metrics, per_seed=dict(per_model))
    for p, digest in {**pins, **sources}.items():
        if _digest(p) != digest:
            raise ValueError('comparison input or source changed')
    out.mkdir(parents=True)
    _write(out/'summary.json', summary)
    lines = ['# So sánh temporal Validation trên rankings đã lưu', '',
             'Solved sau xử lý acmsguru. So sánh riêng nhóm có nhãn của từng cửa sổ và 268 user chung.', '']
    for title, left, right in [('Toàn bộ user có nhãn', 'may_full', 'february_full'),
                                ('268 user chung', 'may_common', 'february_common')]:
        lines += [f'## {title}', '', '| Mô hình | R@10 tháng 5–6 | R@10 tháng 2–6 | NDCG@10 tháng 5–6 | NDCG@10 tháng 2–6 |',
                  '| --- | ---: | ---: | ---: | ---: |']
        for model, vals in metrics.items():
            lines.append(f"| {model} | {vals[left]['macro_recall']:.4%} | {vals[right]['macro_recall']:.4%} | "
                         f"{vals[left]['macro_ndcg']:.6f} | {vals[right]['macro_ndcg']:.6f} |")
        lines.append('')
    (out/'report.md').write_text('\n'.join(lines), encoding='utf-8')
    _write(out/'manifest.json', dict(status='complete', stage='validation', test_labels_loaded=False,
        new_training_runs=0, inputs={record_path(p,root):h for p,h in pins.items()},
        source_checksums={record_path(p, root): h for p,h in sources.items()},
        outputs={p.name:_digest(p) for p in out.iterdir()}))
    return out/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    args = parser.parse_args()
    print(f'Complete: {run_comparison(args.config)}')


if __name__ == '__main__':
    main()
