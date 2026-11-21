"""Offline evaluator metrics (Architecture 12). Inputs: RankedLists, LabelSets, reference profiles, a band config.

Pure computation: loads no label files or run inputs. Every metric is a proxy over the top K items only; a metric
without a denominator is None (not applicable), never 0.
"""
import math
from pathlib import Path
from typing import Mapping, Sequence, Protocol

import numpy as np
import yaml

from pers.core.contracts import MAX_RECOMMENDATIONS, EvaluationReport, RankedList, UserEvaluation, UserProfile
from pers.profiles import effective_proficiency

K = MAX_RECOMMENDATIONS
GAP_QUANTILES = (0.1, 0.25, 0.5, 0.75, 0.9)  # reporting levels only; numpy default (linear) method


class RankingLabels(Protocol):
    """Evaluator relevance contract; temporal and random labels keep separate provenance."""
    user_id: str
    candidate_set_id: str
    problem_ids: tuple[str, ...]


def _load_band(config_path: Path) -> tuple[float, float]:
    config = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    if not isinstance(config, dict) or config.get('schema_version') != '0.1':
        raise ValueError('invalid evaluation config fields')
    band = config.get('challenge_band')
    if band is None:
        raise ValueError('config has no resolved challenge_band block (values pending approval)')
    if not isinstance(band, dict) or set(band) != {'delta_low', 'delta_high'}:
        raise ValueError('invalid challenge_band fields')
    low, high = band['delta_low'], band['delta_high']
    for value in (low, high):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('challenge_band values must be finite numbers')
    if low > high:
        raise ValueError('challenge_band requires delta_low <= delta_high')
    return low, high


def _unique_by_user(records, kind: str) -> dict:
    by_user = {record.user_id: record for record in records}
    if len(by_user) != len(records):
        raise ValueError(f'duplicate user in {kind}')
    return by_user


def _user_evaluation(ranking: RankedList, labels: RankingLabels, profile: UserProfile, low, high) -> UserEvaluation:
    top = ranking.items[:K]
    positives = set(labels.problem_ids)
    hits = [rank for rank, entry in enumerate(top, 1) if entry.problem_id in positives]
    recall = ndcg = None
    if positives:
        recall = len(hits) / len(positives)
        ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(len(positives), K) + 1))
        ndcg = sum(1 / math.log2(rank + 1) for rank in hits) / ideal
    gaps, uncertain = [], 0
    for entry in top:
        proficiency, is_uncertain = effective_proficiency(profile, entry.tags)
        valid = entry.rating is not None and proficiency is not None
        gaps.append((entry.problem_id, float(entry.rating - proficiency) if valid else None))
        uncertain += valid and is_uncertain
    valid_gaps = [gap for _, gap in gaps if gap is not None]
    ratio = sum(low <= gap <= high for gap in valid_gaps) / len(valid_gaps) if valid_gaps else None
    return UserEvaluation(ranking.user_id, ranking.candidate_set_id, len(top), len(positives), recall, ndcg,
                          tuple(gaps), len(valid_gaps), len(top) - len(valid_gaps), uncertain, ratio,
                          precision=len(hits)/K if positives else None,
                          hit=int(bool(hits)) if positives else None,
                          reciprocal_rank=(1/hits[0] if hits else 0.) if positives else None)


def _macro(values) -> float | None:
    values = list(values)
    return float(np.mean(values)) if values else None


def evaluate(rankings: Sequence[RankedList], labels: Sequence[RankingLabels], reference_profiles: Mapping[str, UserProfile],
             config_path: Path) -> EvaluationReport:
    low, high = _load_band(config_path)
    ranked, labelled = _unique_by_user(rankings, 'rankings'), _unique_by_user(labels, 'labels')
    if set(ranked) != set(labelled):
        raise ValueError('rankings and labels must cover exactly the same users')
    missing_profiles = set(ranked) - set(reference_profiles)
    if missing_profiles:
        raise ValueError(f'{len(missing_profiles)} users have no reference profile')
    for user_id, ranking in ranked.items():
        if ranking.candidate_set_id != labelled[user_id].candidate_set_id:
            raise ValueError('ranking and labels refer to different candidate sets')
    users = tuple(_user_evaluation(ranking, labelled[user_id], reference_profiles[user_id], low, high)
                  for user_id, ranking in ranked.items())
    labelled_users = [record for record in users if record.positives]
    with_ratio = [record for record in users if record.band_ratio is not None]
    gaps = [gap for record in users for _, gap in record.item_gaps if gap is not None]
    return EvaluationReport(
        K, low, high, users, len(users), len(labelled_users), len(users) - len(labelled_users),
        _macro(record.recall for record in labelled_users), _macro(record.ndcg for record in labelled_users),
        len(with_ratio), len(users) - len(with_ratio), _macro(record.band_ratio for record in with_ratio),
        _macro(gaps), {level: float(np.quantile(gaps, level)) for level in GAP_QUANTILES} if gaps else None,
        sum(record.list_length for record in users), len(gaps), sum(record.missing_items for record in users),
        sum(record.uncertain_items for record in users), sum(record.list_length < K for record in users),
        macro_precision=_macro(record.precision for record in labelled_users),
        macro_hit_rate=_macro(record.hit for record in labelled_users),
        macro_mrr=_macro(record.reciprocal_rank for record in labelled_users))
