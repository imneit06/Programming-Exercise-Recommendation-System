"""End-to-end runner on synthetic masked pairs; no real benchmark data."""
import json
from pathlib import Path

import yaml
import pytest

from pers.core.provenance import _digest
from pers.experiments.random_ac.preparation import prepare_views


@pytest.mark.parametrize(('stage', 'extended_k'), [('validation', 20), ('validation', 50), ('test', 50)])
def test_extended_random_run_keeps_prefix_and_stage_boundary(tmp_path, project_root, make_as_of, monkeypatch,
                                                             stage, extended_k):
    import json
    from pathlib import Path

    import pytest
    import yaml

    from pers.core.provenance import _digest
    from pers.experiments.random_ac.runner import run_config
    from pers.experiments.temporal.runner import _load_experiments
    from pers.core.provenance import _reference

    view = make_as_of([('a', f'10/{i}', 'OK', '2024-08-01', True) for i in range(8)],
                      [dict(problem_id=f'10/{i}', rating=1200, tags=['dp']) for i in range(60)])
    prepared = prepare_views(view, view, ['a'], tmp_path/'dataset', 'fixture', 42)
    baseline = project_root/'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
    cfg = _load_experiments(baseline)
    refs = ['profiles_config', 'content_config', 'bpr_config', 'hybrid_config']
    if extended_k == 50:
        extras = _load_experiments(baseline.parent.parent/'cf1000-itemknn-als-v1'/'experiments.yaml')
        cfg['models'] += ['itemknn', 'als']
        cfg['additional_cf_config'] = extras['additional_cf_config']
        refs.append('additional_cf_config')
    for key in refs:
        resolved, _ = _reference(project_root, cfg[key], key)
        cfg[key]['path'] = str(resolved)
    cfg['exploratory_top20'] = True
    recipe = tmp_path/'models.yaml'
    recipe.write_text(yaml.safe_dump(cfg))
    path = tmp_path/'benchmark.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', dataset_root=str(prepared.parent),
        dataset_sha256=_digest(prepared), post_test_development=True, run_id='extended', stages=[stage],
        exploratory_test=stage == 'test',
        exploratory_top50=extended_k == 50, output_root=str(tmp_path/'out'),
        experiments_config=dict(path=str(recipe), sha256=_digest(recipe)))))
    other_stage = 'test' if stage == 'validation' else 'validation'
    with pytest.raises(ValueError, match='Validation|Test'):
        run_config(path, stages=[other_stage])
    with pytest.raises(ValueError, match='Validation|Test'):
        run_config(path, stages=['validation', 'test'])
    original_open = Path.open
    def guarded_open(file, *args, **kwargs):
        resolved = file.resolve()
        assert not resolved.is_relative_to(prepared.parent/other_stage)
        assert resolved not in {prepared.parent/'assignments.json', prepared.parent/f'{other_stage}-labels.json'}
        return original_open(file, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', guarded_open)
    result = run_config(path)
    metadata = json.loads(result.read_text())
    ks = [10, 20, 50] if extended_k == 50 else [10, 20]
    assert metadata['exploratory_ks'] == ks
    assert metadata['executed_stages'] == [stage]
    assert metadata['random_test_labels_loaded'] == (stage == 'test')
    assert metadata['original_temporal_test_labels_loaded'] is False
    assert metadata['heldout_labels_used_by_trainers'] is False
    output = result.parent/stage
    top10 = json.loads((output/'rankings.json').read_text())
    extended = json.loads((output/f'rankings-top{extended_k}.json').read_text())
    assert len(extended['popularity'][0]['items']) == extended_k
    for key, rows in extended.items():
        assert top10[key] == [dict(row, items=row['items'][:10]) for row in rows]
    report_name = 'top-k' if extended_k == 50 else 'top20'
    report_path = f'{stage}/{report_name}-report.md'
    assert report_path in metadata['outputs']
    assert f'({report_path})' in (result.parent/'report.md').read_text(encoding='utf-8')
    assert (result.parent/report_path).read_text(encoding='utf-8').startswith(f'# {stage.title()}:')
    summary = json.loads((output/f'{report_name}-summary.json').read_text())['random_ac_holdout']
    assert set(summary) == set(cfg['models'])
    if extended_k == 50:
        assert summary['popularity']['per_seed_top50'][0]['k'] == 50
        assert 'incremental_21_to_50' in summary['popularity']
    if extended_k == 50:
        from pers.experiments.random_ac.ablations import run

        ablation_config = tmp_path/'ablation.yaml'
        ablation_recipe = dict(
            source_manifest=dict(path=str(result), sha256=_digest(result)),
            benchmark=dict(path=str(path), sha256=_digest(path)), output='output/ablation')
        if stage == 'test':
            validation = tmp_path/'published-validation.json'
            validation.write_text(json.dumps(dict(
                status='complete', artifact_kind='random_validation_ablations', stage='validation',
                test_labels_loaded=False, dataset_sha256=_digest(prepared), seeds=cfg['seeds'],
                weights={'cf_topics': [.8/(.8+.1), .1/(.8+.1), 0],
                         'cf_difficulty': [.8/(.8+.1), 0, .1/(.8+.1)]},
                inputs={cfg[key]['path']: cfg[key]['sha256'] for key in ('profiles_config', 'hybrid_config')})))
            ablation_recipe.update(stage='test', validation_ablations=dict(
                path=str(validation), sha256=_digest(validation)))
        ablation_config.write_text(yaml.safe_dump(ablation_recipe))
        ablation = run(ablation_config)
        metadata = json.loads(ablation.read_text())
        assert metadata['new_training_runs'] == 0
        assert metadata['new_scoring_runs'] == 6
        assert metadata['stage'] == stage
        assert metadata['test_labels_loaded'] == (stage == 'test')
        assert metadata['original_temporal_test_labels_loaded'] is False
        assert metadata['heldout_labels_used_by_trainers'] is False
        combined = json.loads((ablation.parent/'top-k-summary.json').read_text())['random_ac_holdout']
        assert set(combined) == set(summary) | {'cf_topics', 'cf_difficulty'}
        for family, original in summary.items():
            assert combined[family] == original
        assert combined['cf_difficulty']['per_seed_top50'][0]['k'] == 50


def test_four_models_both_stages_without_label_leak(make_as_of,tmp_path,monkeypatch,project_root):
    import pers.experiments.random_ac.runner as runner
    problems=[dict(problem_id=f'10/{i}',rating=1000+100*i,tags=['dp']) for i in range(10)]
    events=[(u,f'10/{i}','OK','2024-08-01',True) for u in ('a','b') for i in range(8)]
    view=make_as_of(events,problems)
    prep=prepare_views(view,view,['a','b','cold'],tmp_path/'dataset','fixture',42)
    source=project_root/'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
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
    assert data['executed_stages']==['validation','test']
    assert data['random_test_labels_loaded'] is True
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


@pytest.mark.parametrize('use_override',[False,True])
def test_validation_only_never_opens_random_test_artifacts(make_as_of,tmp_path,monkeypatch,project_root,use_override):
    import pers.experiments.random_ac.runner as runner
    problems=[dict(problem_id=f'10/{i}',rating=1000+100*i,tags=['dp']) for i in range(10)]
    events=[(u,f'10/{i}','OK','2024-08-01',True) for u in ('a','b') for i in range(8)]
    view=make_as_of(events,problems)
    prepared=prepare_views(view,view,['a','b','cold'],tmp_path/'dataset','fixture',42)
    source=project_root/'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
    config=tmp_path/'run.yaml'
    declaration=dict(schema_version='0.1',dataset_root=str(prepared.parent),
        experiments_config=dict(path=str(source),sha256=_digest(source)),
        output_root=str(tmp_path/'output'),run_id='random-fixture')
    if not use_override:
        declaration['stages']=['validation']
    config.write_text(yaml.safe_dump(declaration))
    fits=[]
    rankings=[]
    actual_open=Path.open
    def guarded_open(path,*args,**kwargs):
        resolved=path.resolve()
        assert not resolved.is_relative_to(prepared.parent/'test'), 'random Test feature file opened'
        assert resolved not in {prepared.parent/'test-labels.json',prepared.parent/'assignments.json'}, 'holdout assignments/Test labels opened'
        return actual_open(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',guarded_open)
    actual_fit=runner.train_bpr
    def fit(*args,**kwargs):
        fits.append(args[2]);return actual_fit(*args,**kwargs)
    monkeypatch.setattr(runner,'train_bpr',fit)
    actual_score=runner.recommend_many
    def score(*args,**kwargs):
        rankings.append(args[1].family);return actual_score(*args,**kwargs)
    monkeypatch.setattr(runner,'recommend_many',score)
    actual_labels=runner.load_labels
    def labels(path,stage,candidates):
        assert stage=='validation' and len(rankings)==8
        return actual_labels(path,stage,candidates)
    monkeypatch.setattr(runner,'load_labels',labels)
    manifest=runner.run_config(config,stages=['validation'] if use_override else None)
    data=json.loads(manifest.read_text())
    assert fits==[0,1,2] and set(data['stages'])=={'validation'}
    assert data['random_test_labels_loaded'] is False
    assert data['executed_stages']==['validation']
    assert manifest.parent.name=='random-fixture-validation'
    assert not (manifest.parent/'test').exists()
    assert 'test-labels.json' not in data['verified_dataset_outputs']


def test_invalid_stage_stops_before_dataset_reads(tmp_path):
    import pytest
    import pers.experiments.random_ac.runner as runner
    config=tmp_path/'bad.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',stages=['test','validation'])))
    with pytest.raises(ValueError,match='stages'):
        runner.run_config(config)
