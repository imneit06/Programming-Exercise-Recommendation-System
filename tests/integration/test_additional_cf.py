"""Synthetic AC matrices; never reads the real datasets."""
from dataclasses import replace

import numpy as np
import pytest
import yaml

from pers.models import itemknn, als
from pers.core.contracts import RecommendationRequest
from pers.recommendation.service import recommend


@pytest.fixture
def cf_view(make_as_of):
    return make_as_of([
        ('a','10/A','OK','2024-08-01',True),
        ('a','10/A','OK','2024-08-02',True),
        ('a','10/B','OK','2024-08-01',True),
        ('a','10/D','OK','2024-08-01',False),
        ('a','10/C','WRONG_ANSWER','2024-08-01',True),
        ('b','10/A','OK','2024-08-01',True),
        ('b','10/C','OK','2024-08-01',True),
        ('c','10/B','OK','2024-08-01',True),
        ('c','10/C','OK','2024-08-01',True),
        ('c','10/D','OK','2024-08-01',True),
    ],[dict(problem_id='10/'+p,rating=1200,tags=['dp']) for p in 'ABCDE'])


@pytest.fixture
def cf_config(tmp_path):
    path=tmp_path/'cf.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1',itemknn=dict(k=2),
        als=dict(factors=4,regularization=0.01,alpha=20,iterations=5,num_threads=1))))
    return path


def test_knn_cosine_binary_diagonal_orientation_and_candidates(cf_view,cf_config):
    bundle=itemknn.train_itemknn(cf_view,cf_config)
    scorer=bundle.scorer
    # A/B/C have support=2; D has support=1. Self-neighbors must be absent.
    s=scorer.similarity.toarray()
    np.testing.assert_array_equal(np.diag(s),0)
    assert np.max(np.diff(scorer.similarity.indptr))<=2
    # A has equal similarity .5 to B and C (no D).
    np.testing.assert_allclose(s[0],[0,.5,.5,0],atol=1e-7)
    np.testing.assert_allclose(s[1],[.5,0,0,1/np.sqrt(2)],atol=1e-7)
    np.testing.assert_allclose(s[2],[.5,0,0,1/np.sqrt(2)],atol=1e-7)
    np.testing.assert_allclose(s[3],[0,1/np.sqrt(2),1/np.sqrt(2),0],atol=1e-7)
    # D keeps B,C at 1/sqrt(2); scoring history A+B uses outgoing rows.
    expected=(scorer.matrix[0]@scorer.similarity).toarray().ravel()
    scores=scorer.score('a',['10/D','10/C','10/E'])
    assert scores['10/C'][0]==pytest.approx(expected[2])
    assert scores['10/C'][1]=='itemknn'
    assert scores['10/C'][0]==pytest.approx(.5)
    assert scores['10/D'][0]==pytest.approx(1/np.sqrt(2))
    assert scores['10/E'][0]<min(scores['10/C'][0],scores['10/D'][0])
    ranked=recommend(RecommendationRequest('a',10,{},bundle.model_id),bundle,cf_view).ranked
    assert {i.problem_id for i in ranked.items}=={'10/C','10/E'}
    assert bundle.artifacts['matrix_nnz']==7


def test_knn_top_one_ties_choose_sorted_problem_id(cf_view,cf_config):
    body=yaml.safe_load(cf_config.read_text());body['itemknn']['k']=1
    cf_config.write_text(yaml.safe_dump(body))
    scorer=itemknn.train_itemknn(cf_view,cf_config).scorer
    row=scorer.similarity[scorer.item_index['10/A']]
    assert row.indices.tolist()==[scorer.item_index['10/B']]
    # Top-K can be asymmetric: A keeps B but B prefers D. This pins X@S
    # rather than X@S.T when summing outgoing neighbors from history A+B.
    assert scorer.similarity[1,0]==0
    assert scorer.score('a',['10/D'])["10/D"][0]==pytest.approx(1/np.sqrt(2))
    assert scorer.score('a',['10/C'])['10/C'][0]==0  # X@S.T would give 1/sqrt(2)


@pytest.mark.parametrize('seed',[0,1,2])
def test_als_backend_parity_non_square_binary_confidence(cf_view,cf_config,monkeypatch,seed):
    real=als.AlternatingLeastSquares
    captured=[]
    def factory(**kwargs):
        model=real(**kwargs);captured.append(model);return model
    monkeypatch.setattr(als,'AlternatingLeastSquares',factory)
    bundle=als.train_als(cf_view,cf_config,seed)
    scorer=bundle.scorer
    assert scorer.user_factors.shape==(3,4) and scorer.item_factors.shape==(4,4)
    assert bundle.artifacts['matrix_nnz']==7
    assert bundle.artifacts['positive_confidence']==20
    for array in (scorer.user_factors,scorer.item_factors):
        assert not array.flags.writeable and np.isfinite(array).all()
    backend=captured[0]
    for user,row in scorer.user_index.items():
        scores=scorer.score(user,['10/D','10/B','10/A','10/C'])
        for pid,col in scorer.item_index.items():
            assert scores[pid][0]==pytest.approx(float(backend.item_factors[col]@backend.user_factors[row]),abs=1e-7)
            assert scores[pid][1]=='als'


@pytest.mark.parametrize('family',['itemknn','als'])
def test_cold_user_fallback_and_no_future_view(cf_view,cf_config,family):
    from pers.models.popularity import PopularityScorer
    train=itemknn.train_itemknn if family=='itemknn' else lambda view,path,**kw:als.train_als(view,path,0,**kw)
    bundle=train(cf_view,cf_config,fallback=PopularityScorer({'10/E':3}))
    assert bundle.scorer.score('cold',['10/E'])=={'10/E':(3.,'user_fallback:popularity')}
    with pytest.raises(ValueError):
        train(replace(cf_view,view_id='mismatch'),cf_config)


@pytest.mark.parametrize('section,key,value',[
    ('itemknn','k',0),('itemknn','k',True),('als','alpha',float('nan')),
    ('als','regularization',-1),('als','num_threads',0),('als','factors',True)])
def test_invalid_config(cf_view,cf_config,section,key,value):
    config=yaml.safe_load(cf_config.read_text());config[section][key]=value
    cf_config.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError):
        itemknn.train_itemknn(cf_view,cf_config) if section=='itemknn' else als.train_als(cf_view,cf_config,0)
