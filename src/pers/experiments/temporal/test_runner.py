"""Refit and evaluate Temporal Test under a locked G3 plan and completed label audit."""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import statistics
import time

import numpy as np
import yaml

from pers.core.contracts import LabelSet, RankedList, utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.evaluation.temporal_test_analysis import infer
from pers.evaluation.temporal_test_audit import _prepare
from pers.evaluation.top20 import comparison_payload, evaluate_top20, evaluate_top50
from pers.experiments.analysis.g3_validation import _group_reports, _weights
from pers.experiments.common import _artifacts, _candidate_summary, _jsonable, _report_summary, _run_name, _user_rows
from pers.models.als import train_als
from pers.models.bpr import _interaction_matrix, train_bpr
from pers.models.content import train_content
from pers.models.hybrid import load_hybrid_config, train_hybrid, validate_weights
from pers.models.itemknn import train_itemknn
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles
from pers.recommendation.candidates import _read_view, build_candidate_sets
from pers.recommendation.service import _items_from_scores, _score


_MODELS = ['popularity', 'content', 'bpr', 'cf_topics', 'cf_difficulty', 'hybrid', 'itemknn', 'als']
_METRICS = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate',
            'macro_mrr', 'macro_band_ratio', 'gap_mean')
_TRUTHS = ('solved', 'attempted')


def _write(path, value):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'xt', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        stream.write('\n')


def _audit_labels(path, digest, view, end, candidates):
    if _digest(path) != digest:
        raise ValueError('audited Test label checksum mismatch')
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        payload = json.load(stream)
    if set(payload) != set(candidates):
        raise ValueError('audited Test label cohort differs from cutoff candidates')
    labels = {truth: [] for truth in _TRUTHS}
    for uid, branches in payload.items():
        candidate = candidates[uid]
        for truth, rows in labels.items():
            label = LabelSet(**dict(label_set_id=f'{truth}/{uid}', exclusion_reasons={}, **{
                key: branches[truth][key] for key in ('user_id', 'candidate_set_id', 'cutoff', 'window_end',
                                                       'problem_ids', 'sensitivity_problem_ids')}))
            if (label.user_id != uid or label.candidate_set_id != candidate.candidate_set_id
                    or label.cutoff != view.cutoff or label.window_end != end
                    or not set(label.problem_ids).issubset(candidate.problem_ids)
                    or not set(label.sensitivity_problem_ids).issubset(candidate.sensitivity_problem_ids)):
                raise ValueError('audited label does not match Test cutoff candidates')
            rows.append(label)
    if _digest(path) != digest:
        raise ValueError('audited Test labels changed during load')
    return labels


def _rank(bundle, candidates, catalog, warm_users, warm_items, limit):
    full, warm, tagged = [], [], []
    sources, top_sources = Counter(), Counter()
    missing = affected_pairs = affected_users = affected_top = 0
    for uid, candidate in candidates.items():
        ids = list(candidate.problem_ids)
        raw = bundle.scorer.score(uid, ids) if ids else {}
        if set(raw) != set(ids):
            raise ValueError('scorer must return exactly one entry per candidate ID')
        scores = {pid: _score(value) for pid, value in raw.items()}
        sources.update(s for _, s in scores.values())
        missing += sum(value is None for value, _ in scores.values())
        affected = sum(value is None or s != bundle.primary_source for value, s in scores.values())
        affected_users += bool(affected)
        affected_pairs += affected
        ranking = RankedList(uid, candidate.candidate_set_id, _items_from_scores(scores, catalog, limit))
        full.append(ranking)
        prefix = replace(ranking, items=ranking.items[:K])
        flags = {i.score_source for i in prefix.items} - {bundle.primary_source}
        if any(i.score is None for i in prefix.items):
            flags.add('missing_score')
        tagged.append((prefix, tuple(sorted(flags))))
        top_sources.update(i.score_source for i in prefix.items)
        affected_top += sum(i.score is None or i.score_source != bundle.primary_source for i in prefix.items)
        if uid in warm_users:
            eligible = {pid: scores[pid] for pid in warm_items.intersection(scores)}
            warm.append(RankedList(uid, candidate.candidate_set_id, _items_from_scores(eligible, catalog, K)))
    return full, warm, tagged, dict(
        request_users=len(full), affected_request_users=affected_users,
        candidate_pairs=sum(sources.values()), affected_candidate_pairs=affected_pairs,
        missing_candidate_scores=missing, candidate_sources=dict(sources),
        top10_positions=sum(top_sources.values()), affected_top10_positions=affected_top,
        top10_sources=dict(top_sources),
        affected_request_user_ratio=affected_users/len(full),
        affected_candidate_pair_ratio=affected_pairs/sum(sources.values()) if sources else None,
        affected_top10_position_ratio=affected_top/sum(top_sources.values()) if top_sources else None,
        applied_weights={s: _weights(s, bundle.scorer.weights, bundle.family) for s in sources}
        if bundle.family in ('cf_topics', 'cf_difficulty', 'hybrid') else {})


