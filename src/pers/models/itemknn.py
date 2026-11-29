"""Item-based collaborative filtering: binary AC cosine ItemKNN."""
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import numpy as np
from scipy.sparse import csr_matrix, diags

from pers.models.base import Scorer
from pers.models.bpr import _interaction_matrix
from pers.models._cf_common import load_config, _scores, _cold, _bundle
from pers.recommendation.candidates import _read_view


@dataclass(frozen=True,eq=False)
class ItemKnnScorer:
    matrix: csr_matrix
    similarity: csr_matrix  # outgoing neighbors; s(u,:) = X(u,:) @ S
    user_index: Mapping[str,int]
    item_index: Mapping[str,int]
    fallback: Scorer | None

    def score(self,user_id,candidate_ids):
        row=self.user_index.get(user_id)
        if row is None:
            return _cold(self.fallback,user_id,candidate_ids)
        values=(self.matrix[row]@self.similarity).toarray().ravel()
        return _scores(candidate_ids,self.item_index,values,'itemknn')


def train_itemknn(as_of,config_path: Path,model_id='itemknn',fallback=None):
    config=load_config(config_path)['itemknn']
    _read_view(as_of,include_events=False)
    matrix,users,items=_interaction_matrix(as_of)
    # Normalize item vectors by their binary support. Compute one sparse row at
    # a time: temporary memory stays O(users + items), not O(items squared).
    norms=np.sqrt(np.asarray(matrix.sum(axis=0)).ravel())
    normalized=(matrix@diags(1./norms)).tocsr()
    transpose=normalized.T.tocsr()
    indices=[];data=[];indptr=[0]
    for item in range(len(items)):
        row=(transpose[item]@normalized).tocsr()
        keep=(row.indices!=item)&(row.data>0)
        columns,values=row.indices[keep],row.data[keep]
        # Sorted item IDs define column order; lexsort gives stable tie-breaking.
        selected=np.lexsort((columns,-values))[:config['k']]
        indices.extend(columns[selected]);data.extend(values[selected]);indptr.append(len(indices))
    similarity=csr_matrix((np.asarray(data,dtype=np.float32),np.asarray(indices),np.asarray(indptr)),
                          shape=(len(items),len(items)))
    similarity.sort_indices()
    users,items=MappingProxyType(users),MappingProxyType(items)
    for sparse in (matrix,similarity):
        for array in (sparse.data,sparse.indices,sparse.indptr):
            array.setflags(write=False)
    bundle=_bundle(as_of,'itemknn',ItemKnnScorer(matrix,similarity,users,items,fallback),config,matrix,users,items,
        dict(similarity='cosine',aggregation='sum_outgoing_neighbors',self_neighbors=False,
             similarity_nnz=similarity.nnz,tie_break='problem_id_ascending'))
    return replace(bundle,model_id=model_id)
