"""Synthetic merged freeze approvals and input boundaries; never real approval."""
import gzip
import json
from pathlib import Path

import pytest
import yaml

from test_merge import merge_fixture, digest


@pytest.fixture
def merged_freeze(merge_fixture):
    from pers.data.merge import run_merge
    from pers.data.temporal import prepare_as_of
    from pers.evaluation.validation_preparation import prepare_validation
    from pers.core.contracts import SnapshotManifest
    from pers.data.datasets import _user
    f=merge_fixture
    root=f['config'].parent
    for i,verdict in enumerate(['OK','WRONG_ANSWER']):
        f['update'](i,'submission_versions',f"UPDATE t SET event_time=TIMESTAMPTZ '2025-06-01T00:00:00Z',verdict='{verdict}'")
    run_merge(f['config'])
    parent=f['output']/'manifest.json'
    views={}
    for name,cutoff in [('train','2025-05-01T00:00:00Z'),('test','2025-07-01T00:00:00Z')]:
        policy=root/(name+'.yaml')
        policy.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
            normalized_manifest=str(parent),output_root=str(root/'asof'),view_id=name,
            cutoff=cutoff,observed_through='2026-01-03T00:00:00Z')))
        view,_=prepare_as_of(policy)
        views[name]=view.views['events'].parent/'manifest.json'
    policy=root/'labels.yaml'
    policy.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        as_of_manifest=str(views['train']),normalized_manifest=str(parent),
        output_root=str(root/'validation'),run_id='prepared',window_end='2025-07-01T00:00:00Z')))
    prepare_validation(policy)
    validation=root/'validation/prepared/manifest.json'
    cohort=root/'cohort.json'
    cohort.write_text(json.dumps(dict(schema_version='0.1',cohort_id='fixture',
        user_ids=[_user('Alice'),_user('Bob')],selection_basis='all collected fixture users; no label filter')))
    study=root/'study.json'
    study.write_text(json.dumps(dict(schema_version='0.1',policy_id='fixture-study',rules={'scope':'synthetic only'})))
    def ref(p):return dict(path=str(p),sha256=digest(p))
    recipe=dict(schema_version='0.1',freeze_id='fixture-merged',output_root=str(root/'frozen'),
        normalized_manifest=ref(parent),train_as_of_manifest=ref(views['train']),test_as_of_manifest=ref(views['test']),
        validation_manifest=ref(validation),cohort=ref(cohort),study_policy=ref(study))
    protocol=dict(schema_version='0.1',protocol_version='fixture-merged',state='locked',evaluation_mode='historical_temporal',
        cutoffs=dict(t_train='2025-05-01T00:00:00Z',t_test='2025-07-01T00:00:00Z',t_end='2025-09-01T00:00:00Z'),
        gate=dict(status='PASS',review_reference=str(root/'gate-review.json'),
            thresholds=dict(coverage_min=.5,candidates_per_user_min=1,users_min=1,practice_labels_min=1)),
        g2_review_reference=str(root/'g2-review.json'))
    pp=root/'protocol.yaml';rp=root/'freeze.yaml'
    def approve():
        rp.write_text(yaml.safe_dump(recipe));pp.write_text(yaml.safe_dump(protocol))
        for kind,decision,p in [('gate_review','PASS',protocol['gate']['review_reference']),
                                ('g2_review','APPROVED',protocol['g2_review_reference'])]:
            Path(p).write_text(json.dumps(dict(schema_version='0.1',kind=kind,decision=decision,
                reviewed_by='synthetic reviewer',reviewed_at='2026-01-05T00:00:00Z',
                protocol_sha256=digest(pp),freeze_inputs_sha256=digest(rp))))
    approve()
    return dict(root=root,parent=parent,validation=validation,recipe=recipe,protocol=protocol,
        pp=pp,rp=rp,approve=approve,snapshot=SnapshotManifest.from_dict(json.loads(parent.read_text())['contract']),
        output=root/'frozen/fixture-merged')


def freeze(f):
    from pers.data.freeze import freeze_protocol
    from pers.core.contracts import GateDecision
    return freeze_protocol(f['snapshot'],f['pp'],GateDecision('PASS',(),True),inputs_path=f['rp'])


