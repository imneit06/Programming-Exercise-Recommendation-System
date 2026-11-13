"""Validation experiment runner (Architecture 4 'experiments', 11.2, 11.3, 11.5): Popularity, Content and BPR-MF on the
same Validation features, through the guarded runner; schema 0.2 adds the three Hybrid ablation variants for the six
scoring configurations of 11.2, with BPR trained once per seed. Validation only; no Test labels, no parameter selection.

Callbacks given to pers.core.execution.execute_validation: train_and_score sees only ValidationFeatures; the
evaluator is the only place future Validation labels appear. Per-seed reports stay side by side; nothing is
aggregated across seeds, ranked or compared here (P09/P10 analysis plan). Timings and memory are bookkeeping only.
"""
from collections.abc import Mapping
import dataclasses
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
from pers.core.paths import config_root, record_path
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.models.bpr import train_bpr
from pers.models.content import train_content
from pers.models.hybrid import SCORING_MATRIX, _load_config as _load_hybrid, train_hybrid
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import recommend_many

KEYS = ('schema_version', 'run_config', 'profiles_config', 'content_config', 'bpr_config', 'seeds', 'run_id',
        'output_root')
SUB_CONFIGS = ('profiles_config', 'content_config', 'bpr_config')
VERSIONS = ('0.1', '0.2')
HYBRID_VARIANTS = ('cf_topics', 'cf_difficulty', 'cf_topics_difficulty')  # the CF-only variant is the `bpr` label
TIMING_NOTE = ('wall-clock seconds from time.perf_counter. train_seconds: the trainer call only (bpr: interaction matrix '
               'plus fit; content: catalog read; popularity: count query). score_seconds: recommend_many over all users '
               '(catalog read and ranking), not candidate-set building. features.profiles_seconds and '
               'features.candidate_sets_seconds: shared build_profiles and build_candidate_sets, counted once and '
               'included in no model train/score seconds. Per-model-run started_at/finished_at are UTC and span '
               'train plus score.')
SHARED_BPR_NOTE = ('Schema 0.2: BPR is trained once per seed with no fallback; the bpr run and the Hybrid variants of '
                   'that seed share its factors. That training time is counted in the bpr run train_seconds only; the '
                   'Hybrid variants train_seconds cover building the Hybrid scorer.')
DEFINITIONS = {
    'users_with_fallback': 'users whose top-k holds any score_source other than the model primary source; a list '
                           'with only a missing score (missing_score flag) also counts',
    'users_empty': 'users whose ranked list has no items',
    'score_source_counts': 'returned top-k items per score_source, summed over users',
    'candidates': 'size of each user candidate set built once at the cutoff and shared by every model run; '
                  'users_with_empty_candidate_set counts users with no candidates; median is over users',
    'total_positives': 'sum over users of future-window positive labels (evaluator denominator, not a model input)',
    'users_evaluated / ranking_users / users_without_labels': 'all users / users with at least one positive / users with none',
    'gap_mean / gap_quantiles': 'pooled over all valid top-k items of all users (an item is valid when its rating and the '
                                'reference proficiency are known), not averaged per user; per-user gaps are item_gaps in per_user.json',
    'per_user.candidates': 'size of that user candidate set (shared by every model run)',
    'per_user.fallback_flags': 'non-primary score sources in that user top-k, plus missing_score when an item has no score '
                               '(the service RecommendationResult flags)',
    'per_user.score_sources': 'score_source of each top-k item, aligned one to one with item_gaps (rank order)'}
HYBRID_DEFINITIONS = {
    'hybrid_score_sources': 'hybrid rows: hybrid, hybrid_cold_item (CF cold item) and hybrid_missing_<components> '
                            '(components joined by +, e.g. hybrid_missing_cf+difficulty); cold and missing markers '
                            'combine, e.g. hybrid_cold_item_missing_difficulty',
    'hybrid_fallback_flags': 'per_user.fallback_flags of hybrid rows hold every score source other than hybrid '
                             '(hybrid_cold_item and every hybrid_missing_*), plus missing_score when an item has no score',
    'fallback_paths_differ': 'bpr keeps the Content fallback for users without an embedding (user_fallback_content*), '
                             'while the Hybrid variants renormalise over the components still available instead; '
                             'fallback paths therefore differ between variants, so ablation deltas are not the pure '
                             'contribution of the scorer (Architecture 11.5)'}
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
    version = data.get('schema_version') if isinstance(data, dict) else None
    _exact_keys(data, KEYS + (('hybrid_configs',) if version == '0.2' else ()), 'experiments config')
    if version not in VERSIONS:
        raise ValueError('unsupported experiments config version')
    seeds = data['seeds']
    if (not isinstance(seeds, list) or len(seeds) < 3 or len(set(seeds)) != len(seeds)
            or any(type(seed) is not int or seed < 0 for seed in seeds)):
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


