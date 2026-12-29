"""Demo runtime: score prepared bundles through the shared ranking service, never training or fetching anything.

Each context is built once at startup from the bundle (view, profiles, Content/Popularity, CF factors, Hybrid);
a request only builds the user's candidates and ranks them with the shared `_rank`. Scores are ranking scores,
and proficiency/band positions are proxies, not verified skill.
"""
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from types import MappingProxyType

import duckdb
import numpy as np

from pers.core.contracts import AsOfDataset, MAX_RECOMMENDATIONS, RecommendationRequest
from pers.demo.bundle import CONTEXTS, MODELS, BundleError, ContextBundle, DemoBundle, handle_key
from pers.evaluation.metrics import _load_band
from pers.models.als import AlsScorer
from pers.models.base import ModelBundle
from pers.models.bpr import BprScorer
from pers.models.content import _topic_score, train_content
from pers.models.hybrid import cf_components, content_components, fuse, normalize_cf, train_hybrid
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles, effective_proficiency
from pers.recommendation.candidates import _build_candidates, _candidate_catalog, _read_view
from pers.recommendation.service import _rank

DEFAULT_MODEL = 'hybrid'
MODEL_INFO = {
    'hybrid': ('Hybrid (BPR-MF)', 'BPR-MF kết hợp chủ đề và độ khó vừa thử thách.'),
    'bpr': ('BPR-MF', 'Ưu tiên bài người có lịch sử tương tự đã giải.'),
    'time_bpr': ('Time-aware BPR', 'Như BPR-MF nhưng học nhiều hơn từ các bài giải gần đây.'),
    'als': ('ALS', 'Ưu tiên bài người có lịch sử tương tự đã giải.'),
    'time_als': ('Time-aware ALS', 'Như ALS nhưng giảm trọng số các bài giải đã lâu.'),
    'content': ('Content', 'Ưu tiên bài khớp chủ đề đã làm và vừa sức.'),
    'popularity': ('Popularity', 'Bài nhiều người đã giải nhất, không cá nhân hóa thứ hạng.'),
}
CONTENT_PARTS = {'content': ('topics', 'difficulty'), 'content_topic_only': ('topics',),
                 'content_difficulty_only': ('difficulty',)}
FALLBACK_PREFIXES = ('user_fallback_', 'user_fallback:')  # BPR, ALS
HYBRID_BITS = (('cf', 1), ('topics', 2), ('difficulty', 4))
COMPONENTS = tuple(name for name, _ in HYBRID_BITS)
SCORE_TOLERANCE = 1e-9
COLD_ITEM_BIT = 16
PROBLEM_FILES = ('events', 'problems', 'contests')
RATING_BUCKET = 100
PROFILE_SKILLS_SUFFICIENT, PROFILE_SKILLS_INSUFFICIENT, PROFILE_TOPICS = 12, 6, 10
ESTIMATOR_KEYS = ('quantile', 'window', 'min_evidence', 'tag_min_evidence', 'skill_smoothing_strength')


class UnknownSample(ValueError):
    """The sample ID does not belong to the requested context."""


class UnknownModel(ValueError):
    """The requested context has no such model."""


@dataclass(frozen=True)
class DemoItem:
    problem_id: str
    name: str
    tags: tuple[str, ...]
    rating: int | None
    url: str
    score_source: str
    reasons: tuple[str, ...]
    gap: float | None
    band_position: str | None
    breakdown: dict | None = None  # per-component score of this item; None for the generic list


@dataclass(frozen=True)
class DemoResult:
    result_mode: str
    context: str
    model: str
    data_as_of: datetime
    fallback_flags: tuple[str, ...]
    candidates_after_filter: int
    proficiency_estimate: int | None
    challenge_band: tuple[float, float] | None
    items: tuple[DemoItem, ...]
    profile: dict | None = None  # display-only summary of the user's cutoff profile; None without a known user


