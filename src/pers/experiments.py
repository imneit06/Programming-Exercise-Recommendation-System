"""Validation experiment runner (Architecture 4 'experiments', 11.3, 11.5): Popularity, Content and BPR-MF on the
same Validation features, through the guarded runner. Validation only; no Test labels, no parameter selection.

Callbacks given to pers.core.execution.execute_validation: train_and_score sees only ValidationFeatures; the
evaluator is the only place future Validation labels appear. Per-seed reports stay side by side; nothing is
aggregated across seeds, ranked or compared here (P09/P10 analysis plan). Timings and memory are bookkeeping only.
"""
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import re
import statistics
import subprocess
import time

import numpy as np
import yaml

from pers.core.contracts import RecommendationRequest
from pers.core.execution import execute_validation
from pers.core.paths import config_root, record_path, resolve_path
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.models.bpr import train_bpr
from pers.models.content import train_content
from pers.models.hybrid import load_hybrid_config, train_hybrid
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import recommend_many

KEYS = ('schema_version', 'run_config', 'profiles_config', 'content_config', 'bpr_config', 'seeds', 'run_id',
        'output_root')
SUB_CONFIGS = ('profiles_config', 'content_config', 'bpr_config')
TIMING_NOTE = ('wall-clock seconds from time.perf_counter. train_seconds: the trainer call only (bpr: interaction matrix '
               'plus fit; content: catalog read; popularity: count query). score_seconds: recommend_many over all users '
               '(catalog read and ranking), not candidate-set building. features.profiles_seconds and '
               'features.candidate_sets_seconds: shared build_profiles and build_candidate_sets, counted once and '
               'included in no model train/score seconds. Per-model-run started_at/finished_at are UTC and span '
               'train plus score and optional factor saving. factor_save_seconds records optional factor persistence '
               'and is excluded from score_seconds.')
DEFINITIONS = {
    'users_with_fallback': 'users whose top-k holds any score_source other than the model primary source; a list '
                           'with only a missing score (missing_score flag) also counts',
    'users_empty': 'users whose ranked list has no items',
    'score_source_counts': 'returned top-k items per score_source, summed over users',
    'candidates': 'size of each user candidate set built once at the cutoff and shared by every model run; '
                  'users_with_empty_candidate_set counts users with no candidates; median is over users',
    'total_positives': 'sum over users of future-window positive labels (evaluator denominator, not a model input)',
    'users_evaluated / ranking_users / users_without_labels': 'all users / users with at least one positive / users with none',
    'macro_hit_rate / macro_mrr': 'top-10 mean(any hit) / mean(1/first-hit rank or 0); same labelled-user cohort as '
                                'Recall/NDCG for each relevance; no-label users are N/A; supplementary, no selection change',
    'gap_mean / gap_quantiles': 'pooled over all valid top-k items of all users (an item is valid when its rating and the '
                                'reference proficiency are known), not averaged per user; per-user gaps are item_gaps in per_user.json',
    'per_user.candidates': 'size of that user candidate set (shared by every model run)',
    'per_user.fallback_flags': 'non-primary score sources in that user top-k, plus missing_score when an item has no score '
                               '(the service RecommendationResult flags)',
    'per_user.score_sources': 'score_source of each top-k item, aligned one to one with item_gaps (rank order)'}
MEMORY_METHOD = ('windows_peak_working_set_bytes: process-lifetime peak read after each model run, '
                 'not a per-run peak; None on other platforms')


def _utc(value: datetime) -> str:
    return value.isoformat().replace('+00:00', 'Z')


def _reference(root: Path, value, name: str) -> tuple[Path, str]:
    _exact_keys(value, ('path', 'sha256'), name)
    if not isinstance(value['path'], str) or not value['path'].strip():
        raise ValueError(f'{name} path required')
    if not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256']):
        raise ValueError(f'{name} sha256 required')
    return _path(root, value['path']), value['sha256']


