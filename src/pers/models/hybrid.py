"""Cutoff-only fusion and fit-free CF transforms (Architecture 10, 11.6).

The CF component alone keeps cold items below warm items. Topics/Difficulty can
raise a cold item in fusion. None is represented as NaN inside numeric panels;
public scorer outputs use None. No labels, rating history or fitted scaler.
"""
from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType

import numpy as np
from scipy.stats import rankdata
import yaml

from pers.data.datasets import _exact_keys
from pers.core.contracts import MAX_RECOMMENDATIONS as K
from pers.models.base import ModelBundle
from pers.models.content import _topic_score
from pers.profiles import effective_proficiency
from pers.recommendation.candidates import _read_view

TRANSFORMS = ('percentile', 'minmax')
TAUS = (100, 200)
VARIANTS = ('hybrid', 'cf_topics', 'cf_difficulty', 'content')
FALLBACK = 8
COLD_ITEM = 16


def weight_grid(variant):
    if variant == 'hybrid':
        return [(a / 10, b / 10, (10-a-b) / 10) for a in range(11) for b in range(11-a)]
    if variant not in VARIANTS:
        raise ValueError('unknown fusion variant')
    if variant == 'content':
        return [(0., b/10, (10-b)/10) for b in range(11)]
    if variant == 'cf_topics':
        return [(a/10, (10-a)/10, 0.) for a in range(11)]
    return [(a/10, 0., (10-a)/10) for a in range(11)]


def normalize_cf(scores, warm, transform):
    scores = np.asarray(scores, dtype=float)
    warm = np.asarray(warm, dtype=bool)
    if (scores.ndim != 1 or warm.shape != scores.shape or np.isinf(scores).any()
            or np.isnan(scores[warm]).any() or transform not in TRANSFORMS):
        raise ValueError('invalid cutoff CF panel or transform')
    out = np.where(np.isnan(scores), np.nan, 0.)
    values = scores[warm]
    n = len(values)
    if n:
        if transform == 'percentile':
            out[warm] = rankdata(values, method='average') / n
        else:
            lo, hi = values.min(), values.max()
            out[warm] = 1. if hi == lo else (1 + (n-1) * (values-lo)/(hi-lo)) / n
    return out


def difficulty_scores(gaps, low, high, tau):
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (low, high, tau)) or low > high or tau <= 0:
        raise ValueError('invalid difficulty band/tau')
    gaps = np.asarray(gaps, dtype=float)
    if np.isinf(gaps).any():
        raise ValueError('nonfinite difficulty gap')
    return np.exp(-np.maximum(np.maximum(low-gaps, gaps-high), 0.) / tau)


def validate_weights(weights):
    if (not isinstance(weights, (tuple, list)) or len(weights) != 3
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in weights)
            or not math.isclose(sum(weights), 1., rel_tol=0, abs_tol=1e-9)):
        raise ValueError('fusion weights must be finite, nonnegative and sum to 1')


def ablation_weights(weights):
    """Drop one component and keep the remaining weights proportional."""
    validate_weights(weights)
    cf, topics, difficulty = weights
    if min(weights) <= 0:
        raise ValueError('ablation source must have three positive component weights')
    return {'cf_topics': (cf/(cf + topics), topics/(cf + topics), 0),
            'cf_difficulty': (cf/(cf + difficulty), 0, difficulty/(cf + difficulty))}


