"""Fixtures only: explain label attrition without changing production labels."""
import json
from dataclasses import replace

import pytest
import yaml

from pers.core.contracts import CandidateSet, utc_datetime
from pers.core.provenance import _digest
from pers.evaluation.labels import _labels_from_rows
from pers.experiments.analysis.temporal_label_audit import audit_user, aggregate, run_audit

CUTOFF=utc_datetime('2025-05-01T00:00:00Z','cutoff')
END=utc_datetime('2025-07-01T00:00:00Z','end')


def event(sid,pid,day='2025-05-02',activity='PRACTICE',verdict='OK',**changes):
    return {**dict(submission_id=sid,version_id=str(sid),problem_id=pid,event_time=day+'T00:00:00Z',
        observed_time='2026-01-01T00:00:00Z',attribution_verified=True,participant_type=activity,
        verdict=verdict,is_team=False,ghost=False),**changes}


def candidates():
    return CandidateSet('fixture','u','view','snapshot',CUTOFF,('C','D'),('C','D'),{'E':'missing_rating','A':'already_accepted_before_cutoff'}, {})


def test_hand_counted_funnel_retries_contest_history_and_candidate_loss():
    rows=[event(1,'A','2025-04-01','CONTESTANT'),event(2,'A'),
        event(3,'B',activity='CONTESTANT'),event(4,'B','2025-05-03'),
        event(5,'C'),event(5,'C'),event(6,'D',verdict='WRONG_ANSWER'),event(7,'E'),
        event(8,'F',is_team=True),event(9,'G',activity='VIRTUAL'),event(10,'H',ghost=True),
        event(11,'I',attribution_verified=False)]
    c=candidates();labels=_labels_from_rows(rows,CUTOFF,END,c)
    result=audit_user(rows,c,labels,{'C':3},2,END)
    assert labels.problem_ids==('C',)
    assert result['stages']==dict(window_activity=9,verified_practice=7,individual_practice=5,
        practice_ac=4,first_ac_practice=2,valid_labels=1,warm_labels=1)
    assert result['first_ac_rejections']=={'first_ac_before_cutoff':1,'first_ac_not_practice':1}
    assert result['candidate_rejections']=={'missing_rating':1}
    assert result['no_label_reason']=='has_labels'
    assert result['label_support_buckets']=={'1-4':1}


@pytest.mark.parametrize('rows,reason',[
    ([], 'no_window_activity'),
    ([event(1,'C',activity='CONTESTANT')],'no_verified_practice'),
    ([event(1,'C',is_team=True)],'no_individual_practice'),
    ([event(1,'C',verdict='WRONG_ANSWER')],'no_individual_practice_ac'),
    ([event(1,'C','2025-04-01'),event(2,'C')],'no_first_ac_practice'),
    ([event(1,'E')],'all_first_ac_practice_excluded'),
])
def test_no_label_partition(rows,reason):
    c=candidates();labels=_labels_from_rows(rows,CUTOFF,END,c)
    result=audit_user(rows,c,labels,{},0,END)
    assert result['no_label_reason']==reason
    summary=aggregate([result])
    assert summary['users_without_labels']==1
    assert summary['no_label_reasons']=={reason:1}


def test_cold_labels_stay_positive_and_missing_problem_is_not_inactivity():
    c=candidates();rows=[event(1,'C')];labels=_labels_from_rows(rows,CUTOFF,END,c)
    result=audit_user(rows,c,labels,{},0,END)
    assert result['stages']['valid_labels']==1 and result['stages']['warm_labels']==0
    assert result['no_label_reason']=='has_labels' and result['warm_user'] is False
    assert result['label_support_buckets']=={'0':1}
    rows=[event(2,None)];labels=_labels_from_rows(rows,CUTOFF,END,c)
    result=audit_user(rows,c,labels,{},0,END)
    assert result['window_submissions']==1 and result['no_label_reason']=='no_verified_practice'


def test_raw_activity_types_distinguish_contest_only_without_changing_partition():
    c=candidates();rows=[event(1,'D',activity='CONTESTANT'),event(1,'D',activity='CONTESTANT')]
    result=audit_user(rows,c,_labels_from_rows(rows,CUTOFF,END,c),{},0,END)
    assert result['observed_window_activity_types']=={'CONTESTANT':1}
    assert result['contest_only_observed'] is True
    assert result['no_label_reason']=='no_verified_practice'
    summary=aggregate([result])
    assert summary['unlabelled_users_only_contestant_observed']==1
    rows.append(event(2,'E',attribution_verified=False))
    result=audit_user(rows,c,_labels_from_rows(rows,CUTOFF,END,c),{},0,END)
    assert result['observed_window_activity_types']=={'CONTESTANT':1,'PRACTICE':1}
    assert result['contest_only_observed'] is False
    assert result['no_label_reason']=='no_verified_practice'


