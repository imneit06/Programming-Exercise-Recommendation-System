"""Two new models must use the existing feature/label boundaries."""
import json
from pathlib import Path

import pytest
import yaml

from pers.core.paths import resolve_path

from pers.core.provenance import _digest
from pers.experiments.random_ac.preparation import prepare_views


def recipe(tmp_path,project_root,run_config='unused.yaml'):
    base=project_root/'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
    data=yaml.safe_load(base.read_text())
    for key in ('profiles_config','content_config','bpr_config'):
        data[key]['path']=str(resolve_path(project_root,data[key]['path']))
    data.pop('hybrid_config')
    params=tmp_path/'cf.yaml'
    params.write_text(yaml.safe_dump(dict(schema_version='0.1',itemknn=dict(k=2),
        als=dict(factors=4,regularization=.01,alpha=20,iterations=3,num_threads=1))))
    data.update(models=['itemknn','als'],additional_cf_config=dict(path=str(params),sha256=_digest(params)),
        run_config=str(run_config),output_root=str(tmp_path/'temporal'),run_id='additional-fixture',save_factors=False)
    path=tmp_path/'experiments.yaml';path.write_text(yaml.safe_dump(data));return path


@pytest.mark.parametrize('stage',['validation','test'])
def test_random_new_models_isolate_stage_and_rank_before_labels(make_as_of,tmp_path,monkeypatch,project_root,stage):
    import pers.experiments.random_ac.runner as runner
    view=make_as_of([(u,f'10/{i}','OK','2024-08-01',True) for u in ('a','b') for i in range(8)],
        [dict(problem_id=f'10/{i}',rating=1200,tags=['dp']) for i in range(10)])
    prepared=prepare_views(view,view,['a','b','cold'],tmp_path/'dataset','fixture',42)
    source=recipe(tmp_path,project_root)
    config=tmp_path/'random.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',dataset_root=str(prepared.parent),
        dataset_sha256=_digest(prepared),post_test_development=True,
        experiments_config=dict(path=str(source),sha256=_digest(source)),stages=[stage],
        output_root=str(tmp_path/'output'),run_id='random-additional')))
    other='test' if stage=='validation' else 'validation'
    real_open=Path.open
    def guarded(path,*args,**kwargs):
        assert not path.resolve().is_relative_to(prepared.parent/other)
        assert path.resolve() not in {prepared.parent/(other+'-labels.json'),prepared.parent/'assignments.json'}
        return real_open(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',guarded)
    calls=[];real_score=runner.recommend_many;real_labels=runner.load_labels
    def score(*args,**kwargs):
        calls.append(args[1].family);return real_score(*args,**kwargs)
    def labels(*args):
        assert calls==['itemknn','als','als','als'];return real_labels(*args)
    monkeypatch.setattr(runner,'recommend_many',score);monkeypatch.setattr(runner,'load_labels',labels)
    manifest=runner.run_config(config)
    data=json.loads(manifest.read_text())
    assert data['executed_stages']==[stage]
    assert data['original_temporal_test_labels_loaded'] is False
    assert data['parameters_fixed_before_random_test'] is False
    models=data['stages'][stage]['models']
    assert [(m['model'],m['seed']) for m in models]==[('itemknn',None),('als',0),('als',1),('als',2)]
    assert set(data['stages'][stage]['summary'])=={'itemknn','als'}
    assert models[0]['report']['ranking_users']==2
    assert len(data['stages'][stage]['factor_files'])==3


def test_temporal_new_models_use_guarded_dispatch(multi_validation_run,tmp_path,monkeypatch,project_root):
    import pers.experiments.temporal.runner as runner
    import pers.evaluation.run_inputs as label_inputs
    run_config,_=multi_validation_run
    path=recipe(tmp_path,project_root,run_config)
    calls=[];real_score=runner.recommend_many;real_labels=label_inputs.load_validation_labels
    def score(*args,**kwargs):
        calls.append(args[1].family);return real_score(*args,**kwargs)
    def labels(*args,**kwargs):
        assert calls==['itemknn','als','als','als'];return real_labels(*args,**kwargs)
    monkeypatch.setattr(runner,'recommend_many',score);monkeypatch.setattr(label_inputs,'load_validation_labels',labels)
    manifest=runner.run_validation(path)
    data=json.loads(manifest.read_text())
    assert data['test_labels_loaded'] is False
    assert len(data['models'])==4
    assert {m['model'] for m in data['models']}=={'itemknn','als'}
    assert set(data['models'][0]['reports'])=={'solved','attempted'}
    assert {'macro_precision','macro_recall','macro_ndcg','macro_hit_rate','macro_mrr','macro_band_ratio','gap_mean'}<=data['models'][0]['report'].keys()
    assert (manifest.parent/'summary.json').is_file()


@pytest.mark.parametrize('mutation',['missing','extra','checksum'])
def test_additional_config_fails_before_features(tmp_path,project_root,monkeypatch,mutation):
    import pers.experiments.temporal.runner as runner
    path=recipe(tmp_path,project_root)
    body=yaml.safe_load(path.read_text())
    if mutation=='missing':
        body.pop('additional_cf_config')
    elif mutation=='extra':
        body['models']=['content']
    else:
        body['additional_cf_config']['sha256']='0'*64
    # Other references are valid, including a harmless run config file.
    run=tmp_path/'unused.yaml';run.write_text('{}')
    body['run_config']=str(run);path.write_text(yaml.safe_dump(body))
    monkeypatch.setattr(runner,'execute_validation',lambda *a:pytest.fail('features loaded'))
    with pytest.raises(ValueError,match='additional_cf|additional CF'):
        runner.run_validation(path)