def test_two_baselines_use_real_prepared_solved_and_attempted(merged_freeze, monkeypatch):
    import pers.experiments.temporal.runner as module
    f = merged_freeze
    freeze(f)
    frozen = f['output']/'manifest.json'
    run = f['root']/'run.yaml'
    run.write_text(yaml.safe_dump(dict(schema_version='0.1', stage='validation', protocol_path=str(f['pp']),
        frozen_manifest=dict(path=str(frozen), sha256=digest(frozen)))))
    band = dict(delta_low=0, delta_high=200)
    configs = {
        'profiles_config': dict(schema_version='0.1', challenge_band=band,
            estimator=dict(estimator_version='fixture', quantile=.8, window='all', min_evidence=1,
                quantile_method='linear', skill_smoothing_strength=5, tag_min_evidence=2.0)),
        'content_config': dict(schema_version='0.1', challenge_band=band,
            content=dict(weight_topic=.5, weight_difficulty=.5, tau=100)),
        'bpr_config': dict(schema_version='0.1', bpr={})}
    refs = {}
    for name, body in configs.items():
        path = f['root']/(name+'.yaml')
        path.write_text(yaml.safe_dump(body))
        refs[name] = dict(path=str(path), sha256=digest(path))
    config = f['root']/'experiments.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1', run_config=str(run), **refs,
        seeds=[0, 1, 2], models=['popularity', 'content'], relevances=['solved', 'attempted'],
        output_root=str(f['root']/'runs'), run_id='fixture-baselines')))
    monkeypatch.setattr(module, 'train_bpr', lambda *a, **k: pytest.fail('BPR was selected'))
    result = module.run_validation(config)
    publication = json.loads(result.read_text())
    for model in publication['models']:
        assert model['reports']['solved']['ranking_users'] == 1
        assert model['reports']['attempted']['ranking_users'] == 2
        assert model['reports']['solved']['macro_precision'] == .1
        assert model['reports']['attempted']['macro_precision'] == .1
    assert 'Attempted' in (result.parent/'report.md').read_text()


def test_merged_freeze_keeps_all_sources_and_feature_label_boundary(merged_freeze,monkeypatch):
    from pers.data.run_inputs import load_validation_features
    from pers.evaluation.run_inputs import load_validation_labels
    from pers.data.datasets import _user
    f=merged_freeze
    freeze(f)
    frozen=f['output']/'manifest.json'
    body=json.loads(frozen.read_text())
    assert body['sealed_test_scope']['labels_loaded'] is False
    assert len(body['source_manifests'])==len(body['raw_manifests'])==2
    run=f['root']/'run.yaml'
    run.write_text(yaml.safe_dump(dict(schema_version='0.1',stage='validation',protocol_path=str(f['pp']),
        frozen_manifest=dict(path=str(frozen),sha256=digest(frozen)))))
    original=Path.open
    forbidden=[f['validation'].parent,Path(f['recipe']['test_as_of_manifest']['path']).parent,f['parent'].parent,
        f['root']/'raw-b',f['root']/'raw']
    with monkeypatch.context() as m:
        def restricted(p,*args,**kwargs):
            if any(p.resolve().is_relative_to(q) for q in forbidden):raise AssertionError('future data opened by features')
            return original(p,*args,**kwargs)
        m.setattr(Path,'open',restricted)
        features=load_validation_features(run)
    from pers.experiments.execution import execute_validation
    state={'ranked':False}
    with monkeypatch.context() as m:
        def after_ranking_only(p,*args,**kwargs):
            if p.resolve().is_relative_to(f['validation'].parent) and not state['ranked']:
                raise AssertionError('prepared labels opened before ranking')
            return original(p,*args,**kwargs)
        m.setattr(Path,'open',after_ranking_only)
        def rank(context):state['ranked']=True;return ['synthetic ranking']
        assert execute_validation(run,rank,lambda ranks,labels:len(labels.labels))==2
    solved=load_validation_labels(run,expected_context_id=features.context_id)
    attempted=load_validation_labels(run,expected_context_id=features.context_id,relevance='attempted')
    assert {l.user_id:l.problem_ids for l in solved.labels}=={_user('Alice'):('10/A',),_user('Bob'):()}
    assert all(l.problem_ids==('10/A',) for l in attempted.labels)
    from pers.data.run_inputs import _verified_validation
    from pers.experiments.temporal.dual_evaluation import load_relevances
    ctx,recipe,root,metadata=_verified_validation(run)
    pins={}
    truths,candidates,_=load_relevances(run,ctx,recipe,root,metadata,pins)
    assert truths['solved'][_user('Bob')]==()
    assert truths['attempted'][_user('Bob')]==('10/A',)
    assert f['root']/'raw-b/manifest.json' in pins
    # Future labels may be corrupt without changing a feature input.
    label=f['validation'].parent/'solved'/(_user('Alice')+'.json.gz')
    label.write_bytes(b'changed')
    assert load_validation_features(run)==features
    with pytest.raises(ValueError,match='checksum'):load_validation_labels(run)