def _scoring(view, users, configs, fit, limit, output):
    """This entire function receives cutoff features and model configs only."""
    profiles = build_profiles(view, users, configs['profiles_config'])
    candidates = {c.user_id: c for c in build_candidate_sets(view, users)}
    catalog = {row['problem_id']: row for row in _read_view(view, include_events=False)['problems']}
    matrix, eligible_users, eligible_items = _interaction_matrix(view)
    n_positive = matrix.getnnz(axis=1)
    history = {uid: int(n_positive[eligible_users[uid]]) if uid in eligible_users else 0 for uid in users}
    del matrix
    runs = {}

    def score(family, seed, model, support=None):
        began = time.perf_counter()
        name = _run_name(family, seed)
        print(f'Test scoring {name}.', flush=True)
        effective_users = set(eligible_users)
        effective_items = set(eligible_items)
        if support is not None:
            effective_users.intersection_update(support.user_index)
            effective_items.intersection_update(support.item_index)
        if family in ('bpr', 'als'):
            np.savez_compressed(output/f'{family}-seed-{seed}-factors.npz',
                user_factors=support.user_factors, item_factors=support.item_factors,
                users=np.array(sorted(support.user_index, key=support.user_index.__getitem__)),
                items=np.array(sorted(support.item_index, key=support.item_index.__getitem__)))
        rankings, warm, tagged, detail = _rank(model, candidates, catalog, effective_users, effective_items, limit)
        record = dict(model=family, seed=seed, run=name, artifacts=_artifacts(model.artifacts),
                      warm_users=len(effective_users.intersection(users)), warm_items=len(effective_items),
                      fallback=detail, score_and_save_seconds=time.perf_counter() - began)
        runs[(family, seed)] = (rankings, warm, tagged, effective_users, effective_items, record)

    score('popularity', None, train_popularity(view))
    content = train_content(view, profiles, configs['content_config'])
    score('content', None, content)
    for seed in fit['model_seeds']:
        print(f'Test refit BPR seed {seed}.', flush=True)
        bpr = train_bpr(view, configs['bpr_config'], seed)
        score('bpr', seed, replace(bpr, scorer=replace(bpr.scorer, fallback=content.scorer)), bpr.scorer)
        hybrid = train_hybrid(view, profiles, bpr, configs['hybrid_config'])
        for variant, weights in fit['fusion'].items():
            scorer = replace(hybrid.scorer, variant=variant, weights=tuple(weights))
            bundle = replace(hybrid, model_id=variant, family=variant, primary_source=variant, scorer=scorer,
                             artifacts={**hybrid.artifacts, 'hybrid': {**hybrid.artifacts['hybrid'],
                                 'variant': variant, 'weights': weights}, 'cf_source_run': _run_name('bpr', seed)})
            score(variant, seed, bundle, bpr.scorer)
    itemknn = train_itemknn(view, configs['additional_cf_config'], fallback=content.scorer)
    score('itemknn', None, itemknn, itemknn.scorer)
    for seed in fit['model_seeds']:
        print(f'Test refit ALS seed {seed}.', flush=True)
        als = train_als(view, configs['additional_cf_config'], seed, fallback=content.scorer)
        score('als', seed, als, als.scorer)
    return profiles, candidates, history, runs


