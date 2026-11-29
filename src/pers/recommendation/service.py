"""Shared ranking service: candidates -> one scorer call -> deterministic top-k (Architecture 4, 10.3).

Inputs are an AsOfDataset and a ModelBundle built on it; labels never reach this module. Ranking scores are not
calibrated probabilities. Order: score descending, missing scores last, ties by problem ID ascending.
"""
import math
from numbers import Real

from pers.core.contracts import AsOfDataset, CandidateSet, RankedItem, RankedList, RecommendationResult
from pers.models.base import ModelBundle
from pers.recommendation.candidates import _read_view, build_candidate_sets, build_candidates


def recommend(request, bundle: ModelBundle, as_of: AsOfDataset,
              candidate_set: CandidateSet | None = None) -> RecommendationResult:
    return recommend_many([request], bundle, as_of, None if candidate_set is None else [candidate_set])[0]


def recommend_many(requests, bundle: ModelBundle, as_of: AsOfDataset, candidate_sets=None) -> list[RecommendationResult]:
    """Results in request order. Supplied candidate_sets align with requests and must be built with their filters."""
    requests = list(requests)
    if (bundle.view_id, bundle.snapshot_id, bundle.cutoff) != (as_of.view_id, as_of.snapshot_id, as_of.cutoff):
        raise ValueError('model bundle was not built on this as-of view')
    if any(request.model_id != bundle.model_id for request in requests):
        raise ValueError('request names a different model than the bundle')
    catalog = {row['problem_id']: row for row in _read_view(as_of, include_events=False)['problems']}
    if candidate_sets is None:
        candidate_sets = _candidate_sets(requests, as_of)
    candidate_sets = list(candidate_sets)
    if len(candidate_sets) != len(requests):
        raise ValueError('one candidate set per request is required')
    for request, candidate_set in zip(requests, candidate_sets):
        if (candidate_set.user_id, candidate_set.view_id, candidate_set.snapshot_id, candidate_set.cutoff) != (
                request.user_id, as_of.view_id, as_of.snapshot_id, as_of.cutoff):
            raise ValueError('candidate set does not match the request and as-of view')
    return [_rank(request, bundle, candidate_set, as_of, catalog)
            for request, candidate_set in zip(requests, candidate_sets)]


def _candidate_sets(requests, as_of):
    # Unfiltered requests share one batched events scan; filtered ones go through build_candidates.
    plain = [i for i, request in enumerate(requests) if not request.filters]
    built = dict(zip(plain, build_candidate_sets(as_of, [requests[i].user_id for i in plain])))
    return [built[i] if i in built else build_candidates(as_of, request.user_id, request.filters)
            for i, request in enumerate(requests)]


def _score(value):
    if not isinstance(value, tuple) or len(value) != 2:
        raise ValueError('scorer entries must be (score, score_source) pairs')
    score, source = value
    if score is not None:
        if isinstance(score, bool) or not isinstance(score, Real) or not math.isfinite(score):
            raise ValueError('scorer returned a score that is neither a finite number nor None')
        score = float(score)
    return score, source


def _rank_items(bundle, candidate_set, catalog, k):
    ids = list(candidate_set.problem_ids)
    scores = bundle.scorer.score(candidate_set.user_id, ids) if ids else {}
    if set(scores) != set(ids):
        raise ValueError('scorer must return exactly one entry per candidate ID')
    return _items_from_scores({pid: _score(value) for pid, value in scores.items()}, catalog, k)


def _items_from_scores(scored, catalog, k):
    items = []
    order = sorted(scored, key=lambda p: (scored[p][0] is None, -(scored[p][0] or 0.0), p))
    for problem_id in order[:k]:
        score, source = scored[problem_id]
        problem = catalog.get(problem_id) or {}
        items.append(RankedItem(problem_id, score, source, problem.get('rating'),
                                tuple(dict.fromkeys(problem.get('tags') or ()))))
    return tuple(items)


def rank_offline_top20(bundle: ModelBundle, as_of: AsOfDataset, candidate_sets) -> list[RankedList]:
    return rank_offline(bundle, as_of, candidate_sets, k=20)


def rank_offline(bundle: ModelBundle, as_of: AsOfDataset, candidate_sets, *, k: int) -> list[RankedList]:
    """Score the full candidate sets once for an offline comparison."""
    if type(k) is not int or k not in (20, 50):
        raise ValueError('offline extended ranking supports k=20 or k=50')
    context = as_of.view_id, as_of.snapshot_id, as_of.cutoff
    if (bundle.view_id, bundle.snapshot_id, bundle.cutoff) != context:
        raise ValueError('model bundle was not built on this as-of view')
    catalog = {row['problem_id']: row for row in _read_view(as_of, include_events=False)['problems']}
    rankings = []
    for candidate in candidate_sets:
        if (candidate.view_id, candidate.snapshot_id, candidate.cutoff) != context:
            raise ValueError('candidate set does not match the as-of view')
        rankings.append(RankedList(candidate.user_id, candidate.candidate_set_id,
                                   _rank_items(bundle, candidate, catalog, k)))
    return rankings


def _rank(request, bundle, candidate_set, as_of, catalog) -> RecommendationResult:
    items = _rank_items(bundle, candidate_set, catalog, request.k)
    flags = {item.score_source for item in items} - {bundle.primary_source}
    if any(item.score is None for item in items):
        flags.add('missing_score')
    return RecommendationResult('ok' if items else 'empty', 'personalized',
                                RankedList(request.user_id, candidate_set.candidate_set_id, items),
                                len(candidate_set.problem_ids), len(items), bundle.model_id, as_of.cutoff, tuple(sorted(flags)))
