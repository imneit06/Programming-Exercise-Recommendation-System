"""Dual reports from immutable synthetic main-model rankings."""
import json
from pathlib import Path

import numpy as np
import pytest
import yaml


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')
    return path


@pytest.fixture
def dual_fixture(validation_run, tmp_path):
    from pers.core.provenance import _digest
    from pers.data.run_inputs import _verified_validation
    from pers.evaluation.run_inputs import load_validation_labels
    from pers.evaluation.relevance import evaluate_stored
    run, _, _, _ = validation_run
    features, recipe, _, _ = _verified_validation(run)
    labels = load_validation_labels(run).labels
    uid = features.user_ids[0]
    candidate = json.loads((Path(recipe['validation_manifest']['path']).parent/'candidates'/f'{uid}.json').read_text())
    pid = labels[0].problem_ids[0]
    metrics = evaluate_stored({uid: (pid,)},{uid: labels[0].problem_ids})
    report = {k:v for k,v in metrics.items() if k!='per_user'}
    report.update(macro_band_ratio=.5, gap_mean=25., band_ratio_users=1,
        challenge_band_low=0,challenge_band_high=400)
    directory = tmp_path/'stored'/'main-models'
    directory.mkdir(parents=True)
    trials=[]
    table=[]
    for cid in ('popularity','content','cf','hybrid'):
        seeds=[None] if cid in ('popularity','content') else [0,1,2]
        records=[]
        for seed in seeds:
            trials.append(dict(config_id=cid,seed=seed,variant=cid))
            records.append(dict(seed=seed,report=report))
        table.append(dict(config_id=cid,seeds=records))
    write(directory/'cohort.json',dict(users=[uid],catalog=[pid],
        candidates=[dict(user_id=uid,candidate_set_id=candidate['candidate_set_id'],count=len(candidate['problem_ids']))]))
    write(directory/'trials.json',trials)
    write(directory/'scoreboard.json',table)
    indices=np.full((8,1,10),-1,dtype=np.int32)
    indices[:,:,0]=0
    np.savez_compressed(directory/'rankings.npz',indices=indices)
    files={name:_digest(directory/name) for name in ('cohort.json','trials.json','scoreboard.json','rankings.npz')}
    manifest=write(directory/'manifest.json',dict(status='complete',stage='validation',
        test_labels_loaded=False,future_labels_used_by_trainers=False,
        context_id=features.context_id,artifact_kind='validation_fusion_grid',outputs=files))
    sources=[dict(name='main-models',config_ids=['popularity','content','cf','hybrid'],
        manifest=dict(path=str(manifest),sha256=_digest(manifest)))]
    config = tmp_path/'configs'/'dual.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',run_id='dual-fixture',
        output_root='out/dual',run_config=dict(path=str(run),sha256=_digest(run)),sources=sources)),encoding='utf-8')
    return config, features, tmp_path/'out/dual/dual-fixture', sources


def test_main_models_report_reuses_eight_rankings_and_publishes_both_ground_truths(dual_fixture, monkeypatch):
    from pers.experiments.temporal import dual_evaluation as runner
    config, _, target, sources = dual_fixture
    from pers.core.provenance import _digest
    before = {s['manifest']['path']:_digest(Path(s['manifest']['path'])) for s in sources}
    original = runner.load_relevances
    def load(*args, **kwargs):
        assert (target/'prepared.json').exists()
        assert not (target/'manifest.json').exists()
        return original(*args, **kwargs)
    monkeypatch.setattr(runner,'load_relevances',load)
    result = runner.run_evaluation(config)
    manifest = json.loads(result.read_text())
    summary = json.loads((target/'summary.json').read_text())
    text = (target/'report.md').read_text(encoding='utf-8')
    assert manifest['new_training_runs']==manifest['new_scoring_runs']==0
    assert manifest['test_labels_loaded'] is False
    assert len(summary['groups'])==4 and summary['trials']==8
    assert '\n## Solved\n' in text and '\n## Attempted\n' in text and 'NDCG@10 ± SD' in text
    assert text.count('Precision@10 ± SD')==2
    assert text.count('Hit Rate@10 ± SD')==2 and text.count('MRR@10 ± SD')==2
    assert 'Solved Precision' in text and 'Attempted Precision' in text
    for group in summary['groups']:
        assert set(group['ground_truths'])=={'solved','attempted','solved_sensitivity','attempted_sensitivity'}
        assert group['ground_truths']['solved']['mean_ndcg']==1
        assert group['ground_truths']['attempted']['mean_ndcg']==1
        assert group['ground_truths']['solved']['mean_precision']==pytest.approx(.1)
        assert group['ground_truths']['attempted']['mean_precision']==pytest.approx(.1)
        assert group['ground_truths']['solved']['mean_hit_rate']==1
        assert group['ground_truths']['solved']['mean_mrr']==1
        if len(group['seeds'])==3:
            assert group['ground_truths']['solved']['std_precision']==0
        assert group['challenge']['macro_band_ratio']==.5
        assert group['common_users']['users']==1
    assert all(_digest(Path(p))==h for p,h in before.items())
    with pytest.raises(ValueError,match='exists'):
        runner.run_evaluation(config)