def _analysis(runs, labels, profiles, candidates, history, config, inference):
    summaries = {family: {} for family in _MODELS}
    top20, top50, users, groups = {}, {}, {}, {}
    counts = {uid: len(c.problem_ids) for uid, c in candidates.items()}
    for truth, branch in labels.items():
        by_user = {row.user_id: row for row in branch}
        top20[truth], top50[truth], users[truth], groups[truth], reports = {}, {}, {}, {}, {}
        for key, (rows, warm, tagged, warm_users, warm_items, model) in runs.items():
            report = evaluate(rows, branch, profiles, config)
            reports[key] = report
            users[truth][model['run']] = _user_rows(report, counts, tagged)
            detail = _group_reports(rows, warm, warm_users, warm_items, candidates, branch, profiles, config)
            for group, lo, hi in [('0', 0, 1), ('1-4', 1, 5), ('5+', 5, float('inf'))]:
                subset = [r for r in rows if lo <= history[r.user_id] < hi]
                detail[f'history_{group}'] = _report_summary(evaluate(
                    subset, [by_user[r.user_id] for r in subset], profiles, config))
            detail['cold_label_pairs'] = sum(len(set(row.problem_ids) - warm_items) for row in branch)
            groups[truth][model['run']] = detail
            top20[truth][key] = evaluate_top20(rows, branch, profiles, config)
            top50[truth][key] = evaluate_top50(rows, branch, profiles, config)
            model.setdefault('top10_by_truth', {})[truth] = _report_summary(report)
        if truth == 'solved':
            comparisons = infer(reports, inference)
        for family in summaries:
            family_rows = [runs[key][-1]['top10_by_truth'][truth] for key in reports if key[0] == family]
            summaries[family][truth] = {name: {
                'mean': statistics.mean(vals) if vals else None,
                'std': statistics.stdev(vals) if len(vals) > 1 else None}
                for name in _METRICS for vals in [[r[name] for r in family_rows if r[name] is not None]]}
    models = [run[-1] for run in runs.values()]
    shared, report = comparison_payload(models, summaries, top20, top50_by_truth=top50, stage='test')
    lines = [report, '## So sánh chính trên Solved@10', '',
             '| Mô hình | Mốc so sánh | User chung | Chênh NDCG | CI bootstrap | p Holm |',
             '| --- | --- | ---: | ---: | --- | ---: |']
    for row in comparisons:
        ndcg = row['metrics']['ndcg']
        if ndcg['difference'] is None:
            values = ('N/A', 'N/A', 'N/A')
        else:
            low, high = ndcg['interval']
            values = (f"{ndcg['difference']:+.5f}", f'[{low:+.5f}, {high:+.5f}]', f"{ndcg['p_value_holm']:.5f}")
        cells = [row['model'], row['reference'], str(ndcg['users']), *values]
        lines.append('| ' + ' | '.join(cells) + ' |')
    return shared, '\n'.join([*lines, '']), dict(contrasts=comparisons, groups=groups), users