@dataclass(frozen=True)
class _Context:
    bundle: ContextBundle
    view: AsOfDataset
    profiles: Mapping
    models: Mapping[str, ModelBundle]
    cf_users: Mapping[str, Mapping[str, int]]  # model -> user index of its CF factors
    popularity: ModelBundle
    band: tuple[float, float]
    catalog: Mapping[str, Mapping]  # problem_id -> problems-view row, for display
    partition: tuple  # (eligible problems, exclusions, counts) shared by every request
    history: Mapping[str, list]
    users: frozenset[str]
    samples: Mapping
    accepted_ratings: Mapping[str, tuple[Mapping[int, int], int]]  # user -> ({rating bucket: AC problems}, AC problems without rating)


def band_position(rating: int | None, proficiency: float | None, low: float, high: float) -> str | None:
    """Same gap definition as the evaluator: within when low <= rating - proficiency <= high."""
    if rating is None or proficiency is None:
        return None
    gap = rating - proficiency
    return 'below' if gap < low else 'above' if gap > high else 'within'


def _as_of(manifest_path: Path) -> AsOfDataset:
    """Both temporal and random views are accepted: their manifests differ only in artifact_kind."""
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    view = AsOfDataset(manifest['view_id'], manifest['snapshot_id'], manifest['cutoff'], manifest['observed_through'],
                       manifest['policy_versions'], {n: manifest_path.parent / (n + '.parquet') for n in PROBLEM_FILES})
    _read_view(view, include_events=False)  # checksums, contract and no future event
    return view


def _factors(path: Path):
    with np.load(path, allow_pickle=False) as data:
        users, items = [str(u) for u in data['users']], [str(i) for i in data['items']]
        arrays = [np.array(data['user_factors']), np.array(data['item_factors'])]
    for array in arrays:
        array.setflags(write=False)
    return arrays[0], arrays[1], MappingProxyType({u: i for i, u in enumerate(users)}), MappingProxyType({i: n for n, i in enumerate(items)})


def _history(path: Path) -> dict:
    history = {}
    with duckdb.connect() as db:
        db.execute('SET threads=1')
        for user, verdict, problem in db.execute('SELECT user_id, verdict, problem_id FROM read_parquet(?)', [str(path)]).fetchall():
            history.setdefault(user, []).append((verdict, problem))
    return history


def _accepted_ratings(view: AsOfDataset, users, catalog: Mapping) -> dict:
    """Per user, the rating histogram of problems with an Accepted event.

    Same filter as `build_profiles` (train-eligible, non-SKIPPED events of the scoring view), so the total matches
    the profile's `accepted_problems` and, in Random AC, held-out pairs stay hidden. Read-only, no new scoring.
    """
    found = {}
    with duckdb.connect() as db:
        db.execute('SET threads=1')
        rows = db.execute(
            "SELECT user_id, problem_id FROM read_parquet(?) WHERE train_activity_eligible AND verdict IS DISTINCT FROM 'SKIPPED' "
            "AND user_id IN (SELECT unnest(?::VARCHAR[])) GROUP BY user_id, problem_id HAVING bool_or(verdict = 'OK')",
            [str(view.views['events']), list(users)]).fetchall()
    for user, problem in rows:
        buckets, unrated = found.setdefault(user, ({}, 0))
        rating = (catalog.get(problem) or {}).get('rating')
        if rating is None:
            found[user] = (buckets, unrated + 1)
        else:
            start = rating // RATING_BUCKET * RATING_BUCKET
            buckets[start] = buckets.get(start, 0) + 1
    return found


def _partition(context: ContextBundle, view: AsOfDataset, tables: Mapping, catalog: Mapping):
    if context.catalog_ids is None:
        return _candidate_catalog(view, tables)
    eligible = {pid: catalog[pid] for pid in sorted(context.catalog_ids)}
    counts = dict(catalog=len(eligible), practice_confirmed=len(eligible), practice_unknown=0, practice_excluded=0,
                  missing_rating=0, global_candidates=len(eligible), already_accepted=0, filtered=0,
                  user_candidates=0, sensitivity_candidates=0)
    return eligible, {}, counts