def test_audit_refuses_test_rows_and_labels_outside_funnel():
    c=candidates()
    with pytest.raises(ValueError,match='Validation end'):
        audit_user([event(1,'C','2025-07-01')],c,_labels_from_rows([],CUTOFF,END,c),{},0,END)
    rows=[event(1,'C')];labels=_labels_from_rows(rows,CUTOFF,END,c)
    with pytest.raises(ValueError,match='funnel'):
        audit_user([],c,labels,{},0,END)


@pytest.mark.parametrize('changes,reason',[
    ({'is_team':True},'ambiguous_team_first_ac'),
    ({'ghost':True},'ambiguous_ghost_first_ac'),
    ({'activity':None},'first_ac_activity_unknown'),
])
def test_prior_ambiguous_first_ac_is_not_replaced_by_later_practice(changes,reason):
    rows=[event(1,'C',**changes),event(2,'C','2025-05-03')]
    c=candidates();labels=_labels_from_rows(rows,CUTOFF,END,c)
    result=audit_user(rows,c,labels,{},0,END)
    assert result['first_ac_rejections']=={reason:1}
    assert result['stages']['valid_labels']==0


def test_ambiguous_tie_and_unknown_history_are_kept_as_exclusions():
    c=candidates()
    rows=[event(1,'C'),event(2,'C')]
    result=audit_user(rows,c,_labels_from_rows(rows,CUTOFF,END,c),{},0,END)
    assert result['first_ac_rejections']=={'ambiguous_first_ac_time':1}
    rows=[event(1,'C'),event(2,None,'2025-04-01')]
    result=audit_user(rows,c,_labels_from_rows(rows,CUTOFF,END,c),{},0,END)
    assert result['stages']['first_ac_practice']==1 and result['stages']['valid_labels']==0
    assert result['label_rejections']=={'incomplete_or_ambiguous_history':1}


@pytest.fixture
def audit_config(validation_run,tmp_path):
    def ref(path):return dict(path=str(path),sha256=_digest(path))
    data=dict(schema_version='0.1',run_id='fixture-funnel',output_root=str(tmp_path/'funnel-output'),
        run_config=ref(validation_run[0]),label_policy=ref(tmp_path/'p04.yaml'),
        expected_freeze_id='synthetic-freeze',expected_users=1)
    path=tmp_path/'funnel.yaml';path.write_text(yaml.safe_dump(data));return path,data


def test_runner_parity_and_immutable_output(audit_config):
    path,_=audit_config;manifest=run_audit(path)
    body=json.loads(manifest.read_text());summary=json.loads((manifest.parent/'summary.json').read_text())
    assert body['status']=='complete' and body['test_labels_loaded'] is False
    assert summary['baseline_label_parity'] is True
    assert summary['users_with_labels']==1 and summary['stages']['valid_labels']['pairs']==1
    assert summary['stages']['warm_labels']['pairs']==0
    with pytest.raises(ValueError,match='already exists'):run_audit(path)


def test_test_window_stops_before_reader(audit_config,tmp_path,monkeypatch):
    import pers.experiments.analysis.temporal_label_audit as module
    path,data=audit_config
    policy=tmp_path/'p04.yaml';cfg=yaml.safe_load(policy.read_text());cfg['window_end']='2025-09-01T00:00:00Z'
    policy.write_text(yaml.safe_dump(cfg));data['label_policy']['sha256']=_digest(policy)
    path.write_text(yaml.safe_dump(data))
    monkeypatch.setattr(module,'_label_reader',lambda *a:pytest.fail('Test rows opened'))
    with pytest.raises(ValueError,match='Validation only'):run_audit(path)


def test_parity_mismatch_cannot_publish(audit_config,monkeypatch):
    import pers.experiments.analysis.temporal_label_audit as module
    real=module.load_validation_labels
    def changed(*args,**kwargs):
        labels=real(*args,**kwargs)
        return replace(labels,labels=(replace(labels.labels[0],problem_ids=(),sensitivity_problem_ids=()),))
    monkeypatch.setattr(module,'load_validation_labels',changed)
    with pytest.raises(ValueError,match='frozen'):run_audit(audit_config[0])


def test_bad_pin_stops_before_features(tmp_path,monkeypatch):
    import pers.experiments.analysis.temporal_label_audit as module
    source=tmp_path/'source.yaml';source.write_text('{}')
    ref=dict(path=str(source),sha256='0'*64)
    config=tmp_path/'audit.yaml';config.write_text(yaml.safe_dump(dict(schema_version='0.1',run_id='fixture',
        output_root=str(tmp_path/'out'),run_config=ref,label_policy=ref,expected_freeze_id='fixture',expected_users=1)))
    monkeypatch.setattr(module,'_verified_validation',lambda *a:pytest.fail('features loaded'))
    with pytest.raises(ValueError,match='checksum'):run_audit(config)