def _hybrid_check(profiles_path: Path, hybrid_paths: Mapping[str, Path]) -> None:
    """Cross-config consistency of the Hybrid variants; fails before any heavy work."""
    loaded = {variant: _load_hybrid(path) for variant, path in hybrid_paths.items()}
    band = _load_band(profiles_path)
    if any((hybrid_band['delta_low'], hybrid_band['delta_high']) != band for hybrid_band, _ in loaded.values()):
        raise ValueError('hybrid configs and the profiles config must declare the same challenge_band')
    if len({json.dumps(hybrid['normalizer'], sort_keys=True) for _, hybrid in loaded.values()}) != 1:
        raise ValueError('hybrid configs must declare the same normalizer (id and cold_gap)')
    for variant, (_, hybrid) in loaded.items():
        if {name for name, enabled in hybrid['components'].items() if enabled} != SCORING_MATRIX[variant][1]:
            raise ValueError(f'hybrid config {variant} components do not match the scoring matrix')


def run_validation(config_path: Path) -> Path:
    """Run Popularity, Content and BPR-MF (schema 0.2: plus the Hybrid variants) on Validation features; return the new
    run manifest path."""
    config_path = Path(config_path).resolve()
    data = _load_experiments(config_path)  # a pending template stops here, before any path is resolved
    root = config_root(config_path)
    run_config = _path(root, data['run_config'])
    sub = {name: _reference(root, data[name], name) for name in SUB_CONFIGS}
    hybrid = {}
    if data['schema_version'] == '0.2':
        _exact_keys(data['hybrid_configs'], HYBRID_VARIANTS, 'hybrid_configs')
        hybrid = {variant: _reference(root, data['hybrid_configs'][variant], f'hybrid_configs.{variant}')
                  for variant in HYBRID_VARIANTS}
    hybrid_pins = {f'hybrid_config.{variant}': reference for variant, reference in hybrid.items()}
    pinned = {'experiments_config': (config_path, _digest(config_path)),
              **{name: (path, digest) for name, (path, digest) in {**sub, **hybrid_pins}.items()}}

    def verify() -> None:
        for name, (path, digest) in pinned.items():
            if _digest(path) != digest:
                raise ValueError(f'{name} changed or does not match its pinned checksum')

    verify()
    environment = _environment(Path(__file__).resolve().parents[2])  # a missing package fails before any heavy work
    profiles_path, content_path, bpr_path = (sub[name][0] for name in SUB_CONFIGS)
    if _load_band(profiles_path) != _load_band(content_path):
        raise ValueError('profiles and content configs must declare the same challenge_band')
    if hybrid:
        _hybrid_check(profiles_path, {variant: path for variant, (path, _) in hybrid.items()})
    run_dir = _path(root, data['output_root']) / data['run_id']
    if run_dir.exists():
        raise ValueError(f'run folder already exists: {run_dir}')

    state = {'runs': {}, 'started': datetime.now(timezone.utc)}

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

        def run(label, seed, train):
            started = datetime.now(timezone.utc)
            began = time.perf_counter()
            bundle = train()
            trained = time.perf_counter()
            requests = [RecommendationRequest(user, K, {}, bundle.model_id) for user in features.user_ids]
            results = recommend_many(requests, bundle, as_of, candidate_sets)
            scored = time.perf_counter()
            finished = datetime.now(timezone.utc)
            state['runs'][(label, seed)] = dict(
                model_id=bundle.model_id, family=bundle.family, primary_source=bundle.primary_source,
                artifacts=_artifacts(bundle.artifacts),
                started_at=_utc(started), finished_at=_utc(finished),
                timing={'train_seconds': trained - began, 'score_seconds': scored - trained},
                peak_memory_bytes=_peak_working_set())
            return bundle, [(label, seed, result.ranked, result.fallback_flags) for result in results]

        _, records = run('popularity', None, lambda: train_popularity(as_of))
        yield from records
        content, records = run('content', None, lambda: train_content(as_of, profiles, content_path))
        yield from records
        for seed in data['seeds']:
            if not hybrid:
                _, records = run('bpr', seed, lambda: train_bpr(as_of, bpr_path, seed, fallback=content.scorer))
                yield from records
                continue
            shared = {}  # BPR is trained once per seed, without fallback; the bpr run only attaches the Content fallback

            def train_cf():
                shared['cf'] = cf = train_bpr(as_of, bpr_path, seed, fallback=None)
                return dataclasses.replace(
                    cf, scorer=dataclasses.replace(cf.scorer, fallback=content.scorer),
                    artifacts={**cf.artifacts, 'has_user_fallback': True})

            _, records = run('bpr', seed, train_cf)
            yield from records
            for variant in HYBRID_VARIANTS:
                _, records = run(variant, seed, lambda: train_hybrid(
                    as_of, profiles, hybrid[variant][0], shared['cf'], model_id=variant))
                yield from records
        verify()  # after the last record, so a change blocks the run before labels are loaded

    def evaluator(rankings, labels):
        verify()  # evaluate() reads the profiles config's challenge_band again
        groups: dict = {}
        for label, seed, ranked, flags in rankings:
            groups.setdefault((label, seed), []).append((ranked, flags))
        results = {key: (evaluate([ranked for ranked, _ in rows], labels.labels, state['profiles'], profiles_path),
                         _fallback_stats(rows), rows) for key, rows in groups.items()}
        verify()  # evaluate() re-read the profiles config for every group
        return results

    results = execute_validation(run_config, train_and_score, evaluator)
    features = state['features']
    as_of = features.as_of
    models = [dict(run=_run_name(label, seed), model=label, seed=seed, **state['runs'][(label, seed)], fallback=fallback,
                   report=_report_summary(report)) for (label, seed), (report, fallback, _) in results.items()]
    if hybrid:
        for model in models:
            model['variant'] = model['model']
            if model['seed'] is not None:
                model['shared_bpr'] = {'seed': model['seed'], 'trained_once_per_seed': True}
    manifest = {
        'schema_version': data['schema_version'], 'run_id': data['run_id'], 'stage': 'validation', 'test_labels_loaded': False,
        'future_labels_used_by_trainers': False,
        'started_at': _utc(state['started']), 'finished_at': _utc(datetime.now(timezone.utc)),
        'configs': {'experiments_config': {'path': record_path(config_path, root), 'sha256': pinned['experiments_config'][1]},
                    'run_config': {'path': record_path(run_config, root), 'sha256': _digest(run_config)},
                    **{name: {'path': record_path(path, root), 'sha256': digest}
                       for name, (path, digest) in {**sub, **hybrid_pins}.items()}},
        'features': {'context_id': features.context_id, 'freeze_id': features.freeze_id,
                     'protocol_version': features.protocol_version, 'snapshot_id': as_of.snapshot_id,
                     'view_id': as_of.view_id, 'cutoff': _utc(as_of.cutoff), 'observed_through': _utc(as_of.observed_through),
                     'policy_versions': dict(features.policy_versions), 'users': len(features.user_ids),
                     'candidates': _candidate_summary(state['candidate_counts']),
                     'profiles_seconds': state['profiles_seconds'],
                     'candidate_sets_seconds': state['candidate_sets_seconds']},
        'seeds': data['seeds'], 'k': K, 'memory_method': MEMORY_METHOD,
        'timing_note': f'{TIMING_NOTE} {SHARED_BPR_NOTE}' if hybrid else TIMING_NOTE,
        'definitions': {**DEFINITIONS, **HYBRID_DEFINITIONS} if hybrid else DEFINITIONS,
        'environment': dict(environment, bpr_num_threads=state['runs'][('bpr', data['seeds'][0])]['artifacts']['num_threads']),
        'models': models}
    if hybrid:
        manifest['scoring_matrix'] = [
            {'name': name, 'run_label': 'bpr' if name == 'cf' else name, 'family': family, 'components': sorted(components)}
            for name, (family, components) in SCORING_MATRIX.items()]
    per_user = {_run_name(label, seed): _user_rows(report, state['candidate_counts'], rows)
                for (label, seed), (report, _, rows) in results.items()}
    # manifest.json goes last: its presence marks a complete run folder
    payloads = [(name, json.dumps(body, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
                for name, body in (('per_user.json', per_user), ('manifest.json', manifest))]
    run_dir.mkdir(parents=True)
    for name, text in payloads:
        with (run_dir / name).open('x', encoding='utf-8') as stream:
            stream.write(text)
    return run_dir / 'manifest.json'