def _build_context(context: ContextBundle) -> _Context:
    view = _as_of(context.view_manifest)
    tables = _read_view(view, include_events=False)
    catalog = {row['problem_id']: row for row in tables['problems']}
    profiles = build_profiles(view, context.users, context.profiles_config)
    content = train_content(view, profiles, context.content_config)
    popularity = train_popularity(view)
    bpr_factors, als_factors = _factors(context.factors['bpr']), _factors(context.factors['als'])
    identity = (view.cutoff, view.snapshot_id, view.view_id)
    raw = ModelBundle('bpr', 'bpr', *identity, 'bpr', BprScorer(*bpr_factors, None), {})
    models = dict(
        bpr=replace(raw, scorer=replace(raw.scorer, fallback=content.scorer)),
        hybrid=train_hybrid(view, profiles, raw, context.hybrid_config),
        als=ModelBundle('als', 'als', *identity, 'als', AlsScorer(*als_factors, content.scorer), {}),
        content=content, popularity=popularity)
    cf_users = dict(bpr=bpr_factors[2], hybrid=bpr_factors[2], als=als_factors[2])
    for model, family, scorer in (('time_bpr', 'bpr', BprScorer), ('time_als', 'als', AlsScorer)):
        if model in context.factors:
            factors = _factors(context.factors[model])
            models[model] = ModelBundle(model, family, *identity, family, scorer(*factors, content.scorer), {})
            cf_users[model] = factors[2]
    partition = _partition(context, view, tables, catalog)
    if not partition[0]:
        raise BundleError(f'{context.context_id}: no eligible candidate problems at the cutoff')
    return _Context(context, view, MappingProxyType(profiles), MappingProxyType(models),
                    MappingProxyType(cf_users), popularity,
                    _load_band(context.profiles_config), MappingProxyType(catalog), partition,
                    MappingProxyType(_history(context.history)), frozenset(context.users),
                    MappingProxyType({s.sample_id: s for s in context.samples}),
                    MappingProxyType(_accepted_ratings(view, context.users, catalog)))


def _number(value) -> float | None:
    """JSON-safe number: NaN/None become None, never 0."""
    return None if value is None or not np.isfinite(value) else float(value)


def _matched_topics(profile, tags) -> list[dict]:
    """The problem's tags that the user's topic preferences cover, with the user's share on each."""
    shares = ((tag, profile.topic_preferences.get(tag, 0.0)) for tag in dict.fromkeys(tags))
    return [dict(tag=tag, share=round(share, 4)) for tag, share in sorted(shares, key=lambda kv: (-kv[1], kv[0])) if share > 0]


def _reasons(source: str, tags, profile, position) -> tuple[str, ...]:
    for prefix in FALLBACK_PREFIXES:
        if source.startswith(prefix):
            source = source[len(prefix):]
    if source in ('bpr', 'als'):
        parts = {'cf'}
    elif source in CONTENT_PARTS:
        parts = set(CONTENT_PARTS[source])
    elif source == 'hybrid':
        parts = {'cf', 'topics', 'difficulty'}
    elif match := re.fullmatch(r'hybrid_available_(\d+)', source):
        mask = int(match.group(1))
        parts = {name for name, bit in HYBRID_BITS if mask & bit}
        if mask & COLD_ITEM_BIT and mask & 7 == 7:
            parts.discard('cf')  # cold item: the CF value is only a floor, not evidence
    else:
        parts = set()  # cold_item, no_evidence: no component is claimed
    if 'topics' in parts and not set(tags) & set(profile.topic_preferences):
        parts.discard('topics')
    if 'difficulty' in parts and position != 'within':
        parts.discard('difficulty')
    return tuple(name for name, _ in HYBRID_BITS if name in parts)


def _partial(source: str) -> bool:
    """True when a hybrid mask lacks a component; the cold-item bit alone (all three present) is not partial."""
    return int(source.rsplit('_', 1)[1]) & 7 != 7


def _url(contest_id: int, index: str) -> str:
    if contest_id < 100000:
        return f'https://codeforces.com/problemset/problem/{contest_id}/{index}'
    return f'https://codeforces.com/gym/{contest_id}/problem/{index}'


