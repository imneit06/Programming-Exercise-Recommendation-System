"""Describe original/expansion cohorts in stored Validation results; no training or Test access."""
import argparse
from dataclasses import fields
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from pers.core.provenance import source_root as _source_root, source_files
import re
import statistics

import numpy as np
import yaml

from pers.core.contracts import MAX_RECOMMENDATIONS, UserEvaluation
from pers.core.paths import config_root, record_path, resolve_output
from pers.data.datasets import _exact_keys, _path
from pers.core.provenance import _digest
from pers.evaluation.metrics import GAP_QUANTILES
from pers.core.provenance import _environment, _reference

TRUTHS = ('solved', 'attempted')
METRICS = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate', 'macro_mrr', 'macro_band_ratio', 'gap_mean')
IDENTITY = ('context_id', 'freeze_id', 'protocol_version', 'snapshot_id', 'view_id', 'cutoff',
            'observed_through', 'policy_versions', 'users')


def _read(path):
    def invalid(value):
        raise ValueError('nonfinite JSON: '+value)
    return json.loads(path.read_text(encoding='utf-8'), parse_constant=invalid)


def _equal(actual, expected):
    if isinstance(expected, dict):
        return (isinstance(actual, dict) and set(actual) == set(expected)
                and all(_equal(actual[k], v) for k, v in expected.items()))
    if expected is None or isinstance(expected, (str, bool)):
        return actual == expected
    if isinstance(expected, (int, float)):
        return isinstance(actual, (int, float)) and math.isfinite(actual) and math.isclose(actual, expected, abs_tol=1e-10, rel_tol=1e-10)
    return actual == expected


def _mean(values):
    values = list(values)
    return statistics.fmean(values) if values else None


def _rows(rows, users, band):
    optional = {'hit', 'reciprocal_rank'}
    required = {f.name for f in fields(UserEvaluation)} - optional
    extra = {'candidates', 'fallback_flags', 'score_sources'}
    result = {}
    for row in rows:
        present_optional = (set(row) if isinstance(row,dict) else set()) & optional
        _exact_keys(row, required | extra | present_optional, 'stored per-user evaluation')
        user = UserEvaluation(**{name: row[name] for name in required | present_optional})
        if user.user_id in result or user.user_id not in users:
            raise ValueError('duplicate or unknown user in stored results')
        if (user.list_length > MAX_RECOMMENDATIONS or len({p for p, _ in user.item_gaps}) != user.list_length
                or type(row['candidates']) is not int or row['candidates'] < user.list_length):
            raise ValueError('invalid stored candidates/ranking length')
        for name in ('fallback_flags', 'score_sources'):
            if not isinstance(row[name], list) or any(not isinstance(v, str) or not v for v in row[name]):
                raise ValueError('invalid score provenance')
        if len(row['score_sources']) != user.list_length:
            raise ValueError('score provenance length mismatch')
        if user.positives:
            if user.precision is None:
                raise ValueError('Precision required for stored dual results')
            hits = user.precision * MAX_RECOMMENDATIONS
            if (not math.isclose(hits, round(hits), abs_tol=1e-9)
                    or not math.isclose(user.recall * user.positives, hits, abs_tol=1e-9)
                    or (user.ndcg > 0) != (hits > 0)):
                raise ValueError('inconsistent stored ranking metrics')
        gaps = [g for _, g in user.item_gaps if g is not None]
        ratio = sum(band[0] <= gap <= band[1] for gap in gaps)/len(gaps) if gaps else None
        if not _equal(ratio, user.band_ratio):
            raise ValueError('stored band ratio differs from item gaps')
        result[user.user_id] = row
    if set(result) != users:
        raise ValueError('missing stored users; full cohort required')
    return result