def _load_experiments(config_path: Path) -> dict:
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    if isinstance(data, dict) and 'pending_user_approval' in data:
        raise ValueError('experiments config is a template with parameters pending user approval; '
                         'resolve and pin them before running Validation')
    optional = tuple(name for name in ('models', 'relevances', 'save_factors', 'hybrid_config') if isinstance(data, dict) and name in data)
    _exact_keys(data, (*KEYS, *optional), 'experiments config')
    models = data.get('models', ['popularity', 'content', 'bpr'])
    relevances = data.get('relevances', ['solved'])
    if (not isinstance(models, list) or not models or any(m not in ('popularity', 'content', 'bpr', 'hybrid') for m in models)
            or len(set(models)) != len(models)):
        raise ValueError('models must be unique supported names')
    if ('hybrid' in models) != ('hybrid_config' in data) or ('hybrid' in models and not {'content','bpr'}<=set(models)):
        raise ValueError('hybrid requires pinned hybrid_config and selected content/bpr baselines')
    if type(data.get('save_factors', False)) is not bool or (data.get('save_factors') and 'bpr' not in models):
        raise ValueError('save_factors must be boolean and requires BPR')
    if relevances not in (['solved'], ['solved', 'attempted']):
        raise ValueError('relevances must be solved or solved followed by attempted')
    if data['schema_version'] != '0.1':
        raise ValueError('unsupported experiments config version')
    seeds = data['seeds']
    if (not isinstance(seeds, list) or len(seeds) < 3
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


def _peak_working_set() -> int | None:
    if platform.system() != 'Windows':
        return None
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage',
                                                 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
                                                 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]

    try:
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        kernel.K32GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        if not kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return None
        return int(counters.PeakWorkingSetSize)
    except (OSError, AttributeError):
        return None


def _jsonable(value):
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_jsonable(item) for item in value]
    if isinstance(value, datetime):
        return _utc(value)
    if isinstance(value, np.generic):
        return value.item()
    return value


def _artifacts(artifacts) -> dict:
    """Audit summary of a bundle: index mappings become count + hash, never a dump."""
    out = {}
    for key, value in artifacts.items():
        if key.endswith('_index'):
            digest = hashlib.sha256(json.dumps(sorted(value.items()), separators=(',', ':')).encode()).hexdigest()
            out[key] = {'count': len(value), 'sha256': digest}
        else:
            out[key] = _jsonable(value)
    return out


def _fallback_stats(rows) -> dict:
    """rows: (RankedList, fallback_flags) per user. Counts over returned items only."""
    sources: dict[str, int] = {}
    for ranked, _ in rows:
        for item in ranked.items:
            sources[item.score_source] = sources.get(item.score_source, 0) + 1
    return {'users_total': len(rows), 'users_with_fallback': sum(bool(flags) for _, flags in rows),
            'users_empty': sum(not ranked.items for ranked, _ in rows), 'score_source_counts': dict(sorted(sources.items()))}


def _candidate_summary(counts: Mapping[str, int]) -> dict:
    values = list(counts.values())
    return {'users_total': len(values), 'users_with_empty_candidate_set': sum(value == 0 for value in values),
            'total': sum(values), 'min': min(values, default=None), 'median': statistics.median(values) if values else None,
            'max': max(values, default=None)}


def _report_summary(report) -> dict:
    summary = {name: _jsonable(getattr(report, name)) for name in report.__dataclass_fields__ if name != 'users'}
    summary['total_positives'] = sum(user.positives for user in report.users)
    return summary


def _user_rows(report, candidate_counts: Mapping[str, int], rows) -> list:
    """rows: (RankedList, fallback_flags) per user of this model run."""
    by_user = {ranked.user_id: (ranked, flags) for ranked, flags in rows}
    return [{**{name: _jsonable(getattr(user, name)) for name in user.__dataclass_fields__},
             'candidates': candidate_counts[user.user_id], 'fallback_flags': list(by_user[user.user_id][1]),
             'score_sources': [item.score_source for item in by_user[user.user_id][0].items]} for user in report.users]


def _run_name(label: str, seed: int | None) -> str:
    return label if seed is None else f'{label}/seed-{seed}'


def _git(args, root: Path) -> str | None:
    try:
        result = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def _environment(root: Path) -> dict:
    versions = {name: metadata.version(name) for name in ('numpy', 'scipy', 'duckdb', 'implicit')}
    status = _git(['status', '--porcelain'], root)
    return {'python': platform.python_version(), 'system': platform.system(), 'dependencies': versions,
            'code_revision': _git(['rev-parse', 'HEAD'], root),
            'working_tree_dirty': None if status is None else bool(status)}


