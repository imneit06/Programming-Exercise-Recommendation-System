"""Content-based baseline (Architecture 10.1, 10.2): topic fit plus difficulty suitability, no collaborative signal.

Reads only problem metadata from the as-of view and cutoff-only user profiles; never labels, attempts or CF scores.
The challenge band, tau and the two weights come from a required config (no defaults); they are fixed by the
declared grid in Architecture 11.6, not here. Scores are ranking scores, not probabilities.

Missing evidence (Architecture 10.3): a component the user/item has no evidence for is left out and the weights of the
available components are renormalised; the source records which components were used. This policy is a candidate
('renormalise_available_v0'), not a locked G3 choice.
"""
from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import yaml

from pers.core.contracts import AsOfDataset, UserProfile
from pers.models.base import ModelBundle
from pers.profiles import effective_proficiency
from pers.recommendation.candidates import _read_view

SOURCE = 'content'
TOPIC_ONLY = 'content_topic_only'
DIFFICULTY_ONLY = 'content_difficulty_only'
NO_EVIDENCE = 'content_no_evidence'
COMPONENT_POLICY = 'renormalise_available_v0'


def _number(value, name, ok):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not ok(value):
        raise ValueError(f'invalid content config {name}')
    return value


def _block(config, name, keys):
    block = config[name]
    if not isinstance(block, dict) or set(block) != keys:
        raise ValueError(f'invalid {name} fields')
    return block


def _load_config(config_path: Path) -> tuple[dict, dict]:
    config = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    if (not isinstance(config, dict) or config.get('schema_version') != '0.1'
            or set(config) != {'schema_version', 'challenge_band', 'content'}):
        raise ValueError('invalid content config fields')
    band = _block(config, 'challenge_band', {'delta_low', 'delta_high'})  # same block the evaluator reads (11.3)
    content = _block(config, 'content', {'weight_topic', 'weight_difficulty', 'tau'})
    _number(band['delta_low'], 'delta_low', lambda v: True)
    _number(band['delta_high'], 'delta_high', lambda v: v >= band['delta_low'])
    _number(content['weight_topic'], 'weight_topic', lambda v: v >= 0)
    _number(content['weight_difficulty'], 'weight_difficulty', lambda v: v >= 0)
    if not math.isclose(content['weight_topic'] + content['weight_difficulty'], 1.0, rel_tol=0, abs_tol=1e-9):
        raise ValueError('content weights must sum to 1')
    _number(content['tau'], 'tau', lambda v: v > 0)
    return band, content


def _topic_score(preferences: Mapping[str, float], tags: tuple[str, ...]) -> float:
    if not tags:
        return 0.0
    dot = sum(preferences.get(tag, 0.0) for tag in tags)
    norm = math.sqrt(sum(share * share for share in preferences.values())) * math.sqrt(len(tags))
    return dot / norm


def difficulty_score(profile: UserProfile | None, rating, tags, delta_low: float, delta_high: float,
                     tau: float) -> float | None:
    """exp(-distance / tau), distance of rating - effective proficiency to the band; None without evidence."""
    if profile is None or rating is None:
        return None
    proficiency, _ = effective_proficiency(profile, tags)
    if proficiency is None:
        return None
    gap = rating - proficiency
    distance = max(delta_low - gap, gap - delta_high, 0.0)
    return math.exp(-distance / tau)


@dataclass(frozen=True)
class ContentScorer:
    catalog: Mapping[str, tuple[int | float | None, tuple[str, ...]]]  # problem_id -> (rating, unique tags)
    profiles: Mapping[str, UserProfile]
    delta_low: float
    delta_high: float
    weight_topic: float
    weight_difficulty: float
    tau: float

    def score(self, user_id: str, candidate_ids: list[str]) -> dict[str, tuple[float | None, str]]:
        unknown = [problem_id for problem_id in candidate_ids if problem_id not in self.catalog]
        if unknown:
            raise ValueError(f'{len(unknown)} candidate IDs are not in the model catalog')
        profile = self.profiles.get(user_id)
        has_topic = profile is not None and bool(profile.topic_preferences)
        out = {}
        for problem_id in candidate_ids:
            rating, tags = self.catalog[problem_id]
            topic = _topic_score(profile.topic_preferences, tags) if has_topic else None
            difficulty = difficulty_score(profile, rating, tags, self.delta_low, self.delta_high, self.tau)
            parts = [(weight, value, source) for weight, value, source in (
                (self.weight_topic, topic, TOPIC_ONLY), (self.weight_difficulty, difficulty, DIFFICULTY_ONLY))
                if value is not None]
            total = sum(weight for weight, _, _ in parts)
            if total == 0:  # nothing available, or only components whose weight is zero
                out[problem_id] = (None, NO_EVIDENCE)
            else:
                source = SOURCE if len(parts) == 2 else parts[0][2]
                out[problem_id] = (float(sum(weight * value for weight, value, _ in parts) / total), source)
        return out


def train_content(as_of: AsOfDataset, profiles: Mapping[str, UserProfile], config_path: Path,
                  model_id: str = 'content') -> ModelBundle:
    problems = _read_view(as_of, include_events=False)['problems']  # fails closed on a mismatched view or future event
    band, content = _load_config(config_path)
    catalog = MappingProxyType({row['problem_id']: (row['rating'], tuple(dict.fromkeys(row.get('tags') or ())))
                                for row in problems})
    scorer = ContentScorer(catalog, MappingProxyType(dict(profiles)), band['delta_low'], band['delta_high'],
                           content['weight_topic'], content['weight_difficulty'], content['tau'])
    artifacts = {'component_policy': COMPONENT_POLICY, 'challenge_band': dict(band), 'content': dict(content),
                 'estimator_versions': tuple(sorted({p.estimator_version for p in profiles.values()})),
                 'catalog_problems': len(catalog)}
    return ModelBundle(model_id, 'content', as_of.cutoff, as_of.snapshot_id, as_of.view_id, SOURCE, scorer, artifacts)
