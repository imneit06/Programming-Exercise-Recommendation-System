"""Evaluator-only P09 diagnostics. Rating history never becomes a model feature.

Practice-AC frequency over all candidates measures observed future relevance,
not the probability of solving an attempted problem. No Test access here.
"""
from collections import defaultdict
import itertools
import math

import duckdb
import numpy as np
from scipy.stats import spearmanr

from pers.core.contracts import utc_datetime
from pers.core.provenance import _digest
from pers.data.freeze import _reference
from pers.data.run_inputs import _verified_validation
from pers.data.temporal import _query_rows


def estimator_grid():
    return [dict(quantile=q, window=w, min_evidence=n)
            for q, w, n in itertools.product((0.5, 0.7, 0.8, 0.9), ('all', '12_months'), (5, 10))]


def latest_ratings(rows, cutoff, users):
    cutoff = utc_datetime(cutoff, 'rating cutoff')
    users = set(users)
    latest, audit = {}, dict(future_or_cutoff_rows=0, missing_or_invalid_rows=0)
    for row in rows:
        uid = row['user_id']
        if uid not in users:
            continue
        if row['event_time'] is None:
            audit['missing_or_invalid_rows'] += 1
            continue
        event = utc_datetime(row['event_time'], 'rating event_time')
        if event >= cutoff:
            audit['future_or_cutoff_rows'] += 1
            continue
        rating = row['new_rating']
        # Latest event is chosen before checking its value; never fall back to an
        # older rated event when the latest event says unrated or is malformed.
        if uid not in latest or event > latest[uid][0]:
            latest[uid] = (event, set())
        if event == latest[uid][0]:
            latest[uid][1].add(rating if type(rating) is int and rating > 0 else None)
    ratings, ambiguous = {}, []
    for uid, (_, values) in latest.items():
        if len(values) != 1:
            ambiguous.append(uid)
        elif None not in values:
            ratings[uid] = next(iter(values))
        else:
            audit['missing_or_invalid_rows'] += 1
    audit.update(users=len(users), with_rating=len(ratings), missing_users=len(users) - len(ratings),
                 ambiguous_latest_users=sorted(ambiguous))
    return ratings, audit


def load_rating_reference(run_config, expected_context_id):
    """Read only the pinned rating table, filtered by event time, for analysis.

    Current observation of old rating events is a retrospective reference, not
    proof of historical availability. In particular this bypass never applies
    to trainers, profile builders, scorers or candidate construction.
    """
    features, recipe, root, _ = _verified_validation(run_config)
    if features.context_id != expected_context_id:
        raise ValueError('rating reference feature context differs')
    path, publication = _reference(root, recipe['normalized_manifest'], {})
    if (publication.get('status') != 'complete'
            or publication.get('artifact_kind') != 'normalized_observations_not_as_of'
            or publication['contract']['snapshot_id'] != features.as_of.snapshot_id):
        raise ValueError('invalid normalized rating parent')
    table = path.parent / 'rating_changes.parquet'
    expected = publication['outputs']['rating_changes.parquet']
    if _digest(table) != expected:
        raise ValueError('rating reference checksum mismatch')
    with duckdb.connect() as db:
        # No submission/problem table or Test-cutoff view is opened here.
        rows = list(_query_rows(db, 'SELECT to_json(t) FROM (SELECT user_id, event_time, new_rating FROM read_parquet(?) '
                            'WHERE event_time < ?::TIMESTAMPTZ AND user_id IN (SELECT unnest(?::VARCHAR[]))) t',
                            [str(table), features.as_of.cutoff.isoformat(), list(features.user_ids)]))
    ratings, audit = latest_ratings(rows, features.as_of.cutoff, features.user_ids)
    audit.update(table_sha256=expected, cutoff=features.as_of.cutoff.isoformat(),
                 basis='latest event_time strictly before cutoff; retrospective observation; analysis only',
                 historical_availability_verified=False, future_rows_not_loaded=True)
    return ratings, audit, {path: recipe['normalized_manifest']['sha256'], table: expected}