def run_validation(config_path: Path, *, diagnostics=None) -> Path:
    """Run selected baselines on Validation features; return the new run manifest path."""
    config_path = Path(config_path).resolve()
    data = _load_experiments(config_path)  # a pending template stops here, before any path is resolved
    if diagnostics is not None and data.get('save_factors'):
        raise ValueError('diagnostics manages its own factor files; disable save_factors')
    if diagnostics is not None and 'hybrid' in data.get('models',[]):
        raise ValueError('BPR diagnostics requires a baseline-only recipe')
    root = config_root(config_path)
    run_config = _path(root, data['run_config'])
    sub = {name: _reference(root, data[name], name) for name in
           (*SUB_CONFIGS, *(('hybrid_config',) if 'hybrid_config' in data else ()))}
    pinned = {'experiments_config': (config_path, _digest(config_path)),
              'run_config': (run_config, _digest(run_config)),
              **{name: (path, digest) for name, (path, digest) in sub.items()}}
    source_paths = tuple(Path(__file__).resolve().parent.rglob('*.py'))
    source_hashes = {path: _digest(path) for path in source_paths}

    def verify() -> None:
        for name, (path, digest) in pinned.items():
            if _digest(path) != digest:
                raise ValueError(f'{name} changed or does not match its pinned checksum')
        if any(_digest(path) != digest for path, digest in source_hashes.items()):
            raise ValueError('source changed during Validation run')

    verify()
    environment = _environment(Path(__file__).resolve().parents[2])  # a missing package fails before any heavy work
    profiles_path, content_path, bpr_path = (sub[name][0] for name in SUB_CONFIGS)
    if _load_band(profiles_path) != _load_band(content_path):
        raise ValueError('profiles and content configs must declare the same challenge_band')
    hybrid_path=sub['hybrid_config'][0] if 'hybrid_config' in sub else None
    if hybrid_path is not None:
        band,hybrid_parameters=load_hybrid_config(hybrid_path)
        if hybrid_parameters['variant']!='hybrid':
            raise ValueError('four-method run requires full hybrid variant, not an ablation')
        if _load_band(profiles_path)!=(band['delta_low'],band['delta_high']):
            raise ValueError('profiles, content and hybrid must declare the same challenge_band')
    run_dir = resolve_path(root, _path(root, data['output_root']) / data['run_id'])
    if not run_dir.resolve().is_relative_to(root.resolve()):
        raise ValueError('Validation output must stay inside the workspace')
    if run_dir.exists():
        raise ValueError(f'run folder already exists: {run_dir}')

    state = {'runs': {}, 'started': datetime.now(timezone.utc), 'output_created': False, 'factor_files': {}}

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
            return bundle, [(label, seed, result.ranked, result.fallback_flags) for result in results]

        selected = data.get('models', ['popularity', 'content', 'bpr'])
        if 'popularity' in selected:
            _, records = run('popularity', None, lambda: train_popularity(as_of))
            yield from records
        if 'content' in selected:
            content, records = run('content', None, lambda: train_content(as_of, profiles, content_path))
            yield from records
        elif 'bpr' in selected:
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
                    _, records = run('hybrid',seed,build_hybrid)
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
        if 'attempted' in data.get('relevances', ['solved']):
            from pers.evaluation.run_inputs import load_validation_labels
            attempted = load_validation_labels(run_config, expected_context_id=state['features'].context_id,
                                               relevance='attempted')
            state['reports']['attempted'] = {key: evaluate([ranked for ranked, _ in rows], attempted.labels,
                state['profiles'], profiles_path) for key, rows in groups.items()}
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
    payloads = [(name, json.dumps(body, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
                for name, body in (('per_user.json', per_user), ('manifest.json', manifest))]
    if 'relevances' in data or data.get('save_factors'):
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
        manifest['outputs'] = {name: hashlib.sha256(body.encode('utf-8')).hexdigest()
            for name, body in [payloads[0], *extra]}
        manifest['outputs'].update(state['factor_files'])
        payloads = [payloads[0], *extra, ('manifest.json', json.dumps(manifest, indent=2, allow_nan=False)+'\n')]
    verify()
    if not state['output_created']:
        run_dir.mkdir(parents=True)
    for name, text in payloads:
        with (run_dir / name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
    return run_dir / 'manifest.json'
