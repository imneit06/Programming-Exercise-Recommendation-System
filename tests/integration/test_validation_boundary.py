"""Synthetic main-run boundaries; no actual training or Test labels."""
from dataclasses import fields
import json
from pathlib import Path

import pytest
import yaml


def test_feature_context_has_no_future_inputs(validation_run,monkeypatch):
    from pers.data.run_inputs import load_validation_features
    path,_,fixture,_=validation_run
    recipe=fixture[4]
    forbidden=[Path(recipe['validation_manifest']['path']).parent,
               Path(recipe['test_as_of_manifest']['path']).parent,
               Path(recipe['normalized_manifest']['path']).parent]
    original=Path.open
    def restricted(p,*args,**kwargs):
        if any(p.resolve().is_relative_to(base.resolve()) for base in forbidden):
            raise AssertionError('feature branch opened future/unfiltered inputs')
        return original(p,*args,**kwargs)
    monkeypatch.setattr(Path,'open',restricted)
    features=load_validation_features(path)
    assert features.as_of.cutoff.isoformat()=='2025-01-01T00:00:00+00:00'
    assert len(features.user_ids)==1
    assert not ({f.name for f in fields(features)} & {'labels','label_paths','normalized_manifest','test_labels'})


def test_labels_are_loaded_only_after_ranking(validation_run,monkeypatch):
    from pers.experiments.execution import execute_validation
    path,_,fixture,_=validation_run
    labels_root=Path(fixture[4]['validation_manifest']['path']).parent/'labels'
    original=Path.open
    state={'ranked':False,'evaluated':False}
    def restricted(p,*args,**kwargs):
        if p.resolve().is_relative_to(labels_root.resolve()) and not state['ranked']:
            raise AssertionError('labels read before ranking completed')
        return original(p,*args,**kwargs)
    monkeypatch.setattr(Path,'open',restricted)
    def rank(features):
        assert not state['evaluated']
        state['ranked']=True
        return ['synthetic-ranking']
    def evaluate(rankings,labels):
        assert rankings==['synthetic-ranking']
        assert labels.labels[0].problem_ids==('10/B',)
        state['evaluated']=True
        return 'synthetic-result'
    assert execute_validation(path,rank,evaluate)=='synthetic-result'
    assert state['evaluated']


def test_future_label_corruption_does_not_change_features(validation_run):
    from pers.data.run_inputs import load_validation_features
    from pers.evaluation.run_inputs import load_validation_labels
    path,_,fixture,_=validation_run
    before=load_validation_features(path)
    label_dir=Path(fixture[4]['validation_manifest']['path']).parent/'labels'
    next(label_dir.glob('*.json')).write_text('invalid synthetic future labels')
    after=load_validation_features(path)
    assert before==after
    with pytest.raises(ValueError,match='checksum'):
        load_validation_labels(path)


@pytest.mark.parametrize('failure',['frozen_hash','no_freeze','copied_protocol','forged_roles','freeze_id','revoked_review','future_events'])
def test_invalid_main_inputs_never_dispatch_ranker(validation_run,failure):
    from pers.experiments.execution import execute_validation
    import hashlib
    path,config,fixture,directory=validation_run
    if failure=='frozen_hash':
        config['frozen_manifest']['sha256']='0'*64
    elif failure=='no_freeze':
        config['frozen_manifest']['path']=str(directory/'missing.json')
    elif failure=='copied_protocol':
        (directory/'protocol.yaml').write_text('tampered protocol')
    elif failure=='revoked_review':
        review=Path(fixture[3]['g2_review_reference'])
        data=json.loads(review.read_text());data['decision']='PENDING';review.write_text(json.dumps(data))
    elif failure=='future_events':
        view=Path(fixture[4]['train_as_of_manifest']['path']).parent
        with (view/'events.parquet').open('ab') as stream:stream.write(b'corrupted feature view')
    else:
        manifest=directory/'manifest.json'
        data=json.loads(manifest.read_text())
        if failure=='freeze_id':
            data['contract']['manifest_id']='unreviewed-freeze-id'
        else:
            data['feature_inputs']['train_as_of_manifest']=data['feature_inputs']['test_as_of_manifest']
        manifest.write_text(json.dumps(data))
        config['frozen_manifest']['sha256']=hashlib.sha256(manifest.read_bytes()).hexdigest()
    path.write_text(yaml.safe_dump(config))
    def forbidden(*args):
        raise AssertionError('invalid inputs reached ranker/evaluator')
    with pytest.raises((ValueError,FileNotFoundError)):
        execute_validation(path,forbidden,forbidden)


