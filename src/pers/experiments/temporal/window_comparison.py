"""Compare the locked cf5000 Test rankings over four and six months, then with cf1000."""

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import statistics

import yaml

from pers.core.paths import record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.evaluation.relevance import evaluate_stored
from pers.evaluation.temporal_test_audit import _build_records, _prepare
from pers.recommendation.candidates import build_candidate_sets


KS = (10, 20, 50)
TRUTHS = ('solved', 'attempted')
METRICS = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate', 'macro_mrr')


def labelled_overlap(left, right):
    return {user for user in left.keys() & right.keys() if left[user] and right[user]}


def ranking_ids(rows, labels):
    result = {}
    for row in rows:
        user = row['user_id']
        problems = tuple(item['problem_id'] for item in row['items'])
        if (user in result or user not in labels
                or row['candidate_set_id'] != labels[user]['solved']['candidate_set_id']
                or len(problems) > 50 or len(set(problems)) != len(problems)):
            raise ValueError('saved ranking differs from the Test candidate contract')
        result[user] = problems
    if result.keys() != labels.keys():
        raise ValueError('saved ranking differs from the Test cohort')
    return result


def score(rankings, models, labels, users=None):
    reports = defaultdict(list)
    for run, by_user in rankings.items():
        for k in KS:
            report = evaluate_stored(((uid, ids[:k]) for uid, ids in by_user.items()), labels, users, k=k)
            reports[models[run], k].append(report)
    result = defaultdict(dict)
    for (model, k), rows in reports.items():
        counts = {key: rows[0][key] for key in ('users_evaluated', 'ranking_users', 'total_positives')}
        metrics = {}
        for key in METRICS:
            values = [row[key] for row in rows if row[key] is not None]
            metrics[key] = statistics.mean(values) if values else None
            metrics[key + '_sd'] = statistics.stdev(values) if len(values) > 1 else None
        result[model][k] = {**counts, **metrics}
    return dict(result)


