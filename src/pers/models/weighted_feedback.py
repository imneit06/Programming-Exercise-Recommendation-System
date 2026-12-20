"""Supplementary weak Practice feedback, built only from a sealed feature view."""
from dataclasses import replace
from types import MappingProxyType

import duckdb
import implicit
from implicit.cpu.als import AlternatingLeastSquares
import numpy as np
from scipy.sparse import csr_matrix
from scipy.special import expit
from threadpoolctl import threadpool_limits

from pers.models.als import AlsScorer
from pers.models.bpr import BprScorer, _load_config
from pers.models._cf_common import _bundle, load_config
from pers.recommendation.candidates import _read_view


FAILURES = ('FAILED', 'COMPILATION_ERROR', 'RUNTIME_ERROR', 'WRONG_ANSWER',
            'PRESENTATION_ERROR', 'TIME_LIMIT_EXCEEDED', 'MEMORY_LIMIT_EXCEEDED',
            'IDLENESS_LIMIT_EXCEEDED', 'SECURITY_VIOLATED', 'CHALLENGED', 'REJECTED')


def feedback_pairs(view):
    _read_view(view, include_events=False)
    with duckdb.connect() as db:
        rows = db.execute('''SELECT user_id, problem_id,
            bool_or(train_activity_eligible AND verdict='OK'), bool_or(verdict='OK'),
            bool_or(train_activity_eligible AND participant_type='PRACTICE' AND verdict IN (SELECT unnest(?)))
            FROM read_parquet(?) GROUP BY user_id, problem_id ORDER BY user_id, problem_id''',
            [list(FAILURES), str(view.views['events'])]).fetchall()
    accepted = [(u, p) for u, p, ac, _, _ in rows if ac]
    weak = [(u, p) for u, p, _, any_ac, attempted in rows if attempted and not any_ac]
    return accepted, weak, [(u, p) for u, p, *_ in rows]


def _indexes(pairs):
    return ({u: i for i, u in enumerate(sorted({u for u, _ in pairs}))},
            {p: i for i, p in enumerate(sorted({p for _, p in pairs}))})


def _matrix(ac, weak, users, items, ac_value, weak_value):
    pairs = ac + weak
    return csr_matrix((np.array([ac_value] * len(ac) + [weak_value] * len(weak), dtype=np.float32),
        ([users[u] for u, _ in pairs], [items[p] for _, p in pairs])),
        shape=(len(users), len(items)))


def train_weighted_als(view, config_path, seed, attempt_confidence, fallback=None):
    ac, weak, _ = feedback_pairs(view)
    users, items = _indexes(ac + weak)
    config = load_config(config_path)['als']
    matrix = _matrix(ac, weak, users, items, config['alpha'], attempt_confidence)
    parameters = {**config, 'alpha': 1}
    with threadpool_limits(limits=1, user_api='blas'):
        model = AlternatingLeastSquares(**parameters, dtype=np.float32, use_cg=True, random_state=seed)
        model.fit(matrix, show_progress=False)
    return _factor_bundle(view, 'weighted_als', model.user_factors, model.item_factors, users, items,
        fallback, parameters, matrix, dict(seed=seed, backend='implicit.cpu.als', implicit_version=implicit.__version__,
        ac_pairs=len(ac), attempt_pairs=len(weak), ac_confidence=config['alpha'], attempt_confidence=attempt_confidence))


def _factor_bundle(view, name, uf, it, users, items, fallback, parameters, matrix, extra):
    for factors in (uf, it):
        if not np.isfinite(factors).all():
            raise ValueError('nonfinite weighted feedback factors')
        factors.setflags(write=False)
    users, items = MappingProxyType(users), MappingProxyType(items)
    scorer_type, source = (AlsScorer, 'als') if name == 'weighted_als' else (BprScorer, 'bpr')
    scorer = scorer_type(uf, it, users, items, fallback)
    return replace(_bundle(view, name, scorer, parameters, matrix, users, items, extra), primary_source=source)


def _negative_pools(pairs, size, universe):
    excluded = [set() for _ in range(size)]
    for u, p in pairs:
        excluded[u].add(p)
    return [np.array(sorted(universe - seen), dtype=np.intp) for seen in excluded]


def _sample_negatives(pairs, pools, rng):
    negatives = np.empty(len(pairs), dtype=np.intp)
    for user in np.unique(pairs[:, 0]):
        mask = pairs[:, 0] == user
        pool = pools[user]
        negatives[mask] = pool[rng.integers(len(pool), size=mask.sum())]
    return negatives