def test_check_run_inputs_cli_does_not_load_labels(validation_run,monkeypatch,capsys):
    from pers.cli import main
    path,_,fixture,_=validation_run
    forbidden=Path(fixture[4]['validation_manifest']['path']).parent
    original=Path.open
    def restricted(p,*args,**kwargs):
        if p.resolve().is_relative_to(forbidden.resolve()):
            raise AssertionError('feature-check CLI accessed future Validation artifacts')
        return original(p,*args,**kwargs)
    monkeypatch.setattr(Path,'open',restricted)
    assert main(['check-run-inputs','--config',str(path)])==0
    assert 'no models or labels loaded' in capsys.readouterr().out


def test_validation_config_cannot_select_test_stage(validation_run):
    from pers.data.run_inputs import load_validation_features
    path,config,*_=validation_run
    config['stage']='test'
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError,match='G3|Test'):
        load_validation_features(path)


def test_config_change_during_rank_blocks_evaluator(validation_run):
    from pers.experiments.execution import execute_validation
    path,config,*_=validation_run
    def rank(features):
        config['stage']='test'
        path.write_text(yaml.safe_dump(config))
        return []
    def forbidden(*args):
        raise AssertionError('changed config reached evaluator')
    with pytest.raises(ValueError,match='changed'):
        execute_validation(path,rank,forbidden)


def test_lazy_ranking_is_exhausted_before_labels(validation_run,monkeypatch):
    from pers.experiments.execution import execute_validation
    path,_,fixture,_=validation_run
    labels_root=Path(fixture[4]['validation_manifest']['path']).parent/'labels'
    state={'completed':False}
    original=Path.open
    def restricted(p,*args,**kwargs):
        if p.resolve().is_relative_to(labels_root.resolve()) and not state['completed']:
            raise AssertionError('labels opened before lazy ranking finished')
        return original(p,*args,**kwargs)
    monkeypatch.setattr(Path,'open',restricted)
    def rank(features):
        yield 'synthetic-ranking'
        state['completed']=True
    def evaluate(rankings,labels):
        assert state['completed'] and rankings==['synthetic-ranking']
        return 'done'
    assert execute_validation(path,rank,evaluate)=='done'


def test_lazy_rank_config_mutation_is_checked_before_evaluation(validation_run):
    from pers.experiments.execution import execute_validation
    path,config,*_=validation_run
    def rank(features):
        config['stage']='test'
        path.write_text(yaml.safe_dump(config))
        yield 'synthetic-ranking'
    def forbidden(*args):
        raise AssertionError('lazy config mutation reached evaluator')
    with pytest.raises(ValueError,match='changed'):
        execute_validation(path,rank,forbidden)


def _record_freeze_on_other_machine(validation_run, foreign_root, relative=None):
    """Simulate a freeze made in another checkout: only absolute source paths differ."""
    import hashlib
    path,config,fixture,directory=validation_run
    manifest=directory/'manifest.json'
    data=json.loads(manifest.read_text())
    local_root=Path(data['source_context']['reference_root'])
    def foreign(value):
        rel=Path(value).relative_to(local_root)
        return foreign_root+''.join('\\'+part for part in rel.parts)
    data['source_context']={k:foreign(v) for k,v in data['source_context'].items()}
    if relative is not None:
        data['source_context']['protocol_path']=foreign_root+'\\'+relative
    manifest.write_text(json.dumps(data))
    config['frozen_manifest']['sha256']=hashlib.sha256(manifest.read_bytes()).hexdigest()
    path.write_text(yaml.safe_dump(config))


FOREIGN_ROOT=r'C:\Users\teammate\CODE\Programming-Exercise-Recommendation-System'


def test_freeze_recorded_in_another_checkout_runs_in_this_checkout(validation_run):
    from pers.experiments.execution import execute_validation
    from pers.data.run_inputs import load_validation_features
    path,*_=validation_run
    expected=load_validation_features(path)
    _record_freeze_on_other_machine(validation_run,FOREIGN_ROOT)
    assert load_validation_features(path).context_id==expected.context_id
    def evaluate(rankings,labels):
        assert labels.labels[0].problem_ids==('10/B',)
        return 'evaluated'
    assert execute_validation(path,lambda features:['synthetic-ranking'],evaluate)=='evaluated'


def test_foreign_checkout_still_requires_same_relative_protocol(validation_run):
    from pers.experiments.execution import execute_validation
    path,*_=validation_run
    _record_freeze_on_other_machine(validation_run,FOREIGN_ROOT,relative='other-protocol.yaml')
    def forbidden(*args):
        raise AssertionError('mismatched protocol path reached ranker/evaluator')
    with pytest.raises(ValueError,match='protocol path'):
        execute_validation(path,forbidden,forbidden)
