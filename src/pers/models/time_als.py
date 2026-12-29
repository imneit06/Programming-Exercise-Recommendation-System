"""Time-aware implicit ALS: the confidence of a train interaction decays with the age of its first Accepted.

Interactions, parameters and backend are those of the ALS baseline. `implicit` uses the stored value times alpha as
the whole confidence (a missing pair has confidence 1), so the decay is applied to the part above 1:
c_ui = 1 + (alpha - 1) * d_ui, passed as data with alpha = 1, with d = 2 ** (-(age - newest age of the user) /
half_life). The newest pair of every user keeps confidence alpha, older ones fall towards 1. The total confidence is
therefore lower than in ALS. half_life None gives the ALS baseline matrix.
"""
from dataclasses import replace
import math
from pathlib import Path
from types import MappingProxyType

import implicit
from implicit.cpu.als import AlternatingLeastSquares
import numpy as np
from scipy.sparse import csr_matrix
from threadpoolctl import threadpool_limits

from pers.models._cf_common import load_config, _bundle
from pers.models.als import AlsScorer
from pers.models.time_bpr import first_accept_entries


def confidence_matrix(as_of, alpha, half_life):
    """(users x items confidence matrix, user_index, item_index)."""
    users, items, ages, user_index, item_index = first_accept_entries(as_of)
    decay = np.ones(len(users))
    if half_life is not None:
        newest = np.full(len(user_index), np.inf)
        np.minimum.at(newest, users, ages)
        decay = 2.0 ** (-(ages - newest[users]) / half_life)
    values = 1 + (alpha - 1) * decay
    matrix = csr_matrix((values.astype(np.float32), (users, items)), shape=(len(user_index), len(item_index)))
    return matrix, user_index, item_index


def train_time_als(as_of, config_path: Path, seed: int, half_life, model_id='time_als', fallback=None):
    config = load_config(config_path)['als']
    if type(seed) is not int or seed < 0:
        raise ValueError('seed must be a non-negative integer')
    if half_life is not None and not (math.isfinite(half_life) and half_life > 0):
        raise ValueError('half life must be positive')
    if config['alpha'] < 1:
        raise ValueError('time-aware ALS needs alpha >= 1')
    matrix, users, items = confidence_matrix(as_of, config['alpha'], half_life)
    with threadpool_limits(limits=1, user_api='blas'):
        model = AlternatingLeastSquares(**{**config, 'alpha': 1.0}, dtype=np.float32, use_cg=True, random_state=seed)
        model.fit(matrix, show_progress=False)
    arrays = []
    for array in (model.user_factors, model.item_factors):
        array = np.array(array)
        if not np.isfinite(array).all():
            raise ValueError('nonfinite ALS factors')
        array.setflags(write=False)
        arrays.append(array)
    users, items = MappingProxyType(users), MappingProxyType(items)
    bundle = _bundle(as_of, 'als', AlsScorer(*arrays, users, items, fallback), config, matrix, users, items,
                     dict(seed=seed, implicit_version=implicit.__version__, backend='implicit.cpu.als', use_cg=True,
                          half_life_days=half_life, max_positive_confidence=config['alpha'], missing_confidence=1.))
    return replace(bundle, model_id=model_id)