@pytest.mark.parametrize('failure',['label_candidate','label_window','summary_count','attempted_outside','second_raw','pending','threshold'])
def test_bad_merged_inputs_never_publish_frozen_manifest(merged_freeze,failure):
    f=merged_freeze
    pub=json.loads(f['validation'].read_text())
    if failure in {'label_candidate','label_window','attempted_outside'}:
        folder='attempted' if failure=='attempted_outside' else 'solved'
        path=next((f['validation'].parent/folder).glob('*.json.gz'))
        row=json.loads(gzip.decompress(path.read_bytes()))
        if failure=='label_candidate':row['candidate_set_id']='wrong'
        elif failure=='label_window':row['window_end']='2025-09-01T00:00:00Z'
        else:row['problem_ids']=['999/X']
        path.write_bytes(gzip.compress(json.dumps(row).encode()))
        pub['outputs'][path.relative_to(f['validation'].parent).as_posix()]=digest(path)
    elif failure=='summary_count':
        path=f['validation'].parent/'summary.json';row=json.loads(path.read_text());row['solved']['positive_pairs']+=1
        path.write_text(json.dumps(row));pub['outputs']['summary.json']=digest(path)
    elif failure=='second_raw':
        (f['root']/'raw-b/manifest.json').write_text('{}')
    elif failure=='threshold':f['protocol']['gate']['thresholds']['users_min']=2  # Attempted has 2, Solved only 1
    elif failure=='pending':f['protocol']['gate']['status']='PENDING'
    f['validation'].write_text(json.dumps(pub))
    f['recipe']['validation_manifest']['sha256']=digest(f['validation'])
    f['approve']()
    with pytest.raises((ValueError,FileNotFoundError)):freeze(f)
    assert not (f['output']/'manifest.json').exists()


def candidate_config(f):
    def ref(p):return dict(path=str(p),sha256=digest(p))
    (f['root']/'AGENTS.md').write_text('synthetic fixture instructions')
    (f['root']/'pyproject.toml').write_text('[project]\nname="fixture"\nversion="0.0.0"\n')
    config=dict(schema_version='0.1',packet_id='fixture-review',freeze_id='fixture-freeze',
        expected_users=2,output_root=str(f['root']/'reviews'),
        **{k:f['recipe'][k] for k in ('normalized_manifest','train_as_of_manifest','test_as_of_manifest','validation_manifest')},
        validation_config=ref(f['root']/'labels.yaml'),base_protocol=ref(f['pp']),base_study_policy=f['recipe']['study_policy'])
    path=f['root']/'candidate.yaml';path.write_text(yaml.safe_dump(config))
    return path


