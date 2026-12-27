"""Learned linear re-ranker over cutoff-only signals (exploratory extension).

One class builds the signals from the history before a reference time, so the pseudo-cutoff used to learn the
weights and the real cutoff used to score cannot differ. Nothing at or after the reference time is read. The
"tried before and not Accepted" and contest signals use attempts, which the published scorers do not.
"""
from collections import defaultdict
from dataclasses import dataclass
import math

import duckdb
import numpy as np
from scipy.optimize import minimize
from scipy.sparse import csr_matrix

from pers.experiments.analysis.recency_gate0 import neighbor_similarity
from pers.models.hybrid import difficulty_scores, normalize_cf
from pers.profiles import effective_proficiency

FEATURES = ('bpr', 'recent_knn', 'retry', 'contest', 'topics', 'recent_topics', 'difficulty', 'popularity')
_DAY = 86400.0


@dataclass
class History:
    """Everything one user did before the reference time."""
    solved: set  # Accepted by any activity
    first_ac: dict  # train-eligible first Accepted: problem -> epoch seconds
    seen: dict  # train-eligible, not SKIPPED: problem -> last epoch seconds


def read_history(events, users, reference):
    """{user: History} from the events strictly before the reference datetime."""
    with duckdb.connect() as db:
        rows = db.execute(
            "SELECT user_id, problem_id, bool_or(verdict = 'OK'), "
            "min(epoch_ms(event_time)) FILTER (WHERE train_activity_eligible AND verdict = 'OK'), "
            "max(epoch_ms(event_time)) FILTER (WHERE train_activity_eligible AND verdict IS DISTINCT FROM 'SKIPPED') "
            "FROM read_parquet(?) WHERE problem_id IS NOT NULL AND event_time < ?::TIMESTAMPTZ "
            "AND user_id IN (SELECT unnest(?::VARCHAR[])) GROUP BY user_id, problem_id",
            [str(events), reference.isoformat(), list(users)]).fetchall()
    out = {user: History(set(), {}, {}) for user in users}
    for user, problem, solved, first, last in rows:
        record = out[user]
        if solved:
            record.solved.add(problem)
        if first is not None:
            record.first_ac[problem] = first / 1000
        if last is not None:
            record.seen[problem] = last / 1000
    return out


def entries(history, reference):
    """The same (users, items, ages, user_index, item_index) as time_bpr.first_accept_entries."""
    pairs = sorted((user, problem, moment) for user, record in history.items()
                   for problem, moment in record.first_ac.items())
    if not pairs:
        raise ValueError('no train positives before the reference time')
    user_index = {user: i for i, user in enumerate(sorted({p[0] for p in pairs}))}
    item_index = {item: i for i, item in enumerate(sorted({p[1] for p in pairs}))}
    ages = np.array([(reference.timestamp() - moment) / _DAY for *_, moment in pairs])
    return (np.array([user_index[u] for u, _, _ in pairs], dtype=np.intp),
            np.array([item_index[i] for _, i, _ in pairs], dtype=np.intp), ages, user_index, item_index)


