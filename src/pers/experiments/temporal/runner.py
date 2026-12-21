"""Validation experiment runner (Architecture 4 'experiments', 11.3, 11.5): main models and supplementary
ItemKNN/ALS on the same Validation features, through the guarded runner. No Test labels or parameter selection.

Callbacks given to pers.experiments.execution.execute_validation: train_and_score sees only ValidationFeatures; the
evaluator is the only place future Validation labels appear. Per-seed reports stay side by side; nothing is
aggregated across seeds, ranked or compared here (P09/P10 analysis plan). Timings and memory are bookkeeping only.
"""
from dataclasses import replace
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
from pers.core.provenance import source_root as _source_root, source_files
import re
import statistics
import time

import numpy as np
import yaml

from pers.core.provenance import _environment, _reference
from pers.experiments.common import DEFINITIONS, MEMORY_METHOD, TIMING_NOTE, _artifacts, _candidate_summary, _fallback_stats, _jsonable, _peak_working_set, _report_summary, _run_name, _user_rows, _utc
from pers.core.contracts import RecommendationRequest
from pers.experiments.execution import execute_validation
from pers.core.paths import config_root, record_path, resolve_output
from pers.data.datasets import _exact_keys, _path
from pers.core.provenance import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.models.bpr import train_bpr
from pers.models._cf_common import load_config as load_additional_cf_config
from pers.models.itemknn import train_itemknn
from pers.models.als import train_als
from pers.models.weighted_feedback import train_pairwise, train_weighted_als
from pers.models.content import train_content
from pers.models.hybrid import ablation_weights, load_hybrid_config, train_hybrid
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import recommend_many

KEYS = ('schema_version', 'run_config', 'profiles_config', 'content_config', 'bpr_config', 'seeds', 'run_id',
        'output_root')
SUB_CONFIGS = ('profiles_config', 'content_config', 'bpr_config')