def test_candidate_packet_rebuilds_without_approving_or_modifying_base(merged_freeze):
    from pers.data.g2_candidate import prepare_candidate
    from pers.data.freeze import freeze_from_config
    f=merged_freeze
    before=digest(f['pp'])
    path=prepare_candidate(candidate_config(f))
    manifest=json.loads(path.read_text())
    proposal=json.loads((path.parent/'proposal.json').read_text())
    assert manifest['approval_records_created'] is False and manifest['test_labels_loaded'] is False
    assert manifest['environment']['python']
    assert proposal['validation_rebuild_users']==2 and proposal['all_quantitative_conditions_met'] is True
    assert digest(f['pp'])==before
    assert not (path.parent/'gate-review.json').exists()
    with pytest.raises(ValueError,match='not ready'):
        freeze_from_config(path.parent/'protocol.yaml',path.parent/'freeze-inputs.yaml')
    # Synthetic promotion uses NEW approved copies; candidate packet stays immutable.
    before_packet={p:digest(p) for p in path.parent.iterdir() if p.is_file()}
    approved=f['root']/'configs/approved';approved.mkdir(parents=True)
    protocol=yaml.safe_load((path.parent/'protocol.yaml').read_text());protocol['state']='locked'
    protocol['gate'].update(status='PASS',review_reference=str(approved/'gate-review.json'))
    protocol['g2_review_reference']=str(approved/'g2-review.json')
    pp=approved/'protocol.yaml';pp.write_text(yaml.safe_dump(protocol))
    rp=approved/'freeze-inputs.yaml';rp.write_bytes((path.parent/'freeze-inputs.yaml').read_bytes())
    for kind,decision,p in [('gate_review','PASS',approved/'gate-review.json'),('g2_review','APPROVED',approved/'g2-review.json')]:
        p.write_text(json.dumps(dict(schema_version='0.1',kind=kind,decision=decision,reviewed_by='synthetic only',
            reviewed_at='2026-01-05T00:00:00Z',protocol_sha256=digest(pp),freeze_inputs_sha256=digest(rp))))
    assert freeze_from_config(pp,rp).snapshot_id==f['snapshot'].snapshot_id
    assert all(digest(p)==h for p,h in before_packet.items())


def test_candidate_rebuild_detects_false_labels_with_rebound_checksums(merged_freeze):
    from pers.data.g2_candidate import prepare_candidate
    from pers.data.datasets import _user, _json, _sha
    f=merged_freeze;uid=_user('Bob')
    p=f['validation'].parent/'solved'/(uid+'.json.gz')
    row=json.loads(gzip.decompress(p.read_bytes()))
    row['problem_ids']=row['sensitivity_problem_ids']=['10/A']
    row['label_set_id']=_sha(_json([row['candidate_set_id'],row['window_end'],['10/A'],['10/A']]).encode())
    p.write_bytes(gzip.compress(json.dumps(row).encode()))
    summary=f['validation'].parent/'summary.json';body=json.loads(summary.read_text())
    body['solved'].update(positive_pairs=2,users_with_labels=2,users_without_labels=0,sensitivity_positive_pairs=2)
    summary.write_text(json.dumps(body))
    per=f['validation'].parent/'per_user.json';rows=json.loads(per.read_text())
    next(r for r in rows if r['user_id']==uid)['solved']=1
    per.write_text(json.dumps(rows))
    pub=json.loads(f['validation'].read_text())
    for file in [p,summary,per]:pub['outputs'][file.relative_to(f['validation'].parent).as_posix()]=digest(file)
    f['validation'].write_text(json.dumps(pub));f['recipe']['validation_manifest']['sha256']=digest(f['validation'])
    with pytest.raises(ValueError,match='rebuild differs'):prepare_candidate(candidate_config(f))
    assert not (f['root']/'reviews/fixture-review/manifest.json').exists()


def test_candidate_rejects_equivalent_but_unbound_parent_path(merged_freeze):
    import shutil
    from pers.data.g2_candidate import prepare_candidate
    f=merged_freeze
    path=candidate_config(f);cfg=yaml.safe_load(path.read_text())
    original=Path(cfg['train_as_of_manifest']['path'])
    other=f['root']/'copied-train';shutil.copytree(original.parent,other)
    cfg['train_as_of_manifest']=dict(path=str(other/'manifest.json'),sha256=digest(other/'manifest.json'))
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError,match='parent binding'):prepare_candidate(path)
    assert not (f['root']/'reviews/fixture-review/manifest.json').exists()


def test_freeze_detects_source_changes_before_publication(merged_freeze,monkeypatch):
    from pers.data import freeze as module
    f=merged_freeze;original=module._digest;target=Path(module.__file__).resolve();calls=0
    def change(p):
        nonlocal calls
        if Path(p).resolve()==target:
            calls+=1
            if calls>1:return '0'*64
        return original(p)
    monkeypatch.setattr(module,'_digest',change)
    with pytest.raises(ValueError,match='source changed'):freeze(f)
    assert not (f['output']/'manifest.json').exists()