def run(config_path):
    path = Path(config_path).resolve()
    root = config_root(path)
    pins = {path: _digest(path)}

    def pin(ref, name):
        file, digest = _reference(root, ref, name)
        if _digest(file) != digest:
            raise ValueError(f'{name} checksum mismatch')
        pins[file] = digest
        return file

    cfg = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(cfg, ('audit_config', 'audit_manifest', 'output'), 'Temporal Test config')
    audit_config = pin(cfg['audit_config'], 'audit config')
    audit_path = pin(cfg['audit_manifest'], 'audit manifest')
    actual_root, inputs, frozen, view, _, end, users, _, lock_path, audit_dir = _prepare(
        audit_config, require_new_output=False)
    pins.update(inputs)
    lock = yaml.safe_load(lock_path.read_text(encoding='utf-8'))
    audit = json.loads(audit_path.read_text(encoding='utf-8'))
    if (actual_root != root or audit_path != audit_dir/'manifest.json'
            or audit['artifact_kind'] != 'temporal_test_label_audit' or audit['status'] != 'complete'
            or audit['stage'] != 'test' or audit['test_labels_loaded'] is not True or audit['training_runs'] != 0
            or audit['g3_lock_sha256'] != pins[lock_path] or audit['snapshot_id'] != view.snapshot_id
            or audit['view_id'] != view.view_id or utc_datetime(audit['cutoff'], 'audit cutoff') != view.cutoff
            or utc_datetime(audit['window_end'], 'audit end') != end):
        raise ValueError('completed audit must match the G3 lock and Test view')
    policy = lock['evaluation']
    fit = lock['fit']
    if (policy['primary_models'] + policy['additional_models'] != _MODELS or policy['primary_k'] != K
            or policy['supplementary_ks'] != [20, 50] or policy['maximum_rank'] != 50
            or tuple(policy['supplementary_ks_truth']) != _TRUTHS or policy['primary_truth'] != 'solved'
            or fit['policy'] != 'refit_on_eligible_as_of_history_strictly_before_t_test'
            or fit['share_bpr_factors_across_ablation_per_seed'] is not True
            or set(fit['fusion']) != {'cf_topics', 'cf_difficulty', 'hybrid'}):
        raise ValueError('unsupported locked Test plan')
    configs = {key: pin(ref, key) for key, ref in fit['config_refs'].items()}
    band, hybrid = load_hybrid_config(configs['hybrid_config'])
    if (_load_band(configs['profiles_config']) != _load_band(configs['content_config'])
            or _load_band(configs['profiles_config']) != (band['delta_low'], band['delta_high'])
            or hybrid['variant'] != 'hybrid' or hybrid['weights'] != fit['fusion']['hybrid']
            or fit['fusion']['cf_topics'][2] != 0 or fit['fusion']['cf_difficulty'][1] != 0):
        raise ValueError('locked fusion or reference challenge band mismatch')
    for weights in fit['fusion'].values():
        validate_weights(weights)
    code = {file: _digest(file) for file in source_files()}

    def verify():
        for file, digest in {**pins, **code}.items():
            if _digest(file) != digest:
                raise ValueError(f'Test input changed during execution: {file.name}')

    output = resolve_output(root, cfg['output'])
    if not output.is_relative_to(root/'output') or output.exists():
        raise ValueError('Temporal Test output must be new and inside output/')
    environment = _environment(root)
    started = datetime.now(timezone.utc)
    output.mkdir(parents=True)
    profiles, candidates, history, runs = _scoring(view, users, configs, fit, policy['maximum_rank'], output)
    _write(output/'rankings-top50.json.gz', {run[-1]['run']: [
        dict(user_id=r.user_id, candidate_set_id=r.candidate_set_id, items=[_jsonable(vars(i)) for i in r.items])
        for r in run[0]] for run in runs.values()})
    verify()
    print('All Test rankings materialized. Opening the audited evaluator labels.', flush=True)
    labels = _audit_labels(audit_dir/'labels.json.gz', audit['outputs']['labels.json.gz'], view, end, candidates)
    summary, report, analysis, per_user = _analysis(
        runs, labels, profiles, candidates, history, configs['profiles_config'], lock['inference'])
    _write(output/'top-k-summary.json', summary)
    _write(output/'analysis.json', analysis)
    _write(output/'per-user-top10.json.gz', per_user)
    (output/'top-k-report.md').write_text(report, encoding='utf-8')
    verify()
    manifest = dict(schema_version='0.1', artifact_kind='temporal_test_evaluation', status='complete', stage='test',
        started_at=started.isoformat(), finished_at=datetime.now(timezone.utc).isoformat(), seeds=fit['model_seeds'],
        primary_k=K, supplementary_ks=policy['supplementary_ks'], test_labels_loaded=True,
        future_labels_used_by_trainers=False, refit_cutoff=view.cutoff.isoformat(), window_end=end.isoformat(),
        snapshot_id=view.snapshot_id, view_id=view.view_id, freeze_id=frozen['contract']['manifest_id'],
        label_payload_sha256=audit['outputs']['labels.json.gz'], environment=environment,
        candidates=_candidate_summary({uid: len(c.problem_ids) for uid, c in candidates.items()}),
        inputs={record_path(file, root): digest for file, digest in pins.items()},
        source_checksums={record_path(file, root): digest for file, digest in code.items()},
        models=[run[-1] for run in runs.values()], outputs={p.name: _digest(p) for p in output.iterdir()})
    _write(output/'manifest.json', manifest)
    return output/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    print(f'Complete: {run(parser.parse_args().config)}', flush=True)


if __name__ == '__main__':
    main()
