"""Shared configuration, cold-start scores and bundle metadata for CF baselines."""
import math
from pathlib import Path

import yaml

from pers.models.base import ModelBundle


def load_config(path: Path) -> dict:
    config=yaml.safe_load(Path(path).read_text(encoding='utf-8'))
    if not isinstance(config,dict) or set(config)!={'schema_version','itemknn','als'} or config['schema_version']!='0.1':
        raise ValueError('invalid additional CF config')
    integer={'itemknn':('k',),'als':('factors','iterations','num_threads')}
    floats={'itemknn':(),'als':('regularization','alpha')}
    for section in integer:
        values=config[section]
        if not isinstance(values,dict) or set(values)!=set(integer[section]+floats[section]):
            raise ValueError('invalid '+section+' config fields')
        for key in integer[section]:
            if type(values[key]) is not int or values[key]<=0:
                raise ValueError('invalid '+section+' '+key)
        for key in floats[section]:
            value=values[key]
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:
                raise ValueError('invalid '+section+' '+key)
    return config


def _scores(candidate_ids, item_index, values, family):
    warm={pid:(float(values[item_index[pid]]),family) for pid in candidate_ids if pid in item_index}
    floor=min((v[0] for v in warm.values()),default=1.)-1.
    return {pid:warm.get(pid,(floor,'cold_item')) for pid in candidate_ids}


def _cold(fallback, user_id, candidate_ids):
    if fallback is None:
        return {pid:(None,'no_embedding') for pid in candidate_ids}
    return {pid:(value,'user_fallback:'+source) for pid,(value,source) in fallback.score(user_id,candidate_ids).items()}


def _bundle(as_of,family,scorer,config,matrix,users,items,extra):
    return ModelBundle(family,family,as_of.cutoff,as_of.snapshot_id,as_of.view_id,family,scorer,
        dict(parameters=config,matrix_shape=matrix.shape,matrix_nnz=matrix.nnz,
            user_index=users,item_index=items,has_user_fallback=scorer.fallback is not None,**extra))
