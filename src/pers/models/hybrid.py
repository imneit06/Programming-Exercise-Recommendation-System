"""Difficulty-aware Hybrid (Architecture 10.2, 10.3, 11.6): CF + Topics + Difficulty over ALL of a user's candidates.

Hybrid is not a rerank of the CF top-10: every candidate gets one fused score and the shared ranking service ranks them.
It takes an already-trained BPR bundle (`train_bpr(..., fallback=None)`) and never trains or retrains BPR, so the CF
variants of one run share factors, config and seed. It reads only problem metadata from the as-of view and cutoff-only
user profiles; never labels, attempts or scores of other users. Scores are ranking scores, not probabilities.

CF normaliser (per user, per call, over the candidate list passed in; stateless, nothing is fitted or learned; a filtered
request is therefore normalised over the filtered set). Only the CF score is normalised; Topics and Difficulty are already
in [0, 1]. Warm = source 'bpr', cold = source 'cold_item'; any other CF source (None score, 'user_no_embedding',
'user_fallback_*') means CF is unavailable for that candidate.
  - rank_percentile: p = (#warm scores < s + 0.5 * #warm scores == s) / n_warm (mid-rank: ties share one p, p in (0, 1)).
  - min_max: p = (s - min) / (max - min) over warm scores; p = 1.0 when max == min.
  - warm CF = cold_gap + (1 - cold_gap) * p, in [cold_gap, 1]; cold CF = exactly 0.0, so a cold item is always strictly
    below every warm item on the CF component (user decision 2026-11-13; never popularity, never random).

Missing evidence (Architecture 10.3): same candidate policy as Content ('renormalise_available_v0'): the weights of the
enabled components that are available are renormalised among themselves; disabled components contribute nothing; with no
available enabled weight the score is missing (None), never 0.0. The source records the cold CF and the missing
components: 'hybrid', 'hybrid_cold_item', 'hybrid_missing_cf', 'hybrid_cold_item_missing_difficulty',
'hybrid_missing_cf+difficulty'. Weights and tau come from a required config (no defaults); fixed by the declared grid in
Architecture 11.6, not here.
"""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import yaml

from pers.core.contracts import AsOfDataset, UserProfile
from pers.models.base import ModelBundle, Scorer
from pers.models.content import COMPONENT_POLICY, _topic_score, difficulty_score
from pers.recommendation.candidates import _read_view

SOURCE = 'hybrid'
SCORING_MATRIX: Mapping[str, tuple[str, frozenset[str]]] = MappingProxyType({
    'popularity': ('popularity', frozenset()),
    'content': ('content', frozenset({'topics', 'difficulty'})),
    'cf': ('cf', frozenset({'cf'})),
    'cf_topics': ('hybrid', frozenset({'cf', 'topics'})),
    'cf_difficulty': ('hybrid', frozenset({'cf', 'difficulty'})),
    'cf_topics_difficulty': ('hybrid', frozenset({'cf', 'topics', 'difficulty'}))})
COMPONENTS = ('cf', 'topics', 'difficulty')
WEIGHT_KEYS = ('alpha', 'beta', 'gamma')  # CF, Topics, Difficulty
NORMALIZERS = ('rank_percentile', 'min_max')
WARM = 'bpr'
COLD = 'cold_item'


def _number(value, name, ok):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not ok(value):
        raise ValueError(f'invalid hybrid config {name}')
    return value


def _block(config, name, keys):
    block = config[name]
    if not isinstance(block, dict) or set(block) != set(keys):
        raise ValueError(f'invalid {name} fields')
    return block


def _load_config(config_path: Path) -> tuple[dict, dict]:
    config = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    if (not isinstance(config, dict) or config.get('schema_version') != '0.1'
            or set(config) != {'schema_version', 'challenge_band', 'hybrid'}):
        raise ValueError('invalid hybrid config fields')
    band = _block(config, 'challenge_band', ('delta_low', 'delta_high'))  # same block the evaluator reads (11.3)
    hybrid = _block(config, 'hybrid', ('components', 'weights', 'tau', 'normalizer'))
    _number(band['delta_low'], 'delta_low', lambda v: True)
    _number(band['delta_high'], 'delta_high', lambda v: v >= band['delta_low'])
    components = _block(hybrid, 'components', COMPONENTS)
    if any(not isinstance(components[name], bool) for name in COMPONENTS):
        raise ValueError('invalid hybrid config components')
    if not components['cf']:
        raise ValueError('invalid hybrid config components: cf must be enabled')
    weights = _block(hybrid, 'weights', WEIGHT_KEYS)
    for name in WEIGHT_KEYS:
        _number(weights[name], name, lambda v: v >= 0)
    if not math.isclose(sum(weights[name] for name in WEIGHT_KEYS), 1.0, rel_tol=0, abs_tol=1e-9):
        raise ValueError('hybrid weights must sum to 1')
    if any(not components[component] and weights[key] != 0 for component, key in zip(COMPONENTS, WEIGHT_KEYS)):
        raise ValueError('a disabled hybrid component must have weight 0')
    _number(hybrid['tau'], 'tau', lambda v: v > 0)
    normalizer = _block(hybrid, 'normalizer', ('id', 'cold_gap'))
    if normalizer['id'] not in NORMALIZERS:
        raise ValueError('invalid hybrid config normalizer id')
    _number(normalizer['cold_gap'], 'cold_gap', lambda v: 0 < v < 1)
    return band, hybrid


