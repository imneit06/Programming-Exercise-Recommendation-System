"""Time-aware BPR trainer: sampling distribution, loss gradient and agreement with `implicit` without decay."""
import numpy as np
import pytest
from scipy.sparse import csr_matrix
import yaml

from pers.models import time_bpr

USERS = np.array([0, 0, 0, 1, 1])
ITEMS = np.array([0, 1, 2, 0, 3])
AGES = np.array([0.0, 180.0, 360.0, 500.0, 500.0])


def test_no_decay_gives_every_interaction_the_same_weight():
    assert time_bpr.sampling_weights(USERS, AGES, None).tolist() == [1.0] * 5


def test_decayed_weights_halve_per_half_life_and_keep_each_user_total():
    weights = time_bpr.sampling_weights(USERS, AGES, 180)
    assert weights[:3] == pytest.approx(np.array([4, 2, 1]) * 3 / 7)
    assert weights[3:] == pytest.approx([1.0, 1.0])  # equal ages inside a user: no change, however old


def test_very_old_history_does_not_underflow():
    weights = time_bpr.sampling_weights(np.array([0, 0]), np.array([1e6, 1e6 + 180]), 180)
    assert weights == pytest.approx([4 / 3, 2 / 3])


def test_positive_draws_follow_the_weights_and_negatives_follow_their_item_marginal():
    weights = time_bpr.sampling_weights(USERS, AGES, 180)
    rng = np.random.default_rng(0)
    cumulative = np.cumsum(weights)
    positives = time_bpr.draw_entries(cumulative, rng, 400_000)
    negatives = time_bpr.draw_entries(cumulative, rng, 400_000)
    share = np.bincount(positives, minlength=5) / len(positives)
    assert share == pytest.approx(weights / weights.sum(), abs=0.003)
    marginal = np.bincount(ITEMS, weights=weights) / weights.sum()
    assert np.bincount(ITEMS[negatives], minlength=4) / len(negatives) == pytest.approx(marginal, abs=0.003)


def _loss(user, positive, negative, reg):
    """-ln sigmoid(x_ui - x_uj) + L2; the user's constant bias column is left out of L2."""
    margin = user @ (positive - negative)
    l2 = np.sum(user[:-1] ** 2) + np.sum(positive ** 2) + np.sum(negative ** 2)
    return np.log1p(np.exp(-margin)) + reg / 2 * l2


def test_one_step_is_a_gradient_step_on_the_bpr_loss():
    rng = np.random.default_rng(3)
    P, Q = rng.normal(size=(1, 4)), rng.normal(size=(2, 4))
    P[0, -1] = 1.0
    before = [P[0].copy(), Q[0].copy(), Q[1].copy()]
    lr, reg, eps = 1e-3, 0.05, 1e-6
    expected = [vector.copy() for vector in before]
    for which, vector in enumerate(before):
        for k in range(len(vector)):
            if which == 0 and k == len(vector) - 1:
                continue
            up, down = [v.copy() for v in before], [v.copy() for v in before]
            up[which][k] += eps
            down[which][k] -= eps
            expected[which][k] -= lr * (_loss(*up, reg) - _loss(*down, reg)) / (2 * eps)

    assert time_bpr.sgd_pass(P, Q, [0], [0], [1], set(), lr, reg) == 1
    for got, want in zip((P[0], Q[0], Q[1]), expected):
        assert got == pytest.approx(want, abs=1e-9)
    assert P[0, -1] == 1.0


def test_a_negative_the_user_already_solved_is_skipped_without_any_change():
    P, Q = np.ones((1, 3)), np.arange(6, dtype=float).reshape(2, 3)
    before = P.copy(), Q.copy()
    assert time_bpr.sgd_pass(P, Q, [0], [0], [1], {1}, 0.1, 0.1) == 0  # code = user * n_items + item
    assert (P == before[0]).all() and (Q == before[1]).all()


def test_no_update_uses_a_train_positive_as_negative_and_each_epoch_draws_one_sample_per_interaction(monkeypatch):
    real = time_bpr.sgd_pass
    calls = []

    def spy(P, Q, users, positives, negatives, solved, lr, reg):
        unsolved = sum(int(u) * len(Q) + int(j) not in solved for u, j in zip(users, negatives))
        updated = real(P, Q, users, positives, negatives, solved, lr, reg)
        calls.append((len(users), updated, unsolved, set(solved)))
        return updated

    monkeypatch.setattr(time_bpr, 'sgd_pass', spy)
    _, _, record = time_bpr.fit(USERS, ITEMS, AGES, (2, 4), factors=4, regularization=0.01, learning_rate=0.05,
                                iterations=3, half_life=180, seed=0)
    assert [samples for samples, *_ in calls] == [5, 5, 5]
    assert all(updated == unsolved for _, updated, unsolved, _ in calls)
    assert calls[0][3] == {0, 1, 2, 4, 7}
    assert record['samples'] == 15
    assert record['updates'] == sum(updated for _, updated, *_ in calls) < 15


