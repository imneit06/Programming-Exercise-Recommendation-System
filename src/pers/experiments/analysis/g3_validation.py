"""Replay fixed BPR/Hybrid Validation scores for the G3 coverage review."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import statistics
from tempfile import TemporaryDirectory

import numpy as np
import yaml

from pers.core.contracts import MAX_RECOMMENDATIONS, RankedItem, RankedList
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _reference, source_files
from pers.data.datasets import _exact_keys
from pers.data.run_inputs import load_validation_features
from pers.evaluation.metrics import _load_band, evaluate
from pers.evaluation.proficiency import leave_one_out
from pers.evaluation.top20 import comparison_payload, evaluate_top20, evaluate_top50
from pers.experiments.analysis.proficiency_band import _rated_history, band_counts as _band_row, candidate_gaps
from pers.experiments.common import _report_summary
from pers.experiments.selection.bpr import _reuse_bundle
from pers.models.bpr import _interaction_matrix
from pers.models.content import train_content
from pers.models.hybrid import load_hybrid_config, train_hybrid
from pers.profiles import build_profiles
from pers.recommendation.candidates import _read_view, build_candidate_sets


def _order(scores, allowed=None, k=MAX_RECOMMENDATIONS):
    ids = scores if allowed is None else allowed
    return sorted(ids, key=lambda p: (scores[p][0] is None, -(scores[p][0] or 0), p))[:k]


def _weights(source, weights, variant='hybrid'):
    # The published Hybrid scorer encodes its available components and CF floor.
    value = (sum(bit for bit, w in zip((1, 2, 4), weights) if w > 0)
             if source == variant else int(source.removeprefix(f'{variant}_available_')))
    active = value & 7
    selected = [w if active & bit else 0 for bit, w in zip((1, 2, 4), weights)]
    total = sum(selected)
    return dict(active_mask=active, cold_item_floor=bool(value & 16),
                weights=[round(w / total, 6) if total else 0 for w in selected])


def _ranking(candidate, scores, catalog, allowed=None, *, k=MAX_RECOMMENDATIONS):
    items = tuple(RankedItem(p, *scores[p], catalog[p]['rating'],
                            tuple(dict.fromkeys(catalog[p].get('tags') or ())))
                  for p in _order(scores, allowed, k=k))
    return RankedList(candidate.user_id, candidate.candidate_set_id, items)


def _verify_rankings(rows, originals):
    def key(row):
        return (row.user_id, row.candidate_set_id,
                [(item.problem_id, item.score_source) for item in row.items])

    def saved(row):
        return (row['user_id'], row['candidate_set_id'],
                [(item['problem_id'], item['score_source']) for item in row['items']])

    if sorted(map(key, rows)) != sorted(map(saved, originals)):
        raise ValueError('replayed full top 10 differs from published rankings')


def _coverage(profiles, candidates, catalog, bands):
    totals = {band: Counter() for band in bands}
    for uid, candidate in candidates.items():
        gaps, uncertain = candidate_gaps(profiles[uid], candidate.problem_ids, catalog)
        for band, total in totals.items():
            row = _band_row(gaps, *band)
            total.update(row)
            total['users_without_band_candidates'] += row['inside'] == 0
            total['users_with_fewer_than_10_in_band'] += row['inside'] < MAX_RECOMMENDATIONS
            total['users_with_valid_gap'] += row['valid'] > 0
            total['tag_fallback_candidate_pairs'] += int(uncertain.sum())
    global_values = [p.global_proficiency for p in profiles.values() if p.global_proficiency is not None]
    return dict(users=len(profiles), users_with_global=len(global_values),
                users_with_topics=sum(bool(p.topic_preferences) for p in profiles.values()),
                median_global=statistics.median(global_values) if global_values else None,
                bands={str(band): dict(counts) for band, counts in totals.items()})


def _subset_label(label, allowed):
    return replace(label, problem_ids=tuple(p for p in label.problem_ids if p in allowed),
                   sensitivity_problem_ids=tuple(p for p in label.sensitivity_problem_ids if p in allowed))


def _group_reports(full, warm, warm_users, warm_items, candidates, labels, profiles, config):
    by_user = {label.user_id: label for label in labels}
    for uid, label in by_user.items():
        candidate = candidates[uid]
        if candidate.candidate_set_id != label.candidate_set_id or not set(label.problem_ids) <= set(candidate.problem_ids):
            raise ValueError('Validation labels differ from cutoff candidates')
    result = {}
    for group, rows in [('all', full), ('warm_user', [r for r in full if r.user_id in warm_users]),
                        ('no_user_factor', [r for r in full if r.user_id not in warm_users]),
                        ('warm_user_warm_item', warm)]:
        group_labels = [by_user[r.user_id] for r in rows]
        count = sum(len(candidates[r.user_id].problem_ids) for r in rows)
        if group == 'warm_user_warm_item':
            group_labels = [_subset_label(label, warm_items) for label in group_labels]
            count = sum(len(warm_items.intersection(candidates[r.user_id].problem_ids)) for r in rows)
        result[group] = dict(candidate_pairs=count, **_report_summary(evaluate(rows, group_labels, profiles, config)))
    return result


def _write(path, body):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(body, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def run(config_path):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    keys = ('source_manifest', 'output')
    if isinstance(config, dict):
        keys += tuple(name for name in ('include_ablations', 'exploratory_top50') if name in config)
    _exact_keys(config, keys, 'G3 Validation config')
    include_ablations = config.get('include_ablations', False)
    if type(include_ablations) is not bool:
        raise ValueError('include_ablations must be boolean')
    extended = config.get('exploratory_top50', False)
    if type(extended) is not bool or (extended and not include_ablations):
        raise ValueError('exploratory_top50 requires include_ablations')
    output = resolve_output(root, config['output'])
    if not output.is_relative_to(root/'output') or output.exists():
        raise ValueError('G3 Validation output must be new and inside output/')
    pins = {config_path: _digest(config_path)}

    def pin(path, expected):
        if _digest(path) != expected:
            raise ValueError(f'checksum mismatch: {path.name}')
        pins[path] = expected
        return path

    manifest_path = pin(*_reference(root, config['source_manifest'], 'source_manifest'))
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if (manifest.get('stage') != 'validation' or manifest.get('test_labels_loaded') is not False
            or manifest.get('future_labels_used_by_trainers') is not False):
        raise ValueError('expected guarded Validation source')
    seeds = manifest['seeds']
    if len(seeds) < 3 or len(set(seeds)) != len(seeds) or any(type(s) is not int or s < 0 for s in seeds):
        raise ValueError('source must have at least three distinct nonnegative seeds')
    refs = {name: pin(*_reference(root, manifest['configs'][name], name))
            for name in ('run_config', 'profiles_config', 'content_config', 'hybrid_config')}
    ablation_weights = {}
    if include_ablations:
        _, parameters = load_hybrid_config(refs['hybrid_config'])
        cf_weight, topics_weight, difficulty_weight = parameters['weights']
        if parameters['variant'] != 'hybrid' or min(cf_weight, topics_weight, difficulty_weight) <= 0:
            raise ValueError('fixed ablations require a full Hybrid with three positive weights')
        for variant, weights in (('cf_topics', (cf_weight, topics_weight, 0)),
                                 ('cf_difficulty', (cf_weight, 0, difficulty_weight))):
            total = sum(weights)
            ablation_weights[variant] = tuple(weight / total for weight in weights)
    source_hashes = {p: _digest(p) for p in source_files()}

    def published(name):
        return pin(manifest_path.parent/name, manifest['outputs'][name])

    print('Checking frozen Validation inputs.', flush=True)
    features = load_validation_features(refs['run_config'])
    as_of = features.as_of
    context = manifest['features']
    for name, actual in dict(context_id=features.context_id, view_id=as_of.view_id,
                             snapshot_id=as_of.snapshot_id, freeze_id=features.freeze_id).items():
        if context[name] != actual:
            raise ValueError(f'published feature context mismatch: {name}')
    user_count = len(features.user_ids)
    print(f'Building cutoff candidates for {user_count} users.', flush=True)
    candidates = {}
    for index, candidate in enumerate(build_candidate_sets(as_of, features.user_ids), 1):
        candidates[candidate.user_id] = candidate
        if index % 500 == 0 or index == user_count:
            print(f'Cutoff candidates: {index}/{user_count} users.', flush=True)
    catalog = {p['problem_id']: p for p in _read_view(as_of, include_events=False)['problems']}
    profile_config = refs['profiles_config']
    print('Building reference profiles.', flush=True)
    profiles = build_profiles(as_of, features.user_ids, profile_config)
    low, high = _load_band(profile_config)
    print('Measuring cutoff-only profile and band coverage.', flush=True)
    coverage = {'reference': _coverage(profiles, candidates, catalog,
                                       [(low-100, high-100), (low, high), (low+100, high+100)])}
    spec = yaml.safe_load(profile_config.read_text(encoding='utf-8'))
    base = spec['estimator']
    rated_history = _rated_history(features, catalog)
    loo = [sample for uid in profiles for sample in leave_one_out(
        {pid: row[0] for pid, row in rated_history[uid].items()},
        quantile=base['quantile'], min_evidence=base['min_evidence'], method=base['quantile_method'])]
    deltas = [abs(row['delta']) for row in loo if row['delta'] is not None]
    coverage['reference']['leave_one_out'] = dict(
        samples=len(loo), became_unknown=sum(row['became_unknown'] for row in loo),
        median_abs_delta=statistics.median(deltas) if deltas else None,
        p90_abs_delta=float(np.quantile(deltas, .9)) if deltas else None)
    with TemporaryDirectory() as temp:
        for name, change in [('q08', {'quantile': .8}), ('last_12m', {'window': '12_months'}),
                             ('min10', {'min_evidence': 10})]:
            candidate_config = Path(temp)/f'{name}.yaml'
            alt = {**spec, 'estimator': {**spec['estimator'], **change}}
            candidate_config.write_text(yaml.safe_dump(alt), encoding='utf-8')
            alternative = build_profiles(as_of, features.user_ids, candidate_config)
            shared = [uid for uid in profiles if profiles[uid].global_proficiency is not None
                      and alternative[uid].global_proficiency is not None]
            coverage[name] = dict(estimator_changes=change, common_global_users=len(shared),
                median_abs_global_change=statistics.median(abs(profiles[u].global_proficiency -
                    alternative[u].global_proficiency) for u in shared) if shared else None,
                **_coverage(alternative, candidates, catalog, [(low, high)]))

    originals = json.loads(published('rankings.json').read_text(encoding='utf-8'))
    records = {row['run']: row for row in manifest['models']}
    _, users, items = _interaction_matrix(as_of)
    warm_users, warm_items = set(users), set(items)
    fallback = train_content(as_of, profiles, refs['content_config']).scorer
    scored, expanded = {}, {}
    for seed in seeds:
        print(f'Replaying fixed BPR and Hybrid seed {seed}.', flush=True)
        bpr_key = f'bpr/seed-{seed}'
        cf = _reuse_bundle(published(f'seed-{seed}-factors.npz'), as_of, users, items,
                           records[bpr_key]['artifacts'], None)
        hybrid = train_hybrid(as_of, profiles, cf, refs['hybrid_config'])
        if (hybrid.scorer.low, hybrid.scorer.high) != (low, high):
            raise ValueError('Hybrid and reference band differ')
        scorers = [(cf.family, replace(cf.scorer, fallback=fallback), cf.primary_source),
                   (hybrid.family, hybrid.scorer, hybrid.primary_source)]
        scorers.extend((variant, replace(hybrid.scorer, weights=weights, variant=variant), variant)
                       for variant, weights in ablation_weights.items())
        for family, scorer, primary_source in scorers:
            key = f'{family}/seed-{seed}'
            print(f'Validation scoring {key}.', flush=True)
            full, warm = [], []
            extended_rankings = []
            candidate_sources, user_sources, top_sources = Counter(), Counter(), Counter()
            fallback_users = 0
            for uid, candidate in candidates.items():
                scores = scorer.score(uid, candidate.problem_ids)
                if set(scores) != set(candidate.problem_ids):
                    raise ValueError('scores differ from cutoff candidates')
                candidate_sources.update(source for _, source in scores.values())
                user_sources.update({source for _, source in scores.values()})
                ranking = _ranking(candidate, scores, catalog, k=50 if extended else MAX_RECOMMENDATIONS)
                if extended:
                    extended_rankings.append(ranking)
                    ranking = replace(ranking, items=ranking.items[:MAX_RECOMMENDATIONS])
                full.append(ranking)
                top_sources.update(item.score_source for item in ranking.items)
                fallback_users += any(item.score_source != primary_source or item.score is None
                                      for item in ranking.items)
                if uid in warm_users:
                    warm.append(_ranking(candidate, scores, catalog, warm_items.intersection(scores)))
            if family in ('bpr', 'hybrid'):
                _verify_rankings(full, originals[key])
            if extended:
                expanded[family, seed] = extended_rankings
            scored[key] = (full, warm, dict(candidate_sources=dict(candidate_sources),
                users_by_source=dict(user_sources), top10_sources=dict(top_sources),
                users_with_nonprimary_or_missing_top10=fallback_users,
                applied_weights={s: _weights(s, scorer.weights, family) for s in candidate_sources}
                if family != 'bpr' else {}))

    # Evaluator enters after all rankings are built and both reference runs pass parity.
    from pers.evaluation.run_inputs import load_validation_labels

    results = {name: dict(sources=detail) for name, (_, _, detail) in scored.items()}
    at20, at50 = {}, {}
    for truth in ('solved', 'attempted'):
        labels = load_validation_labels(refs['run_config'], expected_context_id=features.context_id,
                                        relevance=truth).labels
        for name, (full, warm, _) in scored.items():
            results[name][truth] = _group_reports(full, warm, warm_users, warm_items, candidates,
                                                  labels, profiles, profile_config)
        if extended:
            at20[truth] = {key: evaluate_top20(rows, labels, profiles, profile_config) for key, rows in expanded.items()}
            at50[truth] = {key: evaluate_top50(rows, labels, profiles, profile_config) for key, rows in expanded.items()}
    for path, digest in {**pins, **source_hashes}.items():
        if _digest(path) != digest:
            raise ValueError(f'input or source changed during replay: {path.name}')
    summary = dict(coverage=coverage, warm_users=len(warm_users.intersection(candidates)),
                   warm_items=len(warm_items), runs=results)
    if include_ablations:
        summary['ablation_weights'] = ablation_weights
    output.mkdir(parents=True)
    _write(output/'summary.json', summary)
    lines = ['# Phân tích Validation cho G3', '',
             'Đã tái dùng BPR factors và đối chiếu ID ứng viên, thứ tự và nguồn điểm của top 10 BPR/Hybrid với run gốc.']
    if include_ablations:
        lines += ['', 'Bỏ một thành phần rồi chuẩn hóa trọng số còn lại theo thứ tự CF, Topics, Difficulty.']
        lines += [f'- {variant}: ' + ', '.join(f'{weight:.6f}' for weight in weights)
                  for variant, weights in ablation_weights.items()]
    lines += ['', '| Nhãn | Mô hình | Nhóm | User có nhãn | Cặp dương | NDCG@10 | Recall@10 | Band Ratio |',
             '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for truth in ('solved', 'attempted'):
        for model in ('bpr', *ablation_weights, 'hybrid'):
            for group in ('all', 'warm_user', 'no_user_factor', 'warm_user_warm_item'):
                rows = [results[f'{model}/seed-{seed}'][truth][group] for seed in seeds]
                def mean(key):
                    vals = [r[key] for r in rows if r[key] is not None]
                    return f'{statistics.mean(vals):.5f}' if vals else 'N/A'
                lines.append('| ' + ' | '.join([truth, model, group] + [mean(k) for k in (
                    'ranking_users', 'total_positives', 'macro_ndcg', 'macro_recall', 'macro_band_ratio')]) + ' |')
    lines += ['', '## Độ phủ Proficiency và challenge band', '',
              '| Estimator | Band | User có Proficiency | User có Gap | User không có bài trong band | User có dưới 10 bài trong band |',
              '| --- | --- | ---: | ---: | ---: | ---: |']
    for name, data in coverage.items():
        for band, counts in data['bands'].items():
            lines.append(f"| {name} | {band} | {data['users_with_global']} | {counts['users_with_valid_gap']} | "
                         f"{counts['users_without_band_candidates']} | {counts['users_with_fewer_than_10_in_band']} |")
    lines += ['', '## Nguồn điểm theo seed', '',
              '| Run | User có điểm thiếu hoặc ngoài nguồn chính trong top 10 | Cặp ứng viên theo nguồn | Vị trí top 10 theo nguồn |',
              '| --- | ---: | --- | --- |']
    for name, result in results.items():
        detail = result['sources']
        lines.append(f"| {name} | {detail['users_with_nonprimary_or_missing_top10']} | "
                     f"{detail['candidate_sources']} | {detail['top10_sources']} |")
    lines += ['', 'Nhóm warm-user × warm-item dùng điểm từ tập ứng viên đầy đủ rồi lọc item trước khi lấy top 10.',
              'Kết quả tập con có mẫu số riêng. Giá trị N/A biểu thị nhóm thiếu nhãn hoặc bằng chứng tương ứng.',
              'Chi tiết theo seed, trọng số thực dùng, Gap và độ nhạy hồ sơ nằm trong summary.json.', '']
    with (output/'report.md').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(lines))
    outputs = ['summary.json', 'report.md']
    extra = {}
    if extended:
        models = [dict(run=f'{family}/seed-{seed}', model=family, seed=seed) for family, seed in expanded]
        metrics = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate',
                   'macro_mrr', 'macro_band_ratio', 'gap_mean')
        top10 = {}
        for family in ('bpr', *ablation_weights, 'hybrid'):
            top10[family] = {}
            for truth in at20:
                reports = [results[f'{family}/seed-{seed}'][truth]['all'] for seed in seeds]
                top10[family][truth] = {}
                for metric in metrics:
                    values = [r[metric] for r in reports if r[metric] is not None]
                    top10[family][truth][metric] = dict(mean=statistics.mean(values) if values else None,
                        std=statistics.stdev(values) if len(values) > 1 else None)
        top_k, report = comparison_payload(models, top10, at20, top50_by_truth=at50)
        _write(output/'top-k-summary.json', top_k)
        (output/'top-k-report.md').write_text(report, encoding='utf-8')
        outputs += ['top-k-summary.json', 'top-k-report.md']
        extra['exploratory_ks'] = [10, 20, 50]
    _write(output/'manifest.json', dict(status='complete', stage='validation', test_labels_loaded=False,
        new_training_runs=0, context_id=features.context_id, seeds=seeds,
        inputs={record_path(p, root): h for p, h in pins.items()},
        source_checksums={record_path(p, root): h for p, h in source_hashes.items()},
        outputs={name: _digest(output/name) for name in outputs}, **extra))
    return output/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    print(f'Complete: {run(parser.parse_args().config)}')


if __name__ == '__main__':
    main()
