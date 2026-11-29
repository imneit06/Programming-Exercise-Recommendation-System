"""Implicit ALS: CPU factorization of binary eligible AC interactions."""
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import implicit
from implicit.cpu.als import AlternatingLeastSquares
import numpy as np
from threadpoolctl import threadpool_limits

from pers.models.base import Scorer
from pers.models.bpr import _interaction_matrix
from pers.models._cf_common import load_config, _scores, _cold, _bundle
from pers.recommendation.candidates import _read_view


@dataclass(frozen=True,eq=False)
class AlsScorer:
    user_factors: np.ndarray
    item_factors: np.ndarray
    user_index: Mapping[str,int]
    item_index: Mapping[str,int]
    fallback: Scorer | None

    def score(self,user_id,candidate_ids):
        row=self.user_index.get(user_id)
        if row is None:
            return _cold(self.fallback,user_id,candidate_ids)
        values=self.item_factors@self.user_factors[row]
        return _scores(candidate_ids,self.item_index,values,'als')


def train_als(as_of,config_path: Path,seed: int,model_id='als',fallback=None):
    config=load_config(config_path)['als']
    if type(seed) is not int or seed<0:
        raise ValueError('seed must be a non-negative integer')
    _read_view(as_of,include_events=False)
    matrix,users,items=_interaction_matrix(as_of)
    with threadpool_limits(limits=1,user_api='blas'):
        model=AlternatingLeastSquares(**config,dtype=np.float32,use_cg=True,random_state=seed)
        model.fit(matrix,show_progress=False)
    arrays=[]
    for array in (model.user_factors,model.item_factors):
        array=np.array(array)
        if not np.isfinite(array).all():
            raise ValueError('nonfinite ALS factors')
        array.setflags(write=False);arrays.append(array)
    users,items=MappingProxyType(users),MappingProxyType(items)
    bundle=_bundle(as_of,'als',AlsScorer(*arrays,users,items,fallback),config,matrix,users,items,
        dict(seed=seed,implicit_version=implicit.__version__,backend='implicit.cpu.als',use_cg=True,
             positive_confidence=config['alpha'],missing_confidence=1.,binary_interactions=True))
    return replace(bundle,model_id=model_id)