class Signals:
    """Feature matrices (candidates x FEATURES) for one reference time."""

    def __init__(self, history, reference, catalog, *, band, tau, half_life, profile_size, neighbors):
        """catalog: {problem: (contest, rating, tags)}."""
        self.history, self.reference, self.catalog = history, reference, catalog
        self.band, self.tau, self.half_life, self.profile_size = band, tau, half_life, profile_size
        users, items, _, _, item_index = entries(history, reference)
        self.items = sorted(set(catalog) | set(item_index))
        self.column = {item: i for i, item in enumerate(self.items)}
        columns = np.array([self.column[item] for item in sorted(item_index)], dtype=np.intp)
        matrix = csr_matrix((np.ones(len(users), dtype=np.float32), (users, columns[items])),
                            shape=(users.max() + 1, len(self.items)))
        self.similarity = neighbor_similarity(matrix, neighbors)
        counts = np.asarray(matrix.sum(axis=0)).ravel()
        self.popularity = np.log1p(counts) / math.log1p(counts.max())
        self.tags = [catalog.get(item, (None, None, ()))[2] for item in self.items]
        frequency = defaultdict(int)
        for tags in self.tags:
            for tag in tags:
                frequency[tag] += 1
        self.idf = {tag: math.log(1 + len(self.items) / count) for tag, count in frequency.items()}

    def _topics(self, weighted, per_tag):
        """Cosine of each item's tags with the preference built from (problem, weight) pairs."""
        preference = defaultdict(float)
        for problem, weight in weighted:
            tags = self.tags[self.column[problem]] if problem in self.column else ()
            for tag in tags:
                preference[tag] += weight / len(tags) * per_tag(tag)
        norm = math.sqrt(sum(v * v for v in preference.values()))
        out = np.zeros(len(self.items))
        if not norm:
            return out
        cache = {}
        for i, tags in enumerate(self.tags):
            if not tags:
                continue
            if tags not in cache:
                cache[tags] = sum(preference.get(t, 0.0) for t in tags) / (norm * math.sqrt(len(tags)))
            out[i] = cache[tags]
        return out

    def matrix(self, user, candidate_ids, profile, factors):
        """factors: (P, Q, user_index, item_index) of a BPR fit on history before the reference."""
        record = self.history[user]
        columns = np.array([self.column[p] for p in candidate_ids], dtype=np.intp)
        out = np.zeros((len(columns), len(FEATURES)))
        out[:, 0] = bpr_feature(factors, user, candidate_ids)
        recent = sorted(record.first_ac, key=lambda p: (record.first_ac[p], p))[-self.profile_size:]
        if recent:
            row = csr_matrix((np.ones(len(recent), dtype=np.float32),
                              (np.zeros(len(recent), dtype=int), [self.column[p] for p in recent])),
                             shape=(1, len(self.items)))
            scores = (row @ self.similarity).toarray().ravel()[columns]
            top = scores.max() if len(scores) else 0.0
            if top > 0:
                out[:, 1] = scores / top
        tried = set(record.seen) - record.solved
        contests = {self.catalog[p][0] for p in record.seen if p in self.catalog}
        out[:, 2] = [p in tried for p in candidate_ids]
        out[:, 3] = [self.catalog[p][0] in contests for p in candidate_ids]
        now = self.reference.timestamp()
        out[:, 4] = self._topics(((p, 1.0) for p in record.seen), lambda tag: 1.0)[columns]
        out[:, 5] = self._topics(((p, 2.0 ** (-(now - moment) / _DAY / self.half_life))
                                  for p, moment in record.seen.items()), self.idf.__getitem__)[columns]
        out[:, 6] = np.nan_to_num(difficulty_scores(self.gaps(candidate_ids, profile), *self.band, self.tau))
        out[:, 7] = self.popularity[columns]
        return out

    def gaps(self, candidate_ids, profile):
        """rating - effective proficiency per candidate, NaN without evidence."""
        cache, out = {}, np.full(len(candidate_ids), np.nan)
        for i, problem in enumerate(candidate_ids):
            _, rating, tags = self.catalog[problem]
            if tags not in cache:
                cache[tags] = effective_proficiency(profile, tags)[0] if profile is not None else None
            if rating is not None and cache[tags] is not None:
                out[i] = rating - cache[tags]
        return out


def bpr_feature(factors, user, candidate_ids):
    """Per-user min-max CF score as in the Hybrid; cold items and users without a factor get 0."""
    P, Q, user_index, item_index = factors
    if user not in user_index:
        return np.zeros(len(candidate_ids))
    warm = np.array([p in item_index for p in candidate_ids])
    raw = np.zeros(len(candidate_ids))
    raw[warm] = Q[[item_index[p] for p in candidate_ids if p in item_index]] @ P[user_index[user]]
    return normalize_cf(raw, warm, 'minmax')


def fit_weights(groups, l2, active=None):
    """Sampled-softmax weights from [(features, positive row mask)]; every user weighs the same.

    active: feature names to use (the others stay 0).
    """
    keep = np.array([active is None or name in active for name in FEATURES])
    if not groups:
        raise ValueError('no labelled users to learn from')

    def loss(w):
        full = np.zeros(len(FEATURES))
        full[keep] = w
        total, gradient = 0.0, np.zeros(len(FEATURES))
        for features, positive in groups:
            scores = features @ full
            negatives, negative_scores = features[~positive], scores[~positive]
            count = positive.sum()
            for row in np.flatnonzero(positive):
                pool = np.concatenate(([scores[row]], negative_scores))
                top = pool.max()
                probability = np.exp(pool - top)
                norm = probability.sum()
                probability /= norm
                total += (top + math.log(norm) - scores[row]) / count
                gradient += ((probability[0] - 1) * features[row] + probability[1:] @ negatives) / count
        n = len(groups)
        return total / n + l2 * float(w @ w) / 2, gradient[keep] / n + l2 * w

    found = minimize(loss, np.zeros(keep.sum()), jac=True, method='L-BFGS-B')
    weights = np.zeros(len(FEATURES))
    weights[keep] = found.x
    return weights