def aggregate(rows, band):
    """Reaggregate stored evaluator records; ranking macros use only positive-label users."""
    rows = list(rows)
    labelled = [r for r in rows if r['positives']]
    valid_ratio = [r for r in rows if r['band_ratio'] is not None]
    gaps = [g for r in rows for _, g in r['item_gaps'] if g is not None]
    result = dict(k=MAX_RECOMMENDATIONS, challenge_band_low=band[0], challenge_band_high=band[1],
        users_evaluated=len(rows), ranking_users=len(labelled), users_without_labels=len(rows)-len(labelled),
        total_positives=sum(r['positives'] for r in rows),
        macro_precision=_mean(r['precision'] for r in labelled), macro_recall=_mean(r['recall'] for r in labelled),
        macro_hit_rate=_mean(float(r['recall']>0) for r in labelled),
        macro_mrr=_mean(r['reciprocal_rank'] for r in labelled)
            if all(r.get('reciprocal_rank') is not None for r in labelled) else None,
        macro_ndcg=_mean(r['ndcg'] for r in labelled), band_ratio_users=len(valid_ratio),
        users_with_na_ratio=len(rows)-len(valid_ratio), macro_band_ratio=_mean(r['band_ratio'] for r in valid_ratio),
        gap_mean=_mean(gaps), gap_quantiles={str(q): float(np.quantile(gaps, q)) for q in GAP_QUANTILES} if gaps else None,
        total_items=sum(r['list_length'] for r in rows), valid_items=len(gaps),
        missing_items=sum(r['missing_items'] for r in rows), uncertain_items=sum(r['uncertain_items'] for r in rows),
        short_lists=sum(r['list_length'] < MAX_RECOMMENDATIONS for r in rows),
        label_coverage=len(labelled)/len(rows) if rows else None,
        positives_per_labelled_user=sum(r['positives'] for r in rows)/len(labelled) if labelled else None,
        users_with_fallback=sum(bool(r['fallback_flags']) for r in rows),
        candidates_mean=_mean(r['candidates'] for r in rows))
    return result