def fuse(components, weights, fallback=None, cold=None):
    """Return scores and actual component mask (CF=1, Topics=2, Difficulty=4).

    Bit 8: CF-only cold-user Content fallback; bit 16: cold item CF floor used.
    Fallback components are frozen P08 weights .5/.5 with the reviewed profile/
    band, tau100. Other mixtures renormalize only enabled available components.
    """
    validate_weights(weights)
    x = np.asarray(components, dtype=float)
    if x.ndim != 2 or x.shape[1] != 3 or np.isinf(x).any():
        raise ValueError('invalid fusion components')
    active = np.isfinite(x) & (np.asarray(weights) > 0)
    applied = active * np.asarray(weights)
    total = applied.sum(axis=1)
    scores = np.full(len(x), np.nan)
    np.divide((np.nan_to_num(x) * applied).sum(axis=1), total, out=scores, where=total > 0)
    masks = (active @ np.array([1, 2, 4], dtype=np.uint8)).astype(np.uint8)
    if tuple(weights) == (1, 0, 0) and fallback is not None:
        fb = np.asarray(fallback, dtype=float)
        if fb.shape != (len(x), 2) or np.isinf(fb).any():
            raise ValueError('invalid frozen Content fallback components')
        missing_cf = np.isnan(x[:, 0])
        available = np.isfinite(fb)
        count = available.sum(axis=1)
        values = np.full(len(x), np.nan)
        np.divide(np.nan_to_num(fb).sum(axis=1), count, out=values, where=count > 0)
        scores[missing_cf] = values[missing_cf]
        masks[missing_cf] = FALLBACK | (available[missing_cf] @ np.array([2, 4], dtype=np.uint8))
    if cold is not None and weights[0] > 0:
        cold = np.asarray(cold, dtype=bool)
        if cold.shape != (len(x),):
            raise ValueError('cold mask differs from component panel')
        masks[cold & active[:, 0]] |= COLD_ITEM
    return scores, masks


def source_name(variant, mask, weights):
    expected = sum(bit for bit, weight in zip((1, 2, 4), weights) if weight > 0)
    if mask == expected:
        return variant
    return f'{variant}_available_{mask:02d}'


def top_indices(scores, k=K):
    """Exact service order when the panel IDs are sorted ascending, as candidates are.

    Partition first, then keep all ties at the boundary before stable ID ordering.
    Missing scores are last; no ID/score-based retrieval removes candidates.
    """
    scores = np.asarray(scores, dtype=float)
    if scores.ndim != 1 or np.isinf(scores).any() or type(k) is not int or k < 1:
        raise ValueError('invalid ranking panel/k')
    if not len(scores):
        return np.array([], dtype=np.intp)
    keys = np.where(np.isnan(scores), -np.inf, scores)
    if np.all(keys == keys[0]):
        return np.arange(min(k, len(keys)))
    if len(keys) > k:
        threshold = np.partition(keys, len(keys)-k)[len(keys)-k]
        chosen = np.flatnonzero(keys >= threshold)
    else:
        chosen = np.arange(len(keys))
    return chosen[np.lexsort((chosen, -keys[chosen]))][:k]


def content_components(profile, ids, catalog, low, high, tau):
    topic, gaps = np.full(len(ids), np.nan), np.full(len(ids), np.nan)
    cache = {}
    for i, pid in enumerate(ids):
        rating, tags = catalog[pid]
        if tags not in cache:
            preference = _topic_score(profile.topic_preferences, tags) if profile is not None and profile.topic_preferences else np.nan
            proficiency, _ = effective_proficiency(profile, tags) if profile is not None else (None, True)
            cache[tags] = preference, proficiency
        topic[i], proficiency = cache[tags]
        if rating is not None and proficiency is not None:
            gaps[i] = rating-proficiency
    return topic, difficulty_scores(gaps, low, high, tau)


def cf_components(scorer, uid, ids):
    raw = scorer.score(uid, ids)
    if set(raw) != set(ids):
        raise ValueError('CF panel differs from candidates')
    if any(source not in ('bpr', 'cold_item', 'user_no_embedding') for _, source in raw.values()):
        raise ValueError('CF fusion requires raw BPR without embedded Content fallback')
    scores = np.array([np.nan if raw[p][0] is None else raw[p][0] for p in ids], dtype=float)
    warm = np.array([raw[p][1] == 'bpr' for p in ids])
    cold = np.array([raw[p][1] == 'cold_item' for p in ids])
    return scores, warm, cold


