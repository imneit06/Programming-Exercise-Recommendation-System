"""Synthetic pilot statistics and fail-closed review/Gate tests."""
import json
from pathlib import Path

import pytest
import yaml

from pers.evaluation.labels import run_development
from pers.evaluation.pilot import analyze_pilot, check_gate, summarize_events


def event(sid,problem,verdict='WRONG_ANSWER',**extra):
    row=dict(user_id='u',submission_id=sid,problem_id=problem,verdict=verdict,
             participant_type='PRACTICE',is_team=False,train_activity_eligible=True,
             event_time='2024-12-01T00:00:00+00:00',verdict_basis='current_observation_proxy')
    row.update(extra)
    return row


def test_problem_acceptance_rate_counts_distinct_problems():
    rows=[event(1,'a','OK'),event(2,'a','OK'),event(3,'a'),event(4,'b'),event(5,'b')]
    result=summarize_events(rows,['u','empty'],{'a':{'rating':1200,'tags':['dp','math']},'b':{'rating':None,'tags':[]}})
    user=result['per_user']['u']
    assert user['attempted_problems']==2 and user['accepted_problems']==1
    assert user['submissions']==5 and user['submissions_per_problem']==2.5
    assert user['problem_acceptance_rate']==0.5
    assert user['submission_acceptance_rate']==0.4
    assert result['per_user']['empty']['problem_acceptance_rate'] is None


def test_repeated_observation_is_not_a_new_submission():
    row=event(1,'a','OK')
    result=summarize_events([row,row],['u'],{})
    assert result['per_user']['u']['submissions']==1
    assert result['duplicate_user_submission_rows']==1


def test_mixed_participant_scope_deduplicates_problem_union():
    rows=[event(1,'a','OK',participant_type='CONTESTANT'),event(2,'a',participant_type='PRACTICE')]
    result=summarize_events(rows,['u'],{})
    assert result['per_user']['u']['attempted_problems']==1
    assert result['by_participant_type']['CONTESTANT']['attempted_pairs']==1
    assert result['by_participant_type']['PRACTICE']['accepted_pairs']==0
    assert result['combined_individual']['attempted_pairs']==1


def test_team_success_does_not_inflate_proficiency_evidence():
    rows=[event(1,'a','OK',is_team=True,train_activity_eligible=False),event(2,'b','OK')]
    result=summarize_events(rows,['u'],{'a':{'rating':2000,'tags':['dp']},'b':{'rating':1200,'tags':['dp']}})
    assert result['per_user']['u']['accepted_problems']==2
    assert result['proficiency_evidence']['per_user']['u']['distinct_rated_individual_ac']==1
    assert result['proficiency_evidence']['chosen_minimum_evidence'] is None


def test_tags_membership_counts_are_not_summed_as_unique_pairs():
    result=summarize_events([event(1,'a','OK')],['u'],{'a':{'rating':1000,'tags':['dp','math']}})
    assert result['by_tag']['dp']['attempted_pairs']==1
    assert result['by_tag']['math']['attempted_pairs']==1
    assert result['overall']['attempted_pairs']==1


def test_zero_and_missing_evidence_are_reported_separately():
    rows=[event(1,'unknown','OK'),event(2,'a')]
    result=summarize_events(rows,['u','empty'],{})
    assert result['proficiency_evidence']['users_without_rated_individual_ac']==2
    assert result['per_user']['u']['accepted_problems']==1
    assert result['per_user']['empty']['accepted_problems']==0
    assert result['missing_metadata_event_rows']==2


@pytest.fixture
def pilot_case(case,tmp_path):
    _,add,make,*_=case
    add(when='2024-12-01T00:00:00Z')
    add(2,problem='10/B')
    snapshot,_,p04=make()
    report=run_development(p04)
    p04config=yaml.safe_load(p04.read_text())
    protocol=dict(schema_version='0.1',protocol_version=None,state='draft',evaluation_mode='historical_temporal',
        cutoffs=dict(t_train=None,t_test=None,t_end=None),gate=dict(status='PENDING',review_reference=None,
            thresholds=dict(coverage_min=None,candidates_per_user_min=None,users_min=None,practice_labels_min=None)),
        g2_review_reference=None)
    protocol_path=tmp_path/'protocol.yaml'
    protocol_path.write_text(yaml.safe_dump(protocol))
    config=dict(schema_version='0.1',purpose='smoke_development_review',
        p04_manifest=str(Path(p04config['output_root'])/report['run_id']/'manifest.json'),
        protocol_path=str(protocol_path),output_root=str(tmp_path/'pilot'),run_id='pilot-fixture',
        gate_review=None)
    path=tmp_path/'pilot-analysis.yaml'
    path.write_text(yaml.safe_dump(config))
    return snapshot,path,protocol_path,config