@pytest.mark.parametrize('failure',['source_hash','context','test','candidate','solved_replay','missing_metric','nonfinite_metric','precision_replay','hit_rate_replay','mrr_replay'])
def test_invalid_sources_do_not_publish_a_dual_report(dual_fixture, failure, monkeypatch):
    from pers.experiments.temporal import dual_evaluation as runner
    from pers.core.provenance import _digest
    config, _, target, sources = dual_fixture
    source = Path(sources[0]['manifest']['path'])
    body = json.loads(source.read_text())
    if failure=='source_hash':
        source.write_text('{}')
    else:
        if failure=='context':body['context_id']='wrong'
        elif failure=='test':body['test_labels_loaded']=True
        elif failure=='candidate':
            data=source.parent/'cohort.json'
            rows=json.loads(data.read_text())
            rows['candidates'][0]['candidate_set_id']='wrong'
            write(data,rows)
            body['outputs']['cohort.json']=_digest(data)
        else:
            data=source.parent/'scoreboard.json'
            rows=json.loads(data.read_text())
            report=rows[0]['seeds'][0]['report']
            if failure=='solved_replay':report['macro_ndcg']=.123
            elif failure=='missing_metric':report.pop('macro_ndcg')
            elif failure=='nonfinite_metric':report['macro_ndcg']=float('nan')
            elif failure=='precision_replay':report['macro_precision']=.9
            elif failure=='hit_rate_replay':report['macro_hit_rate']=.9
            elif failure=='mrr_replay':report['macro_mrr']=.9
            write(data,rows)
            body['outputs']['scoreboard.json']=_digest(data)
        write(source,body)
        policy = yaml.safe_load(config.read_text())
        policy['sources'][0]['manifest']['sha256']=_digest(source)
        config.write_text(yaml.safe_dump(policy))
    if failure in {'source_hash','context','test'}:
        monkeypatch.setattr(runner,'load_relevances',lambda *a,**k:pytest.fail('invalid source reached labels'))
    with pytest.raises(ValueError):runner.run_evaluation(config)
    assert not (target/'manifest.json').exists()


def test_legacy_source_without_precision_is_replayed_without_retraining(dual_fixture):
    from pers.experiments.temporal import dual_evaluation as runner
    from pers.core.provenance import _digest
    config,_,target,sources=dual_fixture
    source=Path(sources[0]['manifest']['path'])
    table_path=source.parent/'scoreboard.json'
    table=json.loads(table_path.read_text())
    for group in table:
        for record in group['seeds']:
            for name in ('macro_precision','macro_hit_rate','macro_mrr'):
                record['report'].pop(name,None)
    write(table_path,table)
    body=json.loads(source.read_text());body['outputs']['scoreboard.json']=_digest(table_path)
    write(source,body)
    policy=yaml.safe_load(config.read_text());policy['sources'][0]['manifest']['sha256']=_digest(source)
    config.write_text(yaml.safe_dump(policy))
    runner.run_evaluation(config)
    summary=json.loads((target/'summary.json').read_text())
    assert all(g['ground_truths']['solved']['mean_precision']==pytest.approx(.1) for g in summary['groups'])


def test_dual_evaluator_rejects_test_stage_before_future_inputs(validation_run, tmp_path):
    from pers.experiments.temporal import dual_evaluation as runner
    from pers.core.provenance import _digest
    run, data, _, _ = validation_run
    data['stage']='test'
    run.write_text(yaml.safe_dump(data))
    path=tmp_path/'configs'/'dual-test.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1',run_id='no-test',output_root='out',
        run_config=dict(path=str(run),sha256=_digest(run)),sources=[])))
    with pytest.raises(ValueError):runner.run_evaluation(path)


def test_unselected_grid_point_is_not_evaluated(dual_fixture):
    from pers.experiments.temporal import dual_evaluation as runner
    from pers.core.provenance import _digest
    config, _, target, sources=dual_fixture
    directory=Path(sources[0]['manifest']['path']).parent
    table=json.loads((directory/'scoreboard.json').read_text())
    table.append(dict(config_id='not-selected',seeds=[dict(seed=0,report={})]))
    write(directory/'scoreboard.json',table)
    trials=json.loads((directory/'trials.json').read_text())
    trials.append(dict(config_id='not-selected',seed=0,variant='hybrid'))
    write(directory/'trials.json',trials)
    with np.load(directory/'rankings.npz') as data:indices=data['indices']
    # Invalid data in an unselected trial must not enter relevance evaluation.
    np.savez_compressed(directory/'rankings.npz',indices=np.concatenate([indices,np.full_like(indices[:1],999)]))
    manifest=json.loads((directory/'manifest.json').read_text())
    for name in ('scoreboard.json','trials.json','rankings.npz'):manifest['outputs'][name]=_digest(directory/name)
    write(directory/'manifest.json',manifest)
    policy=yaml.safe_load(config.read_text())
    policy['sources'][0]['config_ids']=['hybrid']
    policy['sources'][0]['manifest']['sha256']=_digest(directory/'manifest.json')
    config.write_text(yaml.safe_dump(policy))
    runner.run_evaluation(config)
    summary=json.loads((target/'summary.json').read_text())
    assert summary['trials']==3 and len(summary['groups'])==1
    assert summary['groups'][0]['config_id']=='hybrid'


@pytest.mark.parametrize('selection',[None,[],['unknown'],['hybrid','hybrid']])
def test_explicit_unique_existing_config_selection_is_required(dual_fixture, selection):
    from pers.experiments.temporal import dual_evaluation as runner
    config, _, target, _=dual_fixture
    policy=yaml.safe_load(config.read_text())
    policy['sources'][0]['config_ids']=['hybrid']
    if selection is None:policy['sources'][0].pop('config_ids')
    else:policy['sources'][0]['config_ids']=selection
    config.write_text(yaml.safe_dump(policy))
    with pytest.raises(ValueError):runner.run_evaluation(config)
    assert not target.exists()
