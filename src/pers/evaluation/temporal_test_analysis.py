"""Paired inference for the locked Temporal Test comparison family."""

from collections import defaultdict

import numpy as np


def paired_bootstrap(first, second, plan):
    """Each user's pair is (metric numerator, denominator), averaged over seeds."""
    users = sorted(first.keys() & second.keys())
    if not users:
        return dict(users=0, difference=None, interval=None, p_value=None)
    a = np.array([first[user] for user in users], dtype=float)
    b = np.array([second[user] for user in users], dtype=float)
    point = float(a[:, 0].sum()/a[:, 1].sum() - b[:, 0].sum()/b[:, 1].sum())
    rng = np.random.default_rng(plan['seed'])
    estimates = []
    for start in range(0, plan['resamples'], 256):
        draw = rng.integers(len(users), size=(min(256, plan['resamples'] - start), len(users)))
        tot_a, tot_b = a[draw].sum(axis=1), b[draw].sum(axis=1)
        estimates.extend(tot_a[:, 0]/tot_a[:, 1] - tot_b[:, 0]/tot_b[:, 1])
    estimates = np.asarray(estimates)
    half_alpha = (1 - plan['confidence_level']) / 2
    interval = np.quantile(estimates, [half_alpha, 1-half_alpha]).tolist()
    extremes = np.count_nonzero(np.abs(estimates - point) >= abs(point) - 1e-15)
    return dict(users=len(users), difference=point, interval=interval,
                p_value=float((extremes + 1)/(len(estimates) + 1)))


def holm(p_values):
    adjusted = [None] * len(p_values)
    ordered = sorted((p, i) for i, p in enumerate(p_values) if p is not None)
    previous = 0.0
    for rank, (p, idx) in enumerate(ordered):
        previous = max(previous, min(1.0, p * (len(p_values) - rank)))
        adjusted[idx] = previous
    return adjusted


def infer(reports, plan):
    """Pool seeds within users before making the four declared paired contrasts."""
    outcomes = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for (family, _), report in reports.items():
        for row in report.users:
            for metric in ('ndcg', 'recall', 'band_ratio'):
                value = getattr(row, metric)
                if value is not None:
                    outcomes[family][metric][row.user_id].append((value, 1))
            gaps = [gap for _, gap in row.item_gaps if gap is not None]
            if gaps:
                outcomes[family]['mean_gap'][row.user_id].append((sum(gaps), len(gaps)))

    averaged = {family: {metric: {uid: np.mean(rows, axis=0) for uid, rows in values.items()}
                         for metric, values in metrics.items()} for family, metrics in outcomes.items()}
    rows = []
    for first, second in plan['holm_family']:
        estimates = {metric: paired_bootstrap(averaged[first].get(metric, {}),
                                              averaged[second].get(metric, {}), plan['bootstrap'])
                     for metric in ('ndcg', 'recall', 'band_ratio', 'mean_gap')}
        for metric in ('recall', 'band_ratio', 'mean_gap'):
            estimates[metric].pop('p_value')
        rows.append(dict(model=first, reference=second, metrics=estimates))
    for row, p in zip(rows, holm([row['metrics']['ndcg']['p_value'] for row in rows])):
        row['metrics']['ndcg']['p_value_holm'] = p
    return rows