def utc_text(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


class DemoRuntime:
    def __init__(self, bundle: DemoBundle, contexts: Mapping[str, _Context]):
        self.bundle = bundle
        self._contexts = contexts

    @classmethod
    def from_bundle(cls, bundle: DemoBundle) -> 'DemoRuntime':
        return cls(bundle, {name: _build_context(bundle.contexts[name]) for name in CONTEXTS})

    def info(self) -> dict:
        contexts, tags, ratings = [], set(), []
        for name in CONTEXTS:
            context = self._contexts[name]
            eligible = context.partition[0].values()
            tags.update(tag for problem in eligible for tag in problem['tags'] or ())
            ratings += [problem['rating'] for problem in eligible if problem['rating'] is not None]
            contexts.append(dict(
                id=name, label=context.bundle.label, description=context.bundle.description,
                data_as_of=utc_text(context.view.cutoff),
                models=[dict(id=model, label=MODEL_INFO[model][0], description=MODEL_INFO[model][1]) for model in MODELS if model in context.models],
                default_model=DEFAULT_MODEL,
                samples=[dict(sample_id=s.sample_id, label=s.label, group=s.group) for s in context.bundle.samples]))
        if not ratings:
            raise BundleError('no rated candidate problem in any context')
        return dict(bundle_id=self.bundle.bundle_id, contexts=contexts, tags=sorted(tags),
                    rating_range=dict(min=min(ratings), max=max(ratings)))

    def resolve(self, context: str, *, handle: str | None, sample_id: str | None) -> str | None:
        """Internal user ID of a sample or handle in this context; None when the handle is not in the offline bundle."""
        if handle is None and sample_id is None:
            raise ValueError('handle or sample_id required; use recommend(user_id=None) for the generic list')
        state = self._context(context)
        if sample_id is not None:
            if sample_id not in state.samples:
                raise UnknownSample('sample does not belong to this context')
            return state.samples[sample_id].user_id
        user = self.bundle.handle_index.get(handle_key(handle)) if handle is not None else None
        return user if user in state.users else None

    def unavailable(self, context: str, model: str) -> DemoResult:
        state = self._context(context)
        self._model(state, model)
        return DemoResult('unavailable_offline', context, model, state.view.cutoff, (), 0, None, None, ())

    def recommend(self, context: str, model: str, user_id: str | None, k: int, filters: Mapping) -> DemoResult:
        state = self._context(context)
        self._model(state, model)
        if type(k) is not int or not 1 <= k <= MAX_RECOMMENDATIONS:
            raise ValueError(f'k must be an integer from 1 to {MAX_RECOMMENDATIONS}')
        filters = {key: value for key, value in filters.items() if value is not None}
        if user_id is None:
            return self._generic(state, context, model, k, filters)
        if user_id not in state.users:
            return self.unavailable(context, model)
        rows = [dict(user_id=user_id, verdict=verdict, problem_id=problem) for verdict, problem in state.history.get(user_id, ())]
        candidates = _build_candidates(state.view, user_id, filters, {'events': rows}, catalog=state.partition)
        bundle = state.models[model]
        result = _rank(RecommendationRequest(user_id, k, filters, bundle.model_id), bundle, candidates, state.view, state.catalog)
        profile, (low, high) = state.profiles[user_id], state.band
        flags = set()
        if model in state.cf_users and user_id not in state.cf_users[model]:  # Content/Popularity have no user factors
            flags.add('missing_user_factor')
        if profile.global_proficiency is None:
            flags.add('no_proficiency')
        breakdowns = self._breakdowns(state, model, user_id, candidates.problem_ids, result.ranked.items, profile)
        items = []
        for entry in result.ranked.items:
            proficiency, _ = effective_proficiency(profile, entry.tags)
            position = band_position(entry.rating, proficiency, low, high)
            source = entry.score_source
            if entry.score is None:
                flags.add('missing_score')
            if source == 'cold_item' or (source.startswith('hybrid_available_') and int(source.rsplit('_', 1)[1]) & COLD_ITEM_BIT):
                flags.add('cold_item')
            if source.startswith('hybrid_available_') and _partial(source):
                flags.add('partial_components')
            items.append(self._item(state, entry, source, _reasons(source, entry.tags, profile, position),
                                    None if proficiency is None or entry.rating is None else entry.rating - proficiency, position,
                                    breakdowns.get(entry.problem_id)))
        estimate = None if profile.global_proficiency is None else round(profile.global_proficiency)
        return DemoResult('fallback' if 'missing_user_factor' in flags else 'personalized', context, model, state.view.cutoff,
                          tuple(sorted(flags)), result.candidate_count, estimate,
                          None if estimate is None else (low, high), tuple(items),
                          self._profile(state, user_id, profile))

    @staticmethod
    def _profile(state: _Context, user_id: str, profile) -> dict:
        """Whitelisted, display-only view of the cutoff profile; never the user ID or raw submissions."""
        counts = profile.evidence_counts
        skills = sorted(profile.skills.items(), key=lambda kv: (-kv[1].evidence_weight, kv[0]))
        enough = [kv for kv in skills if kv[1].sufficient][:PROFILE_SKILLS_SUFFICIENT]
        thin = [kv for kv in skills if not kv[1].sufficient][:PROFILE_SKILLS_INSUFFICIENT]
        topics = sorted(profile.topic_preferences.items(), key=lambda kv: (-kv[1], kv[0]))
        shown = topics[:PROFILE_TOPICS]
        buckets, unrated = state.accepted_ratings.get(user_id, ({}, 0))
        histogram = []
        if buckets:
            histogram = [dict(rating=start, count=buckets.get(start, 0))
                         for start in range(min(buckets), max(buckets) + RATING_BUCKET, RATING_BUCKET)]
        return dict(
            global_proficiency=None if profile.global_proficiency is None else round(profile.global_proficiency),
            counts=dict(accepted=counts['accepted_problems'], attempted=counts['interacted_problems'],
                        attempted_not_accepted=counts['interacted_problems'] - counts['accepted_problems'],
                        accepted_rated=sum(buckets.values()), accepted_unrated=unrated),
            skills=[dict(tag=tag, value=round(skill.value), evidence=round(skill.evidence_weight, 2), sufficient=skill.sufficient)
                    for tag, skill in enough + thin],
            skill_tags=dict(sufficient=counts['tags_sufficient'], insufficient=counts['tags_insufficient']),
            topic_preferences=[dict(tag=tag, share=round(share, 4)) for tag, share in shown],
            topic_other_share=round(max(0.0, 1 - sum(share for _, share in shown)), 4) if shown else None,
            rating_distribution=dict(bucket_size=RATING_BUCKET, buckets=histogram),
            estimator={key: profile.estimator_params[key] for key in ESTIMATOR_KEYS},
            flags=sorted(profile.missing_flags))

    def _breakdowns(self, state: _Context, model: str, user_id: str, candidate_ids, ranked, profile) -> dict:
        """Component scores of the returned items, from the model's own scoring functions on the same candidate panel.

        Display only: the ranking above is untouched. An item whose recomputed total differs from its ranking score
        gets no breakdown rather than a wrong one.
        """
        scorer = state.models[model].scorer
        if model == 'hybrid':
            return self._hybrid_breakdowns(scorer, user_id, candidate_ids, ranked, profile)
        return {entry.problem_id: found for entry in ranked
                if (found := self._cf_breakdown(scorer, entry, profile)) is not None}

    @staticmethod
    def _hybrid_breakdowns(scorer, user_id, candidate_ids, ranked, profile) -> dict:
        ids = sorted(candidate_ids)
        topic, difficulty = content_components(profile, ids, scorer.catalog, scorer.low, scorer.high, scorer.tau)
        _, fallback = content_components(profile, ids, scorer.catalog, scorer.low, scorer.high, 100)
        raw, warm, cold = cf_components(scorer.cf, user_id, ids)
        panel = np.column_stack((normalize_cf(raw, warm, scorer.transform), topic, difficulty))
        scores, _ = fuse(panel, scorer.weights, np.column_stack((topic, fallback)), cold)
        row = {problem_id: index for index, problem_id in enumerate(ids)}
        weights = np.asarray(scorer.weights, dtype=float)
        found = {}
        for entry in ranked:
            index = row[entry.problem_id]
            values = panel[index]
            applied = np.where(np.isfinite(values) & (weights > 0), weights, 0.0)
            total = applied.sum()
            if entry.score is None or total <= 0 or abs(scores[index] - entry.score) > SCORE_TOLERANCE:
                continue
            proficiency, _ = effective_proficiency(profile, entry.tags)
            gap = None if proficiency is None or entry.rating is None else entry.rating - proficiency
            details = dict(
                cf=dict(transform=scorer.transform, raw_score=_number(raw[index]), cold_item=bool(cold[index])),
                topics=dict(matched=_matched_topics(profile, entry.tags)),
                difficulty=dict(gap=_number(gap), band_low=scorer.low, band_high=scorer.high, tau=scorer.tau,
                                distance=None if gap is None else max(scorer.low - gap, gap - scorer.high, 0.0)))
            components = []
            for column, name in enumerate(COMPONENTS):
                share = applied[column] / total
                value = _number(values[column])
                components.append(dict(
                    id=name, value=value, weight=float(weights[column]), applied_weight=float(share),
                    contribution=None if value is None else float(share * value), **details[name]))
            found[entry.problem_id] = dict(model='hybrid', score=entry.score, components=components)
        return found

    @staticmethod
    def _cf_breakdown(scorer, entry, profile) -> dict | None:
        """ALS/BPR show only their CF score (raw, unscaled); Content, also as their cold-user fallback, shows its parts."""
        source = entry.score_source
        if source in ('als', 'bpr', 'cold_item'):
            return dict(model='cf', score=entry.score, components=[dict(
                id='cf', value=entry.score, weight=None, applied_weight=None, contribution=None,
                transform=None, raw_score=entry.score, cold_item=source == 'cold_item')])
        content = scorer if source in CONTENT_PARTS else getattr(scorer, 'fallback', None)
        if not (source in CONTENT_PARTS or source.startswith(FALLBACK_PREFIXES)) or content is None or profile is None or entry.score is None:
            return None
        topic = _topic_score(profile.topic_preferences, entry.tags) if profile.topic_preferences else None
        difficulty = content._difficulty_score(profile, entry.rating, entry.tags)
        values = (topic, difficulty)
        weights = (content.weight_topic, content.weight_difficulty)
        total = sum(weight for weight, value in zip(weights, values) if value is not None)
        if total <= 0:
            return None
        proficiency, _ = effective_proficiency(profile, entry.tags)
        gap = None if proficiency is None or entry.rating is None else entry.rating - proficiency
        details = dict(
            topics=dict(matched=_matched_topics(profile, entry.tags)),
            difficulty=dict(gap=_number(gap), band_low=content.delta_low, band_high=content.delta_high, tau=content.tau,
                            distance=None if gap is None else max(content.delta_low - gap, gap - content.delta_high, 0.0)))
        components = []
        for name, value, weight in (('topics', topic, weights[0]), ('difficulty', difficulty, weights[1])):
            share = 0.0 if value is None else weight / total
            components.append(dict(id=name, value=value, weight=float(weight), applied_weight=float(share),
                                   contribution=None if value is None else float(share * value), **details[name]))
        if abs(sum(c['contribution'] or 0.0 for c in components) - entry.score) > SCORE_TOLERANCE:
            return None
        return dict(model='content', score=entry.score, components=components)

    def _generic(self, state: _Context, context: str, model: str, k: int, filters: dict) -> DemoResult:
        candidates = _build_candidates(state.view, 'generic', filters, {'events': []}, catalog=state.partition)
        bundle = state.popularity
        result = _rank(RecommendationRequest('generic', k, filters, bundle.model_id), bundle, candidates, state.view, state.catalog)
        items = tuple(self._item(state, entry, entry.score_source, (), None, None) for entry in result.ranked.items)
        return DemoResult('generic_fallback', context, model, state.view.cutoff, (), result.candidate_count, None, None, items)

    @staticmethod
    def _item(state, entry, source, reasons, gap, position, breakdown=None) -> DemoItem:
        problem = state.catalog[entry.problem_id]
        return DemoItem(entry.problem_id, problem['name'], entry.tags, entry.rating,
                        _url(problem['contest_id'], problem['problem_index']), source, reasons, gap, position, breakdown)

    def _context(self, context: str) -> _Context:
        if context not in self._contexts:
            raise ValueError(f'unknown context: {context}')
        return self._contexts[context]

    @staticmethod
    def _model(state: _Context, model: str) -> str:
        if model not in state.models:
            raise UnknownModel(f'model not available in this context: {model}')
        return model