def _report(summary):
    def fmt(value):
        return 'N/A' if value is None else f'{value:.6f}'
    def metric(row, name):
        value = row['metrics'][name]
        return fmt(value['mean']) + (' ± '+fmt(value['std']) if value['std'] is not None else '')
    lines = ['# Phân tích cohort trên cùng run 5.000', '',
        'Nhóm original lấy toàn bộ IDs trong frozen cohort gốc; expansion là phần còn lại, không lọc theo nhãn.',
        'Giữ nguyên rankings/candidates/nhãn đã lưu. Không train, rescore, tuning hoặc mở Test.',
        'Macro ranking tính trên user có nhãn của từng nhóm/ground truth; Precision@10 = hits/10.',
        'Mean ± SD giữa seed là độ lệch chuẩn mẫu, không phải CI theo user hoặc ensemble.', '',
        '| Ground truth | Nhóm | User | Có nhãn | Tỷ lệ có nhãn | Cặp nhãn |',
        '| --- | --- | ---: | ---: | ---: | ---: |']
    for row in summary['coverage']:
        m = row['metrics']
        lines.append(f"| {row['relevance'].title()} | {row['group']} | {m['users_evaluated']} | {m['ranking_users']} | {m['label_coverage']:.2%} | {m['total_positives']} |")
    for truth in TRUTHS:
        lines += ['', '## '+truth.title(), '',
            '| Model | Nhóm | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band Ratio | Mean Gap |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for row in summary['aggregates']:
            if row['relevance'] == truth:
                lines.append('| '+row['model']+' | '+row['group']+' | '+
                    ' | '.join(metric(row, name) for name in METRICS)+' |')
    lines += ['', '## Giới hạn và cách đọc', '',
        'Kết quả all được replay khớp từng manifest nguồn trước khi tách nhóm. Summary lưu riêng từng seed và mẫu số.',
        'So original và expansion chỉ mô tả hai nhóm trong cùng run 5.000. Không chứng minh tác động nhân quả của tăng dữ liệu,',
        'không thay kết quả toàn cohort và chưa đối chiếu thay đổi lịch sử/nhãn với run 1.000.',
        'Nhóm không có nhãn có Precision/Recall/NDCG/Hit Rate/MRR N/A; vẫn giữ mọi user khi báo coverage và challenge.',
        'Hit Rate dùng any-hit; MRR chỉ dùng first hit. Legacy không có reciprocal_rank được báo MRR N/A, không suy từ Recall/NDCG.', '']
    return '\n'.join(lines)


def run_analysis(config_path):
    config_path = Path(config_path).resolve()
    config_hash = _digest(config_path)
    spec = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    _exact_keys(spec, ('schema_version', 'run_id', 'output_root', 'freeze_id', 'original_cohort',
                       'full_cohort', 'expected_users', 'sources'), 'cohort analysis config')
    if spec['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(spec['run_id'])):
        raise ValueError('invalid cohort analysis version/run ID')
    root = config_root(config_path)
    target = resolve_output(root, Path(spec['output_root']) / spec['run_id'])
    allowed = [root/'output/validation', *(root/'output'/dataset/'temporal/validation/analyses'
               for dataset in ('cf1000', 'cf5000'))]
    if not any(target.is_relative_to(directory) for directory in allowed):
        raise ValueError('analysis output must remain inside a temporal Validation directory')
    if target.exists():
        raise ValueError('analysis output already exists')
    pins = {config_path: config_hash}
    def load(reference):
        path, digest = _reference(root, reference, 'analysis input')
        if path in pins and pins[path] != digest:
            raise ValueError('conflicting input checksums')
        pins[path] = digest
        if _digest(path) != digest:
            raise ValueError('input checksum mismatch: '+str(path))
        return path, _read(path)
    def users(reference):
        _, body = load(reference)
        _exact_keys(body, ('schema_version', 'cohort_id', 'user_ids', 'selection_basis'), 'frozen cohort')
        ids = body['user_ids']
        if (body['schema_version'] != '0.1' or not isinstance(ids, list) or
                any(not isinstance(uid, str) or not uid for uid in ids) or len(set(ids)) != len(ids)):
            raise ValueError('invalid frozen cohort IDs')
        return set(ids)
    full, original = users(spec['full_cohort']), users(spec['original_cohort'])
    if not original <= full:
        raise ValueError('original cohort must be a subset of full cohort')
    groups = dict(all=full, original=original, expansion=full-original)
    expected = spec['expected_users']
    if (not isinstance(expected, dict) or set(expected) != set(groups)
            or any(type(expected[k]) is not int or expected[k] < 1 or expected[k] != len(v) for k, v in groups.items())):
        raise ValueError('cohort sizes differ from declared full/original/expansion counts')
    if not isinstance(spec['sources'], list) or not spec['sources']:
        raise ValueError('source manifests required')
    started = datetime.now(timezone.utc).isoformat()
    environment = _environment(_source_root())
    code_root = _source_root()/'src/pers'
    sources = {p: _digest(p) for p in code_root.rglob('*.py')}
    lock = _source_root()/'uv.lock'
    if lock.exists():
        sources[lock] = _digest(lock)
    def verify():
        if any(_digest(p) != h for p, h in {**pins, **sources}.items()):
            raise ValueError('analysis input/source changed before publication')
    trials, seen_runs, names = [], set(), set()
    identity = reference_configs = reference_band = None
    label_counts = {}
    ranking_facts = {}
    for source in spec['sources']:
        _exact_keys(source, ('name', 'manifest'), 'analysis source')
        if not isinstance(source['name'], str) or not source['name'] or source['name'] in names:
            raise ValueError('unique source names required')
        names.add(source['name'])
        path, body = load(source['manifest'])
        if target.is_relative_to(path.parent):
            raise ValueError('analysis cannot write inside a published source run')
        if (body.get('stage') != 'validation' or body.get('test_labels_loaded') is not False
                or body.get('future_labels_used_by_trainers') is not False or body.get('k') != MAX_RECOMMENDATIONS):
            raise ValueError('only guarded Validation publications are supported')
        seeds = body.get('seeds')
        if (not isinstance(seeds, list) or len(seeds) != 3 or
                any(type(seed) is not int or seed < 0 for seed in seeds) or len(set(seeds)) != 3):
            raise ValueError('source must declare three distinct non-negative seeds')
        current = {key: body['features'][key] for key in IDENTITY}
        if current['freeze_id'] != spec['freeze_id'] or current['users'] != len(full):
            raise ValueError('source freeze/cohort mismatch')
        configs = {key: body['configs'][key]['sha256'] for key in ('profiles_config', 'content_config')}
        if identity is not None and (current != identity or configs != reference_configs):
            raise ValueError('source feature context/reference configs differ')
        identity, reference_configs = current, configs
        _, dual = load(dict(path=str(path.parent/'dual_per_user.json'), sha256=body['outputs']['dual_per_user.json']))
        _exact_keys(dual, TRUTHS, 'stored relevance branches')
        run_names = {model['run'] for model in body['models']}
        if any(set(dual[truth]) != run_names for truth in TRUTHS):
            raise ValueError('stored run names differ from manifest')
        for model in body['models']:
            family, seed, run = model['model'], model['seed'], model['run']
            if (family not in ('popularity', 'content', 'bpr') or (family, seed) in seen_runs
                    or (family == 'bpr' and (type(seed) is not int or seed not in seeds))
                    or (family != 'bpr' and seed is not None)
                    or run != (family if seed is None else f'{family}/seed-{seed}')):
                raise ValueError('invalid or duplicate main-model run')
            seen_runs.add((family, seed))
            _exact_keys(model['reports'], TRUTHS, 'source reports')
            if 'report' in model and model['report'] != model['reports']['solved']:
                raise ValueError('legacy Solved report differs from dual report')
            for truth in TRUTHS:
                parent = model['reports'][truth]
                band = (parent['challenge_band_low'], parent['challenge_band_high'])
                if (not all(type(v) in (int, float) and math.isfinite(v) for v in band) or band[0] > band[1]
                        or (reference_band is not None and band != reference_band)):
                    raise ValueError('common finite reference band required')
                reference_band = band
                rows = _rows(dual[truth][run], full, band)
                counts = {uid: row['positives'] for uid, row in rows.items()}
                if truth in label_counts and counts != label_counts[truth]:
                    raise ValueError('positive counts differ between model runs')
                label_counts[truth] = counts
                for uid, row in rows.items():
                    key = (source['name'], run, uid)
                    facts = {k: row[k] for k in ('candidate_set_id', 'candidates', 'item_gaps', 'score_sources', 'fallback_flags')}
                    if key in ranking_facts and facts != ranking_facts[key]:
                        raise ValueError('fixed ranking facts differ between ground truths')
                    ranking_facts[key] = facts
                totals = aggregate(rows.values(), band)
                if not set(parent) <= set(totals) or not _equal({key: totals[key] for key in parent}, parent):
                    raise ValueError('all-user replay differs from source report')
                for group, ids in groups.items():
                    trials.append(dict(source=source['name'], model=family, seed=seed, run=run, relevance=truth,
                        group=group, metrics=aggregate((rows[uid] for uid in sorted(ids)), band)))
        del dual
    if ({family for family, _ in seen_runs} != {'popularity', 'content', 'bpr'}
            or len([seed for family, seed in seen_runs if family == 'bpr']) != 3):
        raise ValueError('three main models and exactly three BPR seeds required')
    aggregates = []
    for truth in TRUTHS:
        for family in ('popularity', 'content', 'bpr'):
            for group in groups:
                records = [r for r in trials if (r['relevance'], r['model'], r['group']) == (truth, family, group)]
                metrics = {}
                for metric in METRICS:
                    values = [r['metrics'][metric] for r in records if r['metrics'][metric] is not None]
                    metrics[metric] = dict(mean=_mean(values), std=statistics.stdev(values) if len(values)>1 else None,
                        applicable_runs=len(values), total_runs=len(records))
                aggregates.append(dict(relevance=truth, model=family, group=group, metrics=metrics))
    coverage = [dict(relevance=t, group=g, metrics=next(r['metrics'] for r in trials if
        (r['relevance'], r['group'], r['model']) == (t, g, 'popularity'))) for t in TRUTHS for g in groups]
    summary = dict(schema_version='0.1', groups={k: len(v) for k, v in groups.items()},
        context=identity, coverage=coverage, trials=trials, aggregates=aggregates)
    verify()
    target.mkdir(parents=True)
    for name, text in [('summary.json', json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)+'\n'),
                       ('report.md', _report(summary))]:
        with (target/name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
    verify()
    manifest = dict(schema_version='0.1', artifact_kind='validation_cohort_analysis', status='complete',
        run_id=spec['run_id'], stage='validation', test_labels_loaded=False, models_fitted=False, rankings_changed=False,
        started_at=started, finished_at=datetime.now(timezone.utc).isoformat(), environment=environment,
        context=identity, groups=summary['groups'], inputs={record_path(p, root): h for p, h in pins.items()},
        source_checksums={record_path(p, root): h for p, h in sources.items()},
        outputs={name: _digest(target/name) for name in ('summary.json', 'report.md')})
    with (target/'manifest.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    return target/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    print(run_analysis(args.config))


if __name__ == '__main__':
    main()