def correlation(proficiency, ratings, users=None):
    users = sorted(set(proficiency) & set(ratings) if users is None else set(users))
    pairs = [(proficiency.get(u), ratings.get(u)) for u in users
             if proficiency.get(u) is not None and ratings.get(u) is not None]
    rho = None
    if len(pairs) >= 2:
        x, y = zip(*pairs)
        if len(set(x)) > 1 and len(set(y)) > 1:
            rho = float(spearmanr(x, y).statistic)
    errors = [a - b for a, b in pairs]
    return dict(users=len(pairs), spearman=rho,
                mean_signed_difference=float(np.mean(errors)) if errors else None,
                mae=float(np.mean(np.abs(errors))) if errors else None)


def distribution(values):
    values = [v for v in values if v is not None]
    if not values:
        return dict(count=0, min=None, median=None, p90=None, max=None)
    return dict(count=len(values), min=float(min(values)), median=float(np.median(values)),
                p90=float(np.quantile(values, 0.9)), max=float(max(values)))


def user_curve(ids, gaps, positives):
    if len(ids) != len(gaps) or len(set(ids)) != len(ids) or not set(positives) <= set(ids):
        raise ValueError('curve labels/candidates/gaps mismatch')
    bins = defaultdict(lambda: [0, 0])
    for pid, gap in zip(ids, gaps):
        if gap is None or np.isnan(gap):
            continue
        if not math.isfinite(gap):
            raise ValueError('nonfinite gap')
        bucket = math.floor(gap / 100) * 100
        bins[bucket][0] += 1
        bins[bucket][1] += pid in positives
    return {k: tuple(v) for k, v in sorted(bins.items())}


def aggregate_curve(by_user):
    totals = defaultdict(lambda: [0, 0, 0, 0.0])
    for bins in by_user.values():
        for bucket, (count, hits) in bins.items():
            if count <= 0 or not 0 <= hits <= count:
                raise ValueError('invalid curve denominator')
            row = totals[bucket]
            row[0] += count
            row[1] += hits
            row[2] += 1
            row[3] += hits / count
    return [dict(gap_low=k, gap_high_exclusive=k + 100, candidates=n, positives=h, users=u,
                 pooled_rate=h / n, user_macro_rate=s / u)
            for k, (n, h, u, s) in sorted(totals.items())]


def leave_one_out(rated, *, quantile, min_evidence, method):
    ordered = sorted(rated, key=lambda pid: (rated[pid], pid))
    if len(ordered) < min_evidence:
        return []
    before = float(np.quantile([rated[p] for p in ordered], quantile, method=method))
    selected = sorted({0, len(ordered) // 2, len(ordered) - 1})
    out = []
    for index in selected:
        values = [rated[p] for i, p in enumerate(ordered) if i != index]
        after = float(np.quantile(values, quantile, method=method)) if len(values) >= min_evidence else None
        out.append(dict(removed_problem=ordered[index], before=before, after=after,
                        delta=None if after is None else after - before, became_unknown=after is None))
    return out


def propose_band(curve, peak_fraction):
    if isinstance(peak_fraction, bool) or not isinstance(peak_fraction, (float, int)) or not 0 < peak_fraction <= 1:
        raise ValueError('peak_fraction must be in (0, 1]')
    curve = {r['gap_low']: r for r in curve if r['gap_low'] >= 0}
    if not curve or max(r['user_macro_rate'] for r in curve.values()) <= 0:
        return dict(status='insufficient_evidence', band=None)
    peak = max(r['user_macro_rate'] for r in curve.values())
    at = min(k for k, r in curve.items() if r['user_macro_rate'] == peak)
    eligible = {k for k, r in curve.items() if r['user_macro_rate'] >= peak_fraction * peak}
    lo = hi = at
    while lo - 100 in eligible:
        lo -= 100
    while hi + 100 in eligible:
        hi += 100
    return dict(status='review_required', band=[lo, hi + 100], peak_gap_low=at, peak_rate=peak,
                peak_fraction=peak_fraction, peak_users=curve[at].get('users'),
                peak_candidates=curve[at].get('candidates'),
                boundary_note='Curve bins are [low, high); evaluator bands include both endpoints. Exact coverage is recomputed.')