def _normalised_cf(raw: Mapping[str, tuple[float | None, str]], normalizer: str, cold_gap: float) -> dict[str, float]:
    """CF component value per candidate that has CF evidence (see the module docstring); others are absent."""
    warm = {pid: score for pid, (score, source) in raw.items() if source == WARM and score is not None}
    ordered = sorted(warm.values())
    out = {pid: 0.0 for pid, (score, source) in raw.items() if source == COLD and score is not None}
    for pid, score in warm.items():
        if normalizer == 'rank_percentile':
            left = bisect_left(ordered, score)
            p = (left + 0.5 * (bisect_right(ordered, score) - left)) / len(ordered)
        else:
            p = 1.0 if ordered[-1] == ordered[0] else (score - ordered[0]) / (ordered[-1] - ordered[0])
        out[pid] = cold_gap + (1 - cold_gap) * p
    return out


@dataclass(frozen=True, eq=False)
class HybridScorer:
    cf: Scorer  # an already-trained BPR scorer; never trained here
    catalog: Mapping[str, tuple[int | float | None, tuple[str, ...]]]  # problem_id -> (rating, unique tags)
    profiles: Mapping[str, UserProfile]
    delta_low: float
    delta_high: float
    tau: float
    enabled: Mapping[str, bool]  # component -> enabled
    weights: Mapping[str, float]  # component -> weight
    normalizer: str
    cold_gap: float

    def score(self, user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]:
        unknown = [problem_id for problem_id in candidate_ids if problem_id not in self.catalog]
        if unknown:
            raise ValueError(f'{len(unknown)} candidate IDs are not in the model catalog')
        profile = self.profiles.get(user_id)
        has_topic = profile is not None and bool(profile.topic_preferences)
        raw = self.cf.score(user_id, candidate_ids)
        cf = _normalised_cf(raw, self.normalizer, self.cold_gap)
        cold = {pid for pid, (_, source) in raw.items() if source == COLD}
        out = {}
        for problem_id in candidate_ids:
            rating, tags = self.catalog[problem_id]
            values = {'cf': cf.get(problem_id),
                      'topics': _topic_score(profile.topic_preferences, tags)
                      if self.enabled['topics'] and has_topic else None,
                      'difficulty': difficulty_score(profile, rating, tags, self.delta_low, self.delta_high, self.tau)
                      if self.enabled['difficulty'] else None}
            used = [(self.weights[name], values[name]) for name in COMPONENTS
                    if self.enabled[name] and values[name] is not None]
            missing = [name for name in COMPONENTS if self.enabled[name] and values[name] is None]
            source = (SOURCE + ('_cold_item' if problem_id in cold else '')
                      + ('_missing_' + '+'.join(sorted(missing)) if missing else ''))
            total = sum(weight for weight, _ in used)
            out[problem_id] = (None if total == 0 else float(sum(weight * value for weight, value in used) / total), source)
        return out


def train_hybrid(as_of: AsOfDataset, profiles: Mapping[str, UserProfile], config_path: Path,
                 cf: ModelBundle | None, model_id: str = 'hybrid') -> ModelBundle:
    problems = _read_view(as_of, include_events=False)['problems']  # fails closed on a mismatched view or future event
    band, hybrid = _load_config(config_path)
    if cf is None:
        raise ValueError('cf bundle is required: Hybrid takes an already-trained BPR bundle')
    if cf.family != 'bpr':
        raise ValueError('cf must be a BPR bundle')
    if (cf.view_id, cf.snapshot_id, cf.cutoff) != (as_of.view_id, as_of.snapshot_id, as_of.cutoff):
        raise ValueError('cf bundle was built on a different view, snapshot or cutoff')
    catalog = MappingProxyType({row['problem_id']: (row['rating'], tuple(dict.fromkeys(row.get('tags') or ())))
                                for row in problems})
    normalizer = hybrid['normalizer']
    enabled = MappingProxyType(dict(hybrid['components']))
    weights = MappingProxyType({name: hybrid['weights'][key] for name, key in zip(COMPONENTS, WEIGHT_KEYS)})
    scorer = HybridScorer(cf.scorer, catalog, MappingProxyType(dict(profiles)), band['delta_low'], band['delta_high'],
                          hybrid['tau'], enabled, weights, normalizer['id'], normalizer['cold_gap'])
    artifacts = {'component_policy': COMPONENT_POLICY, 'challenge_band': dict(band),
                 'hybrid': {key: dict(value) if isinstance(value, dict) else value for key, value in hybrid.items()},
                 'components': sorted(name for name in COMPONENTS if enabled[name]),
                 'normalizer': {'id': normalizer['id'], 'cold_gap': normalizer['cold_gap'], 'fitted_on': 'none'},
                 'cf_model_id': cf.model_id, 'cf_seed': cf.artifacts['seed'], 'cf_bpr': dict(cf.artifacts['bpr']),
                 'estimator_versions': tuple(sorted({p.estimator_version for p in profiles.values()})),
                 'catalog_problems': len(catalog)}
    return ModelBundle(model_id, 'hybrid', as_of.cutoff, as_of.snapshot_id, as_of.view_id, SOURCE, scorer, artifacts)
