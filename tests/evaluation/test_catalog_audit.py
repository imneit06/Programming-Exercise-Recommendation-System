"""Synthetic-only metadata audit: no retrospective metadata passed to trainers."""
import json

import pytest
import yaml

from pers.experiments.analysis.catalog_audit import latest_current, compare_catalogs, replacement_candidates, run_audit
from pers.core.provenance import _digest

CUTOFF='2025-05-01T00:00:00Z'
BOUNDARY='2026-11-05T00:00:00Z'


def problem(pid,rating=1200,tags=None,observed='2026-11-01T00:00:00Z',kind='current_api'):
    return dict(problem_id=pid,contest_id=int(pid.split('/')[0]),rating=rating,
        tags=['dp'] if tags is None else tags,observed_time=observed,source_kind=kind)


def test_latest_current_is_bounded_deterministic_and_refuses_conflicting_ties():
    rows=[problem('10/A'),problem('10/A',1400,observed='2026-11-02T00:00:00Z'),
        problem('10/A',3000,observed='2026-11-06T00:00:00Z'),problem('10/B',kind='wayback')]
    selected,stats=latest_current(rows,BOUNDARY)
    assert selected['10/A']['rating']==1400 and '10/B' not in selected
    assert stats['after_observation_boundary']==1
    assert selected==latest_current(list(reversed(rows)),BOUNDARY)[0]
    latest=rows[1]
    assert latest_current([latest,dict(latest,name='duplicate provenance')],BOUNDARY)[0]['10/A']['rating']==1400
    with pytest.raises(ValueError,match='conflicting'):
        latest_current([latest,dict(latest,rating=2000)],BOUNDARY)


def test_metadata_replacement_keeps_historical_availability():
    historical=[problem('10/A'),problem('10/B',None),problem('10/C'),problem('20/A')]
    current={p['problem_id']:p for p in [problem('10/A',1600,['math']),problem('10/B',1800),
        problem('10/D'),problem('20/A')]}
    contests=[dict(contest_id=10,start_time='2024-01-01T00:00:00Z',duration_seconds=7200),
        dict(contest_id=20,start_time='2025-06-01T00:00:00Z',duration_seconds=7200)]
    summary,pool,blocked,changes=compare_catalogs(historical,current,contests,CUTOFF)
    assert pool=={'10/A','10/B'}
    assert blocked['10/D']=='availability_unproven_historical_membership'
    assert blocked['20/A']=='practice_excluded'
    assert summary['historical_only']==1 and summary['current_only']==1
    assert summary['outside_historical_with_contest_ended_before_cutoff']==1
    assert summary['rating_changed']==2 and summary['tags_changed']==1
    assert summary['rating_gained']==1
    assert {r['problem_id'] for r in changes}=={'10/A','10/B','10/C','10/D'}


def test_candidates_use_retained_all_type_ac_and_skip_history_only(make_as_of):
    view=make_as_of([], [dict(problem_id='10/A',rating=1200,tags=['dp'])])
    events=[dict(user_id='u',problem_id='10/A',verdict='OK'),
        dict(user_id='u',problem_id='10/B',verdict='SKIPPED'),
        dict(user_id='other',problem_id='10/C',verdict='OK')]
    candidates=replacement_candidates(view,'u',{'10/A','10/B','10/C'},{},events,'metadata-fixture')
    assert candidates.problem_ids==('10/B','10/C')
    assert candidates.sensitivity_problem_ids==('10/C',)


def test_audit_replays_frozen_labels_without_train_or_test(validation_run,tmp_path,monkeypatch):
    _,_,case,_=validation_run
    import pers.experiments.analysis.catalog_audit as module
    actual=module._label_reader
    def reader(snapshot,cutoff,window_end,path):
        assert window_end.isoformat()=='2025-07-01T00:00:00+00:00'
        return actual(snapshot,cutoff,window_end,path)
    monkeypatch.setattr(module,'_label_reader',reader)
    def ref(path):return dict(path=str(path),sha256=_digest(path))
    config=tmp_path/'audit.yaml'
    data=dict(schema_version='0.1',run_id='fixture-audit',output_root=str(tmp_path/'audit-output'),
        run_config=ref(validation_run[0]),label_policy=ref(tmp_path/'p04.yaml'),
        expected_freeze_id='synthetic-freeze',expected_users=1)
    config.write_text(yaml.safe_dump(data))
    output=run_audit(config)
    manifest=json.loads(output.read_text(encoding='utf-8'))
    summary=json.loads((output.parent/'summary.json').read_text(encoding='utf-8'))
    assert manifest['status']=='complete' and manifest['test_labels_loaded'] is False
    assert manifest['new_training_runs']==0 and manifest['new_scoring_runs']==0
    assert summary['baseline_label_parity'] is True
    assert summary['validation']['historical']['positive_pairs']==1
    # Fixture current API contains only A; heldout historical B disappears.
    assert summary['validation']['metadata_at_collection']['positive_pairs']==0
    assert summary['validation']['removed_positive_pairs']==1
    assert (output.parent/'report.md').exists()
    with pytest.raises(ValueError,match='already exists'):
        run_audit(config)