def _fit_pairwise(ac, weak, observed, shape, config, seed, weight, batch_size, *, diagnostics=None):
    """Independent AC and weak sampling streams; minibatch SGD of the two mean losses."""
    rng, extra_rng = np.random.default_rng(seed), np.random.default_rng(seed + 1)
    uf = rng.normal(0, .01, (shape[0], config['factors'])).astype(np.float32)
    it = rng.normal(0, .01, (shape[1], config['factors'])).astype(np.float32)
    ac_pools = _negative_pools(ac, shape[0], {p for _, p in ac})
    weak_pools = _negative_pools(observed, shape[0], set(range(shape[1])))
    ac = np.asarray([(u, p) for u, p in ac if len(ac_pools[u])], dtype=np.intp).reshape(-1, 2)
    weak = np.asarray([(u, p) for u, p in weak if len(weak_pools[u])], dtype=np.intp).reshape(-1, 2)
    if not len(ac):
        raise ValueError('no eligible AC comparison triples')
    lr, reg = config['learning_rate'], config['regularization']

    if diagnostics is not None:
        audit_rng = np.random.default_rng(seed + 2)
        audit_pairs = ac[audit_rng.choice(len(ac), size=min(len(ac), 2048), replace=False)]
        audit_negatives = _sample_negatives(audit_pairs, ac_pools, audit_rng)
        diagnostics['sample_triplets'] = len(audit_pairs)
        diagnostics['epochs'] = []

        def audit(epoch):
            u, i = audit_pairs.T
            margin = np.sum(uf[u] * (it[i] - it[audit_negatives]), axis=1)
            diagnostics['epochs'].append(dict(epoch=epoch,
                pairwise_loss=float(np.logaddexp(0., -margin).mean()),
                pairwise_accuracy=float((margin > 0).mean()),
                mean_margin=float(margin.mean()),
                mean_user_norm=float(np.linalg.norm(uf, axis=1).mean()),
                mean_item_norm=float(np.linalg.norm(it, axis=1).mean())))

        audit(0)

    def batch_gradients(pairs, neg, scale):
        u, i = pairs.T
        x, y, z = uf[u], it[i], it[neg]
        slope = expit(-np.sum(x * (y - z), axis=1))[:, None]
        return (u, i, neg, scale * (slope * (y-z) - reg*x),
                scale * (slope*x - reg*y), scale * (-slope*x - reg*z))

    for epoch in range(config['iterations']):
        ordered = ac[rng.permutation(len(ac))]
        negatives = _sample_negatives(ordered, ac_pools, rng)
        if weight and len(weak):
            attempts = weak[extra_rng.integers(len(weak), size=len(ac))]
            unseen = _sample_negatives(attempts, weak_pools, extra_rng)
        for start in range(0, len(ac), batch_size):
            stop = start + batch_size
            # LR is expressed per triple; multiply the mean gradient by AC batch size.
            gradients = [batch_gradients(ordered[start:stop], negatives[start:stop], lr)]
            if weight and len(weak):
                gradients.append(batch_gradients(attempts[start:stop], unseen[start:stop], lr*weight))
            for u, i, j, du, di, dj in gradients:
                np.add.at(uf, u, du)
                np.add.at(it, i, di)
                np.add.at(it, j, dj)
        if diagnostics is not None:
            audit(epoch + 1)
    return uf, it


def train_pairwise(view, config_path, seed, weight, batch_size, fallback=None):
    ac, weak, observed = feedback_pairs(view)
    users, items = _indexes(ac + weak)
    def encode(pairs):
        return [(users[u], items[p]) for u, p in pairs if u in users and p in items]
    config = _load_config(config_path)
    diagnostics = {}
    uf, it = _fit_pairwise(encode(ac), encode(weak), encode(observed), (len(users), len(items)),
                           config, seed, weight, batch_size, diagnostics=diagnostics)
    name = 'weighted_bpr' if weight else 'bpr_control'
    trained = ac + weak if weight else ac
    trained_users, trained_items = _indexes(trained)
    matrix = _matrix(ac, weak if weight else [], trained_users, trained_items, 1, 1)
    return _factor_bundle(view, name, uf[[users[u] for u in trained_users]], it[[items[p] for p in trained_items]],
        trained_users, trained_items, fallback, config, matrix, dict(seed=seed, backend='numpy_pairwise_sgd',
        ac_pairs=len(ac), attempt_pairs=len(weak), attempt_weight=weight, batch_size=batch_size,
        training_diagnostics=diagnostics))
