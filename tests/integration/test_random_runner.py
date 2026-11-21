"""End-to-end runner on synthetic masked pairs; no real benchmark data."""
import json
from pathlib import Path

import yaml

from pers.data.freeze import _digest
from pers.random_data import prepare_views


def test_four_models_both_stages_without_label_leak(make_as_of,tmp_path,monkeypatch,project_root):
    import pers.random_benchmark as runner
    problems=[dict(problem_id=f'10/{i}',rating=1000+100*i,tags=['dp']) for i in range(10)]
    events=[(u,f'10/{i}','OK','2024-08-01',True) for u in ('a','b') for i in range(8)]
    view=make_as_of(events,problems)
    prep=prepare_views(view,view,['a','b','cold'],tmp_path/'dataset','fixture',42)
    source=project_root/'configs/experiments/cf1000-four-methods-full-v1/experiments.yaml'
    config=tmp_path/'run.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',dataset_root=str(prep.parent),
        experiments_config=dict(path=str(source),sha256=_digest(source)),
        output_root=str(tmp_path/'output'),run_id='random-fixture')))
    rankings=[]
    fits=[]
    actual_recommend=runner.recommend_many
    def recommend(*args,**kwargs):
        rankings.append(args[1].family)
        return actual_recommend(*args,**kwargs)
    monkeypatch.setattr(runner,'recommend_many',recommend)
    actual_fit=runner.train_bpr
    def fit(*args,**kwargs):
        fits.append(args[2])
        assert kwargs['fallback'] is None
        return actual_fit(*args,**kwargs)
    monkeypatch.setattr(runner,'train_bpr',fit)
    actual_labels=runner.load_labels
    def labels(path,stage,candidates):
        assert len(rankings)==(8 if stage=='validation' else 16)
        return actual_labels(path,stage,candidates)
    monkeypatch.setattr(runner,'load_labels',labels)
    manifest=runner.run_config(config)
    data=json.loads(manifest.read_text())
    assert data['status']=='complete' and data['original_temporal_test_labels_loaded'] is False
    assert fits==[0,1,2]*2
    assert len(data['stages']['validation']['models'])==8
    for stage in ('validation','test'):
        models=data['stages'][stage]['models']
        for model in models:
            assert model['report']['ranking_users']==2
            assert model['report']['users_without_labels']==1
            assert set(('macro_precision','macro_recall','macro_ndcg','macro_hit_rate','macro_mrr',
                'macro_band_ratio','gap_mean')) <= model['report'].keys()
            if model['model']=='hybrid':
                assert model['artifacts']['shared_factors'] is True
        assert set(data['stages'][stage]['summary'])=={'popularity','content','bpr','hybrid'}
    assert (manifest.parent/'report.md').is_file()