def _topic_data(seed=0):
    """Three topics of 20 items; each user solves 12 of their topic and 2 elsewhere; one solve is held out."""
    rng = np.random.default_rng(seed)
    users, items, held = [], [], []
    for user in range(90):
        topic = user % 3
        own = rng.choice(20, size=12, replace=False) + 20 * topic
        other = rng.choice([i for i in range(60) if i // 20 != topic], size=2, replace=False)
        held.append(int(own[0]))
        solved = np.concatenate([own[1:], other])
        users += [user] * len(solved)
        items += solved.tolist()
    return np.array(users), np.array(items), np.array(held)


def _top10(P, Q, users, items):
    scores = P @ Q.T
    scores[users, items] = -np.inf
    return np.argsort(-scores, axis=1, kind='stable')[:, :10]


def test_without_decay_it_ranks_like_implicit():
    from implicit.cpu.bpr import BayesianPersonalizedRanking

    users, items, held = _topic_data()
    matrix = csr_matrix((np.ones(len(users), dtype=np.float32), (users, items)), shape=(90, 60))
    settings = dict(factors=8, regularization=0.01, learning_rate=0.05)
    ours, theirs = [], []
    for seed in range(3):
        P, Q, _ = time_bpr.fit(users, items, np.zeros(len(users)), (90, 60), iterations=40, half_life=None,
                               seed=seed, **settings)
        ours.append(_top10(P, Q, users, items))
        model = BayesianPersonalizedRanking(iterations=40, num_threads=1, random_state=seed,
                                            verify_negative_samples=True, **settings)
        model.fit(matrix, show_progress=False)
        theirs.append(_top10(model.user_factors, model.item_factors, users, items))

    def hit(tops):
        return np.mean([np.mean([held[u] in top[u] for u in range(90)]) for top in tops])

    def overlap(a, b):
        return np.mean([len(set(x) & set(y)) / 10 for x, y in zip(a, b)])

    between_seeds = np.mean([overlap(theirs[a], theirs[b]) for a, b in ((0, 1), (0, 2), (1, 2))])
    across = np.mean([overlap(a, b) for a in ours for b in theirs])
    assert hit(theirs) > 0.5  # the fixture is learnable, so agreement below is not agreement between noise
    assert abs(hit(ours) - hit(theirs)) < 0.08
    assert across > between_seeds - 0.08


def test_decay_ranks_unsolved_items_of_the_recent_topic_first():
    users, items, ages = [], [], []
    for user in range(20):
        for item in range(20):
            if (item + user) % 3:  # leave some items of both topics unsolved
                users.append(user)
                items.append(item)
                ages.append(2000.0 if item // 10 == user % 2 else 5.0)
    users, items, ages = map(np.array, (users, items, ages))
    solved = set(zip(users.tolist(), items.tolist()))
    share = {}
    for half_life in (None, 90):
        P, Q, _ = time_bpr.fit(users, items, ages, (20, 20), factors=8, regularization=0.01, learning_rate=0.05,
                               iterations=200, half_life=half_life, seed=0)
        scores = P @ Q.T
        pairs = [scores[u, new] > scores[u, old] for u in range(20) for new in range(20) for old in range(20)
                 if new // 10 != u % 2 and old // 10 == u % 2 and (u, new) not in solved and (u, old) not in solved]
        share[half_life] = np.mean(pairs)
    assert share[None] < 0.65 and share[90] > 0.85


def test_train_reads_first_accept_ages_and_reuses_the_published_matrix(make_as_of, tmp_path):
    view = make_as_of(
        [('u1', '1/A', 'OK', '2024-07-05', True), ('u1', '1/A', 'OK', '2024-12-31', True),
         ('u1', '1/B', 'OK', '2024-12-22', True), ('u2', '1/B', 'OK', '2024-12-01', True),
         ('u2', '1/C', 'WRONG_ANSWER', '2024-12-01', True), ('u2', '1/C', 'OK', '2024-12-02', False)],
        [{'problem_id': p} for p in ('1/A', '1/B', '1/C')])
    users, items, ages, user_index, item_index = time_bpr.first_accept_entries(view)
    assert user_index == {'u1': 0, 'u2': 1} and item_index == {'1/A': 0, '1/B': 1}
    assert list(zip(users.tolist(), items.tolist())) == [(0, 0), (0, 1), (1, 1)]
    assert ages.tolist() == [180.0, 10.0, 31.0]

    config = tmp_path / 'bpr.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1', bpr=dict(
        factors=4, regularization=0.01, learning_rate=0.05, iterations=2, num_threads=1))), encoding='utf-8')
    bundle = time_bpr.train_time_bpr(view, config, 0, 180)
    scores = bundle.scorer.score('u1', ['1/A', '1/B', '1/C'])
    assert bundle.primary_source == 'bpr' and bundle.artifacts['half_life_days'] == 180
    assert scores['1/C'][1] == 'cold_item' and scores['1/C'][0] < min(scores['1/A'][0], scores['1/B'][0])


def test_recent_popularity_sums_decayed_first_accepts(make_as_of):
    view = make_as_of(
        [('u1', '1/A', 'OK', '2024-07-05', True), ('u1', '1/A', 'OK', '2024-12-31', True),
         ('u2', '1/A', 'OK', '2024-12-31', True), ('u2', '1/B', 'OK', '2024-07-05', True)],
        [{'problem_id': p} for p in ('1/A', '1/B')])
    scores = time_bpr.train_recent_popularity(view, 180).scorer.score('u1', ['1/A', '1/B', '1/C'])
    assert [scores[p][0] for p in ('1/A', '1/B', '1/C')] == pytest.approx([0.5 + 2 ** (-1 / 180), 0.5, 0.0])