def test_mismatched_source_pin_stops_before_dataset_reads(tmp_path):
    cfg=tmp_path/'audit.yaml'
    source=tmp_path/'fake.yaml';source.write_text('fixture')
    data=dict(schema_version='0.1',run_id='fixture',output_root=str(tmp_path/'out'),
        run_config=dict(path=str(source),sha256='0'*64),label_policy=dict(path=str(source),sha256='0'*64),
        expected_freeze_id='fixture',expected_users=1)
    cfg.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError,match='checksum'):
        run_audit(cfg)
    assert not (tmp_path/'out').exists()


@pytest.fixture
def audit_config(validation_run,tmp_path):
    def ref(path):return dict(path=str(path),sha256=_digest(path))
    data=dict(schema_version='0.1',run_id='fixture-audit',output_root=str(tmp_path/'audit-output'),
        run_config=ref(validation_run[0]),label_policy=ref(tmp_path/'p04.yaml'),
        expected_freeze_id='synthetic-freeze',expected_users=1)
    config=tmp_path/'audit.yaml'
    config.write_text(yaml.safe_dump(data))
    return config,data


def test_test_window_policy_is_rejected_before_label_reader(audit_config,tmp_path,monkeypatch):
    import pers.experiments.analysis.catalog_audit as module
    config,data=audit_config
    policy=tmp_path/'test-policy.yaml'
    source=yaml.safe_load((tmp_path/'p04.yaml').read_text())
    source['window_end']='2025-09-01T00:00:00Z'
    policy.write_text(yaml.safe_dump(source))
    data['label_policy']=dict(path=str(policy),sha256=_digest(policy))
    config.write_text(yaml.safe_dump(data))
    def forbidden(*args,**kwargs):raise AssertionError('Test window reached labels')
    monkeypatch.setattr(module,'_label_reader',forbidden)
    with pytest.raises(ValueError,match='Validation only'):
        run_audit(config)
    assert not (tmp_path/'audit-output').exists()


def test_baseline_parity_failure_has_no_complete_output(audit_config,tmp_path,monkeypatch):
    from dataclasses import replace
    import pers.experiments.analysis.catalog_audit as module
    real=module.load_validation_labels
    def changed(*args,**kwargs):
        labels=real(*args,**kwargs)
        first=replace(labels.labels[0],problem_ids=(),sensitivity_problem_ids=())
        return replace(labels,labels=(first,))
    monkeypatch.setattr(module,'load_validation_labels',changed)
    with pytest.raises(ValueError,match='differ from frozen'):
        run_audit(audit_config[0])
    assert not (tmp_path/'audit-output').exists()


def test_first_contest_ac_does_not_become_new_practice_label(make_as_of):
    from pers.core.contracts import utc_datetime
    from pers.evaluation.labels import _labels_from_rows
    view=make_as_of([], [dict(problem_id='10/A',rating=1200,tags=['dp'])])
    candidates=replacement_candidates(view,'u',{'10/A'},{},[],'metadata-fixture')
    def event(sid,day,ptype):
        return dict(problem_id='10/A',submission_id=sid,version_id=str(sid),event_time=day,
            observed_time='2026-01-01T00:00:00Z',attribution_verified=True,
            verdict='OK',participant_type=ptype,is_team=False,ghost=False)
    labels=_labels_from_rows([event(1,'2024-12-01T00:00:00Z','CONTESTANT'),
        event(2,'2025-02-01T00:00:00Z','PRACTICE')],view.cutoff,
        utc_datetime('2025-07-01T00:00:00Z','end'),candidates)
    assert not labels.problem_ids


def test_contest_end_equal_cutoff_and_missing_calendar_stay_excluded():
    rows=[problem('10/A'),problem('20/A')]
    calendar=[dict(contest_id=10,start_time='2025-04-30T22:00:00Z',duration_seconds=7200)]
    _,pool,blocked,_=compare_catalogs(rows,{r['problem_id']:r for r in rows},calendar,CUTOFF)
    assert not pool and blocked=={'10/A':'practice_excluded','20/A':'practice_unknown'}