def test_coverage_partition_and_primary_reasons_reconcile(pilot_case):
    snapshot,path,_,_=pilot_case
    report=analyze_pilot(snapshot,path)
    data=json.loads(report.report_path.read_text())
    counts=data['coverage']['counts']
    assert counts['practice_confirmed']+counts['practice_unknown']+counts['practice_excluded']==counts['catalog']
    assert counts['global_candidates']+counts['missing_rating']+counts['practice_unknown']+counts['practice_excluded']==counts['catalog']
    assert data['eda']['per_user']


def test_gate_missing_review_is_pending(pilot_case):
    snapshot,path,_,_=pilot_case
    report=analyze_pilot(snapshot,path)
    decision=check_gate(report,path)
    assert decision.status=='PENDING'
    assert not decision.main_experiment_allowed


def test_failed_gate_never_changes_protocol(pilot_case):
    snapshot,path,protocol,_=pilot_case
    before=protocol.read_bytes()
    report=analyze_pilot(snapshot,path)
    decision=check_gate(report,path)
    assert decision.status=='PENDING'
    assert protocol.read_bytes()==before


def test_smoke_cannot_be_declared_main_dataset_gate_pass(pilot_case):
    snapshot,path,_,config=pilot_case
    config['gate_review']={'status':'PASS','reference':'made-up'}
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError):
        analyze_pilot(snapshot,path)


def test_pilot_cli_and_immutable_output(pilot_case):
    from pers.cli import main
    _,path,_,_=pilot_case
    assert main(['pilot','--config',str(path)])==0
    with pytest.raises(FileExistsError):
        analyze_pilot(pilot_case[0],path)


def test_existing_review_required_is_not_downgraded_to_pending(pilot_case):
    snapshot,path,protocol,_=pilot_case
    config=yaml.safe_load(protocol.read_text())
    config['gate']['status']='REVIEW_REQUIRED'
    protocol.write_text(yaml.safe_dump(config))
    report=analyze_pilot(snapshot,path)
    assert check_gate(report,path).status=='REVIEW_REQUIRED'


def test_pilot_scope_produces_review_without_requiring_crawl_again(pilot_case):
    snapshot,path,protocol,config=pilot_case
    config['purpose']='pilot_development_review'
    path.write_text(yaml.safe_dump(config))
    before=protocol.read_bytes()
    report=analyze_pilot(snapshot,path)
    data=json.loads(report.report_path.read_text())
    decision=check_gate(report,path)
    assert report.scope==data['scope']=='pilot_development_review'
    assert data['eda']['overall']['users']==1
    assert decision.status=='PENDING' and not decision.main_experiment_allowed
    assert 'pilot_scope_is_not_main_dataset' in decision.reasons
    assert 'pilot_crawl_schedule_config_not_approved' not in decision.reasons
    assert protocol.read_bytes()==before
    assert data['open_decisions']['minimum_proficiency_evidence'] is None


@pytest.mark.parametrize('purpose',['pilot_development_review','dataset_development_review'])
def test_pilot_scope_cannot_approve_gate(pilot_case,purpose):
    snapshot,path,_,config=pilot_case
    config.update(purpose=purpose,gate_review={'status':'PASS'})
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError):
        analyze_pilot(snapshot,path)


def test_dataset_development_scope_does_not_claim_main_gate_or_pilot_size(pilot_case):
    snapshot,path,protocol,config=pilot_case
    config['purpose']='dataset_development_review'
    path.write_text(yaml.safe_dump(config))
    before=protocol.read_bytes()
    report=analyze_pilot(snapshot,path)
    data=json.loads(report.report_path.read_text())
    decision=check_gate(report,path)
    assert report.scope=='dataset_development_review'
    assert 'dataset_scope_not_reviewed_at_G2' in decision.reasons
    assert decision.status=='PENDING' and not decision.main_experiment_allowed
    assert data['open_decisions']['gate_threshold_values'] is None
    assert protocol.read_bytes()==before


@pytest.mark.parametrize('status',['PENDING','REVIEW_REQUIRED'])
def test_unreviewed_gate_blocks_main_run(validation_run,status):
    from pers.experiments.execution import execute_validation
    path,_,fixture,_=validation_run
    fixture[3]['gate']['status']=status
    fixture[5]()
    def forbidden(*args):
        raise AssertionError('unreviewed Gate dispatched a main run')
    with pytest.raises(ValueError,match='not ready'):
        execute_validation(path,forbidden,forbidden)


def test_validation_inputs_exclude_test_label_paths(validation_run,tmp_path,monkeypatch):
    from pers.data.run_inputs import load_validation_features
    path,config,*_=validation_run
    sentinel=tmp_path/'test-labels.json'
    config['test_labels']=str(sentinel)
    path.write_text(yaml.safe_dump(config))
    original=Path.open
    def restricted(p,*args,**kwargs):
        if p==sentinel:raise AssertionError('Test label path was accessed')
        return original(p,*args,**kwargs)
    monkeypatch.setattr(Path,'open',restricted)
    with pytest.raises(ValueError,match='fields'):
        load_validation_features(path)
