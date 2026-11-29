"""Shared report serialization and run bookkeeping, independent of trainers."""
from collections.abc import Mapping
from datetime import datetime
import hashlib
import json
import platform
import statistics

import numpy as np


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