def _read_json(path):
    with (gzip.open if path.suffix == '.gz' else open)(path, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def _pin(root, ref, pins):
    path, digest = _reference(root, ref, 'Test input')
    if _digest(path) != digest:
        raise ValueError(f'Test input checksum mismatch: {path.name}')
    pins[path] = digest
    return path


def _load_original(root, dataset, pins):
    recipe = root / 'configs' / 'protocols' / f'{dataset}-historical-v2' / 'test-run.yaml'
    pins[recipe] = _digest(recipe)
    config = yaml.safe_load(recipe.read_text(encoding='utf-8'))
    audit_config = _pin(root, config['audit_config'], pins)
    prepared = _prepare(audit_config, require_new_output=False)
    _, audit_pins, _, view, _, end, users, _, lock_path, audit_output = prepared
    pins.update(audit_pins)
    audit_path = _pin(root, config['audit_manifest'], pins)
    audit = _read_json(audit_path)
    if (audit_path.parent != audit_output or audit['status'] != 'complete'
            or audit['g3_lock_sha256'] != pins[lock_path] or audit['view_id'] != view.view_id
            or audit['window_end'] != end.isoformat()):
        raise ValueError('original Test audit differs from its locked view')
    labels_path = _pin(root, {'path': record_path(audit_output / 'labels.json.gz', root),
                              'sha256': audit['outputs']['labels.json.gz']}, pins)
    run_dir = resolve_output(root, config['output'])
    manifest_path = run_dir / 'manifest.json'
    pins[manifest_path] = _digest(manifest_path)
    manifest = _read_json(manifest_path)
    if (manifest['status'] != 'complete' or manifest['artifact_kind'] != 'temporal_test_evaluation'
            or manifest['view_id'] != view.view_id or manifest['refit_cutoff'] != view.cutoff.isoformat()
            or manifest['window_end'] != end.isoformat()
            or manifest['label_payload_sha256'] != pins[labels_path]
            or manifest['inputs'].get(record_path(lock_path, root)) != pins[lock_path]):
        raise ValueError('original Test rankings differ from their locked view or label audit')
    ranking_path = _pin(root, {'path': record_path(run_dir / 'rankings-top50.json.gz', root),
                               'sha256': manifest['outputs']['rankings-top50.json.gz']}, pins)
    labels = _read_json(labels_path)
    if labels.keys() != set(users):
        raise ValueError('original labels differ from the frozen cohort')
    models = {row['run']: row['model'] for row in manifest['models']}
    payload = _read_json(ranking_path)
    if payload.keys() != models.keys():
        raise ValueError('saved ranking runs differ from their Test manifest')
    rankings = {}
    while payload:
        name, rows = payload.popitem()
        rankings[name] = ranking_ids(rows, labels)
    return prepared, labels, rankings, models


def _labels(records, truth):
    return {uid: tuple(branch[truth]['problem_ids']) for uid, branch in records.items()}


def _check_short_labels(four, six, end):
    if four.keys() != six.keys():
        raise ValueError('shortened Test changed the frozen cohort')
    for uid, branches in four.items():
        for truth in TRUTHS:
            short, original = branches[truth], six[uid][truth]
            if (short['candidate_set_id'] != original['candidate_set_id']
                    or short['window_end'] != end.isoformat()
                    or not set(short['problem_ids']) <= set(original['problem_ids'])
                    or not set(short['sensitivity_problem_ids']) <= set(original['sensitivity_problem_ids'])):
                raise ValueError('shortened labels differ from the original candidate set or are not a subset')


def _compare(short, six, one, ranked_5k, ranked_1k, models_5k, models_1k):
    reports = {}
    for truth in TRUTHS:
        four, long, other = (_labels(records, truth) for records in (short, six, one))
        same_window_users = labelled_overlap(four, other)
        same_cohort_users = labelled_overlap(four, long)
        reports[truth] = {
            'window_all': {'four': score(ranked_5k, models_5k, four),
                           'six': score(ranked_5k, models_5k, long)},
            'window_common_labelled': {'four': score(ranked_5k, models_5k, four, same_cohort_users),
                                       'six': score(ranked_5k, models_5k, long, same_cohort_users)},
            'dataset_all': {'cf1000': score(ranked_1k, models_1k, other),
                            'cf5000': score(ranked_5k, models_5k, four)},
            'dataset_common_labelled': {'cf1000': score(ranked_1k, models_1k, other, same_window_users),
                                        'cf5000': score(ranked_5k, models_5k, four, same_window_users)},
            'common_labelled_with_equal_labels': sum(set(four[u]) == set(other[u]) for u in same_window_users),
        }
    return reports


def _report(reports, shared, equal_candidates):
    lines = ['# Đối chiếu Test Temporal v2 sau Test', '',
             'Cutoff chung 01/07/2025 UTC. Cửa sổ 4 tháng kết thúc trước 01/11/2025, '
             'cửa sổ 6 tháng kết thúc trước 01/01/2026.', '',
             f'Có {shared} user chung giữa hai bộ, {equal_candidates} có cùng tập ứng viên chính. '
             'Hai bộ dùng cấu hình riêng. Kết quả mô tả chênh lệch giữa các lượt đã khóa.', '']
    for truth, sections in reports.items():
        lines.extend([f'## {truth.title()}', '',
                      f"User chung có nhãn ở cả hai bộ và có cùng tập nhãn: {sections['common_labelled_with_equal_labels']}.", ''])
        for name, title in (
            ('window_all', 'Bộ 5.000, bốn và sáu tháng trên toàn cohort'),
            ('window_common_labelled', 'Bộ 5.000, user có nhãn ở cả hai cửa sổ'),
            ('dataset_all', 'Hai bộ, bốn tháng trên toàn cohort'),
            ('dataset_common_labelled', 'Hai bộ, user chung có nhãn ở cả hai bộ'),
        ):
            (left_name, left), (right_name, right) = sections[name].items()
            lines.extend([f'### {title}', '',
                          f'Số hiển thị theo thứ tự **{left_name} → {right_name}**. '
                          'Delta NDCG bằng giá trị bên phải trừ bên trái.', '',
                          '| Mô hình | K | User có nhãn | Nhãn | Recall | NDCG | Delta NDCG |',
                          '| --- | ---: | ---: | ---: | ---: | ---: | ---: |'])
            for model in sorted(left.keys() & right.keys()):
                for k, first in left[model].items():
                    second = right[model][k]
                    pairs = []
                    for key in ('ranking_users', 'total_positives', 'macro_recall', 'macro_ndcg'):
                        values = ['N/A' if row[key] is None else f'{row[key]:.5f}' if isinstance(row[key], float)
                                  else str(row[key]) for row in (first, second)]
                        pairs.append(' → '.join(values))
                    a, b = first['macro_ndcg'], second['macro_ndcg']
                    delta = 'N/A' if a is None or b is None else f'{b - a:+.5f}'
                    lines.append('| ' + ' | '.join([model, str(k), *pairs, delta]) + ' |')
            lines.append('')
    return '\n'.join(lines)


def run(root, output):
    output = resolve_output(root, output)
    if not output.is_relative_to(root / 'output') or output.exists():
        raise ValueError('comparison output must be new and inside output/')
    pins = {path: _digest(path) for path in source_files()}
    prepared_1k, labels_1k, rankings_1k, models_1k = _load_original(root, 'cf1000', pins)
    prepared_5k, labels_5k, rankings_5k, models_5k = _load_original(root, 'cf5000', pins)
    _, _, frozen, view, snapshot, end, users, policy, _, _ = prepared_5k
    short_view, short_end = prepared_1k[3], prepared_1k[5]
    if short_view.cutoff != view.cutoff or not view.cutoff < short_end < end:
        raise ValueError('expected the same Test cutoff and a shorter cf1000 window')
    print('Rebuilding the short-window labels from the locked cf5000 evidence.', flush=True)
    short, audit = _build_records(root, frozen, view, snapshot, end, users, policy, label_end=short_end)
    if audit['failures']:
        raise ValueError(f'short-window labels require review: {audit["failures"]}')
    _check_short_labels(short, labels_5k, short_end)
    shared = sorted(short.keys() & labels_1k.keys())
    equal_candidates = sum(
        left.problem_ids == right.problem_ids
        for left, right in zip(build_candidate_sets(short_view, shared), build_candidate_sets(view, shared), strict=True))
    reports = _compare(short, labels_5k, labels_1k, rankings_5k, rankings_1k, models_5k, models_1k)
    for path, digest in pins.items():
        if _digest(path) != digest:
            raise ValueError(f'input changed during comparison: {path.name}')
    output.mkdir(parents=True)
    summary = dict(cutoff=view.cutoff.isoformat(), short_end=short_end.isoformat(), full_end=end.isoformat(),
                   short_audit=audit, shared_users=len(shared), shared_equal_candidates=equal_candidates, reports=reports)
    (output / 'top-k-summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    (output / 'top-k-report.md').write_text(_report(reports, len(shared), equal_candidates), encoding='utf-8')
    manifest = dict(status='complete', artifact_kind='post_test_window_comparison', training_runs=0,
                    scoring_runs=0, ks=KS, environment=_environment(root),
                    inputs={record_path(path, root): digest for path, digest in pins.items()},
                    outputs={path.name: _digest(path) for path in output.iterdir()})
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return output / 'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(run(Path(__file__).resolve().parents[4], args.output), flush=True)


if __name__ == '__main__':
    main()