@dataclass(frozen=True)
class HybridScorer:
    cf: object
    catalog: object
    profiles: object
    low: float
    high: float
    tau: float
    transform: str
    weights: tuple
    variant: str

    def score(self, user_id, candidate_ids):
        ids = sorted(candidate_ids)
        if len(set(ids)) != len(ids) or any(p not in self.catalog for p in ids):
            raise ValueError('duplicate/unknown fusion candidate')
        profile = self.profiles.get(user_id)
        topic, difficulty = content_components(profile, ids, self.catalog, self.low, self.high, self.tau)
        _, fallback_difficulty = content_components(profile, ids, self.catalog, self.low, self.high, 100)
        raw, warm, cold = cf_components(self.cf, user_id, ids)
        scores, masks = fuse(np.column_stack((normalize_cf(raw, warm, self.transform), topic, difficulty)),
            self.weights, np.column_stack((topic, fallback_difficulty)), cold)
        by_id = {p: (None if np.isnan(s) else float(s), source_name(self.variant, int(mask), self.weights))
                 for p, s, mask in zip(ids, scores, masks)}
        return {p: by_id[p] for p in candidate_ids}


def load_hybrid_config(config_path):
    """Validate fixed fusion parameters without training or loading feature data."""
    data = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'challenge_band', 'hybrid'), 'hybrid config')
    band, config = data['challenge_band'], data['hybrid']
    _exact_keys(band, ('delta_low', 'delta_high'), 'hybrid band')
    _exact_keys(config, ('variant', 'transform', 'tau', 'weights'), 'hybrid parameters')
    weights = config['weights']
    validate_weights(weights)
    if (data['schema_version'] != '0.1' or config['transform'] not in TRANSFORMS or config['variant'] not in VARIANTS
            or (config['variant']=='cf_topics' and weights[2] != 0)
            or (config['variant']=='cf_difficulty' and weights[1] != 0)
            or (config['variant']=='content' and weights[0] != 0)):
        raise ValueError('invalid fusion config or disabled component weight')
    difficulty_scores([], band['delta_low'], band['delta_high'], config['tau'])
    return band, config


def train_hybrid(as_of, profiles, cf_bundle, config_path, model_id='hybrid'):
    band, config = load_hybrid_config(config_path)
    weights = config['weights']
    if ((cf_bundle.cutoff, cf_bundle.snapshot_id, cf_bundle.view_id) != (as_of.cutoff, as_of.snapshot_id, as_of.view_id)
            or cf_bundle.family != 'bpr' or getattr(cf_bundle.scorer, 'fallback', None) is not None):
        raise ValueError('fusion requires raw CF bundle from the same as-of cutoff, without fallback')
    if any(uid != p.user_id or p.cutoff != as_of.cutoff or p.source != {
            'view_id':as_of.view_id,'snapshot_id':as_of.snapshot_id} for uid, p in profiles.items()):
        raise ValueError('fusion profile cutoff/user/source mismatch')
    problems = _read_view(as_of, include_events=False)['problems']
    catalog = MappingProxyType({r['problem_id']: (r['rating'], tuple(dict.fromkeys(r.get('tags') or ()))) for r in problems})
    scorer = HybridScorer(cf_bundle.scorer, catalog, MappingProxyType(dict(profiles)),
        band['delta_low'], band['delta_high'], config['tau'], config['transform'], tuple(weights), config['variant'])
    return ModelBundle(model_id, config['variant'], as_of.cutoff, as_of.snapshot_id, as_of.view_id,
        config['variant'], scorer, dict(hybrid=config, challenge_band=band, normalizer_fit=False,
        component_policy='renormalise_available_v0', cf_vertex_fallback='content_0.5_0.5_tau100'))


def pareto_frontier(rows):
    valid = [r for r in rows if r['mean_ndcg'] is not None and r['mean_band_ratio'] is not None]
    return sorted(r['config_id'] for r in valid if not any(
        other['mean_ndcg'] >= r['mean_ndcg'] and other['mean_band_ratio'] >= r['mean_band_ratio']
        and (other['mean_ndcg'] > r['mean_ndcg'] or other['mean_band_ratio'] > r['mean_band_ratio']) for other in valid))