def _load_experiments(config_path: Path, *, allow_ablations=False) -> dict:
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    if isinstance(data, dict) and 'pending_user_approval' in data:
        raise ValueError('experiments config is a template with parameters pending user approval; '
                         'resolve and pin them before running Validation')
    optional = tuple(name for name in ('models', 'relevances', 'save_factors', 'hybrid_config', 'additional_cf_config',
                                      'exploratory_top20', 'exploratory_top50', 'weighted_feedback') if isinstance(data, dict) and name in data)
    if allow_ablations and isinstance(data, dict) and 'include_ablations' in data:
        optional += ('include_ablations',)
    _exact_keys(data, (*KEYS, *optional), 'experiments config')
    models = data.get('models', ['popularity', 'content', 'bpr'])
    for flag in ('exploratory_top20', 'exploratory_top50', 'include_ablations'):
        if type(data.get(flag, False)) is not bool:
            raise ValueError(f'{flag} must be boolean')
    relevances = data.get('relevances', ['solved'])
    weighted = data.get('weighted_feedback')
    weighted_models = ['als', 'weighted_als', 'bpr', 'bpr_control', 'weighted_bpr']
    if weighted is not None and (models not in (weighted_models, ['bpr', 'bpr_control']) or weighted != {'attempt_confidence': 4, 'attempt_weight': .2, 'batch_size': 256}):
        raise ValueError('invalid supplementary weighted feedback recipe')
    allowed = ('popularity', 'content', 'bpr', 'hybrid', 'itemknn', 'als') if weighted is None else weighted_models
    if (not isinstance(models, list) or not models or any(m not in allowed for m in models)
            or len(set(models)) != len(models)):
        raise ValueError('models must be unique supported names')
    if bool({'itemknn','als'}&set(models)) != ('additional_cf_config' in data):
        raise ValueError('additional CF models require pinned additional_cf_config')
    if ('hybrid' in models) != ('hybrid_config' in data) or ('hybrid' in models and not {'content','bpr'}<=set(models)):
        raise ValueError('hybrid requires pinned hybrid_config and selected content/bpr baselines')
    if data.get('include_ablations') and 'hybrid' not in models:
        raise ValueError('include_ablations requires full Hybrid')
    if type(data.get('save_factors', False)) is not bool or (data.get('save_factors') and 'bpr' not in models):
        raise ValueError('save_factors must be boolean and requires BPR')
    if relevances not in (['solved'], ['solved', 'attempted']):
        raise ValueError('relevances must be solved or solved followed by attempted')
    if data['schema_version'] != '0.1':
        raise ValueError('unsupported experiments config version')
    seeds = data['seeds']
    if (not isinstance(seeds, list) or len(seeds) < (1 if weighted is not None else 3)
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError('seeds must be at least 3 distinct non-negative integers')
    if not isinstance(data['run_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
        raise ValueError('invalid run_id')
    for name in ('run_config', 'output_root'):
        if not isinstance(data[name], str) or not data[name].strip():
            raise ValueError(f'{name} required')
    return data


def _check_profiles(profiles, as_of) -> None:
    """Leakage guard carried over from the Content baseline: profiles must be cutoff-only for this view."""
    for key, profile in profiles.items():
        if key != profile.user_id or profile.cutoff != as_of.cutoff:
            raise ValueError('profile does not match its user or the as-of cutoff')


def _write_top50_rankings(path, rankings):
    """Serialize one user's ranking at a time so export does not copy the full run."""
    with gzip.open(path, 'xt', encoding='utf-8', newline='\n', compresslevel=4) as stream:
        stream.write('{')
        for run_index, (key, rows) in enumerate(rankings.items()):
            if run_index:
                stream.write(',')
            stream.write(json.dumps(_run_name(*key)) + ':[')
            for user_index, row in enumerate(rows):
                if user_index:
                    stream.write(',')
                record = dict(user_id=row.user_id, candidate_set_id=row.candidate_set_id,
                              items=[_jsonable(vars(item)) for item in row.items])
                stream.write(json.dumps(record, allow_nan=False, separators=(',', ':')))
            stream.write(']')
        stream.write('}\n')


def run_validation(config_path: Path, *, diagnostics=None) -> Path:
    """Run selected baselines on Validation features; return the new run manifest path."""
    config_path = Path(config_path).resolve()
    data = _load_experiments(config_path, allow_ablations=True)
    limit = 50 if data.get('exploratory_top50') else 20 if data.get('exploratory_top20') else None
    if diagnostics is not None and limit:
        raise ValueError('extended ranking and BPR diagnostics require separate runs')
    if diagnostics is not None and data.get('save_factors'):
        raise ValueError('diagnostics manages its own factor files; disable save_factors')
    if diagnostics is not None and 'hybrid' in data.get('models',[]):
        raise ValueError('BPR diagnostics requires a baseline-only recipe')
    root = config_root(config_path)
    run_config = _path(root, data['run_config'])
    sub = {name: _reference(root, data[name], name) for name in
           (*SUB_CONFIGS, *(('hybrid_config',) if 'hybrid_config' in data else ()))}
    if 'additional_cf_config' in data:
        sub['additional_cf_config']=_reference(root,data['additional_cf_config'],'additional_cf_config')
    pinned = {'experiments_config': (config_path, _digest(config_path)),
              'run_config': (run_config, _digest(run_config)),
              **{name: (path, digest) for name, (path, digest) in sub.items()}}
    source_paths = tuple(source_files())
    source_hashes = {path: _digest(path) for path in source_paths}

    def verify() -> None:
        for name, (path, digest) in pinned.items():
            if _digest(path) != digest:
                raise ValueError(f'{name} changed or does not match its pinned checksum')
        if any(_digest(path) != digest for path, digest in source_hashes.items()):
            raise ValueError('source changed during Validation run')

    verify()
    if 'additional_cf_config' in sub:
        load_additional_cf_config(sub['additional_cf_config'][0])
    environment = _environment(_source_root())  # a missing package fails before any heavy work
    profiles_path, content_path, bpr_path = (sub[name][0] for name in SUB_CONFIGS)
    if _load_band(profiles_path) != _load_band(content_path):
        raise ValueError('profiles and content configs must declare the same challenge_band')
    hybrid_path=sub['hybrid_config'][0] if 'hybrid_config' in sub else None
    variants = {}
    if hybrid_path is not None:
        band,hybrid_parameters=load_hybrid_config(hybrid_path)
        if hybrid_parameters['variant']!='hybrid':
            raise ValueError('four-method run requires full hybrid variant, not an ablation')
        if _load_band(profiles_path)!=(band['delta_low'],band['delta_high']):
            raise ValueError('profiles, content and hybrid must declare the same challenge_band')
        if data.get('include_ablations'):
            variants = ablation_weights(hybrid_parameters['weights'])
    run_dir = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not run_dir.resolve().is_relative_to(root.resolve()):
        raise ValueError('Validation output must stay inside the workspace')
    if run_dir.exists():
        raise ValueError(f'run folder already exists: {run_dir}')

    state = {'runs': {}, 'started': datetime.now(timezone.utc), 'output_created': False, 'factor_files': {},
             'extended_rankings': {}}

    def train_and_score(features):
        as_of = features.as_of
        began = time.perf_counter()
        profiles = build_profiles(as_of, features.user_ids, profiles_path)
        profiles_seconds = time.perf_counter() - began
        _check_profiles(profiles, as_of)
        began = time.perf_counter()
        candidate_sets = list(build_candidate_sets(as_of, features.user_ids))
        state.update(features=features, profiles=profiles, profiles_seconds=profiles_seconds,
                     candidate_sets_seconds=time.perf_counter() - began,
                     candidate_counts={candidate_set.user_id: len(candidate_set.problem_ids) for candidate_set in candidate_sets})
        if diagnostics is not None:
            diagnostics.prepare(features, candidate_sets)

        def run(label, seed, train):
            started = datetime.now(timezone.utc)
            began = time.perf_counter()
            if data.get('save_factors') and label == 'bpr':
                print(f'BPR seed {seed}: training fixed config; Validation labels not loaded.', flush=True)
            bundle = train()
            trained = time.perf_counter()
            factor_save_seconds = 0.0
            if data.get('save_factors') and label == 'bpr':
                saving = time.perf_counter()
                scorer = bundle.scorer
                if not np.isfinite(scorer.user_factors).all() or not np.isfinite(scorer.item_factors).all():
                    raise ValueError('nonfinite BPR factors')
                if not state['output_created']:
                    run_dir.mkdir(parents=True)
                    state['output_created'] = True
                factor_path = run_dir/f'seed-{seed}-factors.npz'
                with factor_path.open('xb') as stream:
                    np.savez_compressed(stream, user_factors=scorer.user_factors, item_factors=scorer.item_factors,
                        users=np.array(sorted(scorer.user_index, key=scorer.user_index.__getitem__)),
                        items=np.array(sorted(scorer.item_index, key=scorer.item_index.__getitem__)))
                digest = _digest(factor_path)
                pinned[f'factor_seed_{seed}'] = (factor_path, digest)
                state['factor_files'][factor_path.name] = digest
                factor_save_seconds = time.perf_counter() - saving
            if diagnostics is not None:
                bundle = diagnostics.wrap(bundle, label, seed)
            if limit:
                from pers.recommendation.service import rank_offline

                rankings = rank_offline(bundle, as_of, candidate_sets, k=limit)
                state['extended_rankings'][(label, seed)] = rankings
                records = []
                for ranking in rankings:
                    prefix = replace(ranking, items=ranking.items[:K])
                    flags = {entry.score_source for entry in prefix.items} - {bundle.primary_source}
                    if any(entry.score is None for entry in prefix.items):
                        flags.add('missing_score')
                    records.append((label, seed, prefix, tuple(sorted(flags))))
            else:
                requests = [RecommendationRequest(user, K, {}, bundle.model_id) for user in features.user_ids]
                results = recommend_many(requests, bundle, as_of, candidate_sets)
            scored = time.perf_counter()
            if diagnostics is not None:
                diagnostics.after_score(label, seed)
            finished = datetime.now(timezone.utc)
            state['runs'][(label, seed)] = dict(
                model_id=bundle.model_id, family=bundle.family, primary_source=bundle.primary_source,
                artifacts=_artifacts(bundle.artifacts),
                started_at=_utc(started), finished_at=_utc(finished),
                timing={'train_seconds': trained - began, 'score_seconds': scored - trained - factor_save_seconds,
                        'factor_save_seconds': factor_save_seconds},
                peak_memory_bytes=_peak_working_set())
            if data.get('save_factors') and label == 'bpr':
                print(f'BPR seed {seed}: factors saved and top-10 scoring complete.', flush=True)
            if not limit:
                records = [(label, seed, result.ranked, result.fallback_flags) for result in results]
            return bundle, records

        selected = data.get('models', ['popularity', 'content', 'bpr'])
        if 'popularity' in selected:
            _, records = run('popularity', None, lambda: train_popularity(as_of))
            yield from records
        if 'content' in selected:
            content, records = run('content', None, lambda: train_content(as_of, profiles, content_path))
            yield from records
        elif {'bpr','itemknn','als'}&set(selected):
            content = train_content(as_of, profiles, content_path)  # cutoff-only user fallback, no baseline scoring
        if 'bpr' in selected:
            for seed in data['seeds']:
                raw_cf=None
                def fit_bpr():
                    nonlocal raw_cf
                    if hybrid_path is None:
                        return train_bpr(as_of,bpr_path,seed,fallback=content.scorer)
                    raw_cf=train_bpr(as_of,bpr_path,seed,fallback=None)
                    return replace(raw_cf,scorer=replace(raw_cf.scorer,fallback=content.scorer),
                                   artifacts={**raw_cf.artifacts,'has_user_fallback':True})
                _, records = run('bpr', seed, fit_bpr)
                yield from records
                if hybrid_path is not None:
                    def build_hybrid():
                        bundle=train_hybrid(as_of,profiles,raw_cf,hybrid_path)
                        return replace(bundle,artifacts={**bundle.artifacts,
                            'cf_source_run':_run_name('bpr',seed),'shared_factors':True,
                            'cf_parameters':_artifacts(raw_cf.artifacts)})
                    hybrid, records = run('hybrid',seed,build_hybrid)
                    yield from records
                    for variant, weights in variants.items():
                        print(f'Validation scoring {variant}/seed-{seed} with shared BPR factors.', flush=True)
                        scorer = replace(hybrid.scorer, weights=weights, variant=variant)
                        artifacts = {**hybrid.artifacts, 'hybrid': {
                            **hybrid.artifacts['hybrid'], 'variant': variant, 'weights': weights}}
                        bundle = replace(hybrid, model_id=variant, family=variant, primary_source=variant,
                                         scorer=scorer, artifacts=artifacts)
                        _, records = run(variant, seed, lambda: bundle)
                        yield from records
        if 'itemknn' in selected:
            print('ItemKNN: fitting fixed cosine config; Validation labels not loaded.',flush=True)
            _,records=run('itemknn',None,lambda:train_itemknn(as_of,sub['additional_cf_config'][0],fallback=content.scorer))
            yield from records
        if 'als' in selected:
            for seed in data['seeds']:
                print(f'ALS seed {seed}: fitting fixed config; Validation labels not loaded.',flush=True)
                _,records=run('als',seed,lambda:train_als(as_of,sub['additional_cf_config'][0],seed,fallback=content.scorer))
                yield from records
        if 'weighted_feedback' in data:
            settings = data['weighted_feedback']
            for seed in data['seeds']:
                if 'weighted_als' in selected:
                    _, records = run('weighted_als', seed, lambda: train_weighted_als(as_of,
                        sub['additional_cf_config'][0], seed, settings['attempt_confidence'], content.scorer))
                    yield from records
                for name, weight in [('bpr_control', 0.), ('weighted_bpr', settings['attempt_weight'])]:
                    if name in selected:
                        print(f'{name} seed {seed}: fitting pairwise feedback.', flush=True)
                        _, records = run(name, seed, lambda: train_pairwise(as_of, bpr_path, seed, weight,
                            settings['batch_size'], content.scorer))
                        yield from records
        verify()  # after the last record, so a change blocks the run before labels are loaded

    def evaluator(rankings, labels):
        verify()  # evaluate() reads the profiles config's challenge_band again
        groups: dict = {}
        for label, seed, ranked, flags in rankings:
            groups.setdefault((label, seed), []).append((ranked, flags))
        results = {key: (evaluate([ranked for ranked, _ in rows], labels.labels, state['profiles'], profiles_path),
                         _fallback_stats(rows), rows) for key, rows in groups.items()}
        if diagnostics is not None:
            diagnostics.evaluate(results, labels)
        state['reports'] = {'solved': {key: result[0] for key, result in results.items()}}
        label_branches = {'solved': labels.labels}
        if 'attempted' in data.get('relevances', ['solved']):
            from pers.evaluation.run_inputs import load_validation_labels
            attempted = load_validation_labels(run_config, expected_context_id=state['features'].context_id,
                                               relevance='attempted')
            label_branches['attempted'] = attempted.labels
            state['reports']['attempted'] = {key: evaluate([ranked for ranked, _ in rows], attempted.labels,
                state['profiles'], profiles_path) for key, rows in groups.items()}
        if limit:
            from pers.evaluation.top20 import evaluate_top20, evaluate_top50

            def extended_reports(scoring):
                return {truth: {key: scoring(rankings, truth_labels, state['profiles'], profiles_path)
                                for key, rankings in state['extended_rankings'].items()}
                        for truth, truth_labels in label_branches.items()}

            state['top20_reports'] = extended_reports(evaluate_top20)
            if limit == 50:
                state['top50_reports'] = extended_reports(evaluate_top50)
        verify()  # evaluate() re-read the profiles config for every group
        return results

    results = execute_validation(run_config, train_and_score, evaluator)
    features = state['features']
    as_of = features.as_of
    models = [dict(run=_run_name(label, seed), model=label, seed=seed, **state['runs'][(label, seed)], fallback=fallback,
                   report=_report_summary(report)) for (label, seed), (report, fallback, _) in results.items()]
    for model, key in zip(models, results):
        model['reports'] = {truth: _report_summary(reports[key]) for truth, reports in state['reports'].items()}
    manifest = {
        'schema_version': '0.1', 'run_id': data['run_id'], 'stage': 'validation', 'test_labels_loaded': False,
        'future_labels_used_by_trainers': False,
        'started_at': _utc(state['started']), 'finished_at': _utc(datetime.now(timezone.utc)),
        'configs': {'experiments_config': {'path': record_path(config_path, root), 'sha256': pinned['experiments_config'][1]},
                    'run_config': {'path': record_path(run_config, root), 'sha256': _digest(run_config)},
                    **{name: {'path': record_path(path, root), 'sha256': digest} for name, (path, digest) in sub.items()}},
        'features': {'context_id': features.context_id, 'freeze_id': features.freeze_id,
                     'protocol_version': features.protocol_version, 'snapshot_id': as_of.snapshot_id,
                     'view_id': as_of.view_id, 'cutoff': _utc(as_of.cutoff), 'observed_through': _utc(as_of.observed_through),
                     'policy_versions': dict(features.policy_versions), 'users': len(features.user_ids),
                     'candidates': _candidate_summary(state['candidate_counts']),
                     'profiles_seconds': state['profiles_seconds'],
                     'candidate_sets_seconds': state['candidate_sets_seconds']},
        'seeds': data['seeds'], 'k': K, 'memory_method': MEMORY_METHOD, 'timing_note': TIMING_NOTE,
        'definitions': DEFINITIONS,
        'environment': dict(environment, bpr_num_threads=state['runs'].get(('bpr', data['seeds'][0]), {}).get('artifacts', {}).get('num_threads')),
        'source_checksums': {record_path(path, root): digest for path, digest in source_hashes.items()},
        'models': models}
    per_user = {_run_name(label, seed): _user_rows(report, state['candidate_counts'], rows)
                for (label, seed), (report, _, rows) in results.items()}
    # manifest.json goes last: its presence marks a complete run folder
    payloads = [('per_user.json', json.dumps(per_user, indent=2, ensure_ascii=False, allow_nan=False)+'\n')]
    if 'relevances' in data or data.get('save_factors') or limit:
        rankings = {_run_name(label, seed): [dict(user_id=ranked.user_id,
            candidate_set_id=ranked.candidate_set_id, items=[_jsonable(vars(item)) for item in ranked.items])
            for ranked, _ in rows] for (label, seed), (_, _, rows) in results.items()}
        dual_users = {truth: {_run_name(*key): _user_rows(report, state['candidate_counts'], results[key][2])
            for key, report in reports.items()} for truth, reports in state['reports'].items()}
        lines = ['# Validation baselines', '', 'Same fixed rankings for both ground truths; no Test labels.',
                 'Precision@10 uses hits/10; ranking macros exclude users without labels. '
                 'Hit Rate@10 is any hit; MRR@10 uses only the first hit, with zero for labelled misses.', '']
        summary = {}
        metrics = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate', 'macro_mrr', 'macro_band_ratio', 'gap_mean')
        for family in dict.fromkeys(model['model'] for model in models):
            summary[family] = {}
            for truth in state['reports']:
                rows = [model['reports'][truth] for model in models if model['model'] == family]
                summary[family][truth] = {metric: dict(
                    mean=statistics.mean(values) if values else None,
                    std=statistics.stdev(values) if len(values)>1 else None,
                    applicable_runs=len(values), total_runs=len(rows)) for metric in metrics
                    for values in [[row[metric] for row in rows if row[metric] is not None]]}
        for truth in state['reports']:
            lines += ['## '+truth.title(), '', '| Model | Labelled users | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | MRR@10 | Band ratio | Mean gap |',
                      '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
            for model in models:
                r = model['reports'][truth]
                values = [model['run'], r['ranking_users'], r['macro_precision'], r['macro_recall'],
                          r['macro_ndcg'], r['macro_hit_rate'], r['macro_mrr'], r['macro_band_ratio'], r['gap_mean']]
                lines.append('| '+' | '.join('N/A' if v is None else f'{v:.8f}' if isinstance(v, float) else str(v) for v in values)+' |')
            lines.append('')
            lines += ['Sample mean +/- SD across seeds (not a user confidence interval or an ensemble).', '',
                      '| Model | Metric | mean | SD |', '| --- | --- | ---: | ---: |']
            for family, reports in summary.items():
                for metric, aggregate in reports[truth].items():
                    mean, sd = aggregate['mean'], aggregate['std']
                    lines.append(f"| {family} | {metric} | {mean if mean is not None else 'N/A'} | {sd if sd is not None else 'N/A'} |")
            lines.append('')
        extra = [('rankings.json', json.dumps(rankings, allow_nan=False)+'\n'),
                 ('dual_per_user.json', json.dumps(dual_users, allow_nan=False)+'\n'),
                 ('summary.json', json.dumps(summary, indent=2, allow_nan=False)+'\n'),
                 ('report.md', '\n'.join(lines))]
        if limit:
            from pers.evaluation.top20 import comparison_payload

            comparison, markdown = comparison_payload(models, summary, state['top20_reports'],
                                                      top50_by_truth=state.get('top50_reports'))
            report = 'top-k' if limit == 50 else 'top20'
            if limit == 20:
                full_rankings = {_run_name(*key): [dict(user_id=row.user_id, candidate_set_id=row.candidate_set_id,
                                  items=[_jsonable(vars(item)) for item in row.items]) for row in rows]
                                 for key, rows in state['extended_rankings'].items()}
                extra.append(('rankings-top20.json', json.dumps(full_rankings, allow_nan=False)+'\n'))
            extra += [(f'{report}-summary.json', json.dumps(comparison, indent=2, allow_nan=False)+'\n'),
                      (f'{report}-report.md', markdown)]
            manifest['exploratory_ks'] = [10, 20, 50] if limit == 50 else [10, 20]
        manifest['outputs'] = {name: hashlib.sha256(body.encode('utf-8')).hexdigest()
            for name, body in [payloads[0], *extra]}
        manifest['outputs'].update(state['factor_files'])
        payloads = [payloads[0], *extra]
    verify()
    if not state['output_created']:
        run_dir.mkdir(parents=True)
    if limit == 50:
        ranked_path = run_dir/'rankings-top50.json.gz'
        _write_top50_rankings(ranked_path, state['extended_rankings'])
        manifest['outputs'][ranked_path.name] = _digest(ranked_path)
        verify()
    payloads.append(('manifest.json', json.dumps(manifest, indent=2, allow_nan=False)+'\n'))
    for name, text in payloads:
        with (run_dir / name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
    return run_dir / 'manifest.json'
