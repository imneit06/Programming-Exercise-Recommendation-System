"""Synthetic first-AC/Practice fixtures; never experimental results."""
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest
import yaml

from pers.recommendation.candidates import build_candidates
from pers.evaluation.labels import build_labels, run_development


def sets(case):
    user,_,make,*_ = case
    snapshot,view,policy = make()
    candidates = build_candidates(view,user)
    labels = build_labels(snapshot,view.cutoff,datetime(2025,7,1,tzinfo=timezone.utc),candidates,policy)
    return candidates,labels


def test_contest_ac_before_cutoff_excludes_problem(case):
    _,event,*_ = case
    event(when='2024-12-01T00:00:00Z',ptype='CONTESTANT')
    event(2)
    candidates,labels = sets(case)
    assert '10/A' not in candidates.problem_ids
    assert labels.problem_ids == ()


def test_future_contest_ac_blocks_practice_label_not_candidate(case):
    _,event,*_ = case
    event(ptype='CONTESTANT')
    event(2,when='2025-03-01T00:00:00Z')
    candidates,labels = sets(case)
    assert '10/A' in candidates.problem_ids
    assert labels.exclusion_reasons['10/A']=='first_ac_not_practice'


def test_first_practice_ac_is_positive(case):
    _,event,*_ = case
    event()
    event(2,when='2025-03-01T00:00:00Z')
    _,labels = sets(case)
    assert labels.problem_ids == ('10/A',)


def test_unknown_practice_availability_is_ineligible(case):
    _,_,_,problems,*_ = case
    problems[0]['contestId'] = 999
    candidates,_ = sets(case)
    assert '999/A' not in candidates.problem_ids
    assert candidates.exclusion_reasons['999/A']=='practice_unknown'


@pytest.mark.parametrize('ptype',['VIRTUAL','OUT_OF_COMPETITION','MANAGER'])
def test_nontraining_type_ac_still_counts(case,ptype):
    _,event,*_ = case
    event(when='2024-12-01T00:00:00Z',ptype=ptype)
    candidates,_ = sets(case)
    assert '10/A' not in candidates.problem_ids


def test_ambiguous_team_or_first_ac_is_not_assumed_practice(case):
    _,event,*_ = case
    event(team=True)
    _,labels = sets(case)
    assert labels.problem_ids == ()
    assert labels.exclusion_reasons['10/A']=='ambiguous_team_first_ac'


def test_practice_confirmed_requires_contest_end_and_snapshot_membership(case):
    _,event,*_ = case
    event(problem='10/Z')
    candidates,labels = sets(case)
    assert '10/A' in candidates.problem_ids
    assert '10/Z' not in candidates.problem_ids
    assert labels.exclusion_reasons['10/Z']=='metadata_unverified_at_cutoff'


def test_unfinished_contest_is_excluded_and_gym_is_unknown(case):
    _,_,_,problems,raw,replace = case
    problems.append(dict(problems[0],contestId=100010,index='G'))
    for record in raw['requests']:
        if record['method']=='contest.list':
            replace(record,[dict(id=10,startTimeSeconds=1735686000,durationSeconds=7200)])
    candidates,_ = sets(case)
    assert candidates.exclusion_reasons['10/A']=='practice_excluded'
    assert candidates.exclusion_reasons['100010/G']=='practice_unknown'


def test_team_ac_blocks_candidate_but_is_not_positive(case):
    _,event,*_ = case
    event(when='2024-12-01T00:00:00Z',team=True)
    event(2)
    candidates,labels = sets(case)
    assert '10/A' not in candidates.problem_ids
    assert labels.problem_ids == ()


def test_skipped_is_not_accepted(case):
    _,event,*_ = case
    event(verdict='SKIPPED',when='2024-12-01T00:00:00Z')
    event(2)
    candidates,labels = sets(case)
    assert '10/A' in candidates.problem_ids and labels.problem_ids==('10/A',)
    assert '10/A' not in candidates.sensitivity_problem_ids
    assert labels.sensitivity_problem_ids == ()


def test_future_skipped_changes_only_label_sensitivity_not_candidates(case):
    _,event,*_ = case
    event(verdict='SKIPPED')
    event(2,when='2025-03-01T00:00:00Z')
    candidates,labels = sets(case)
    assert candidates.sensitivity_problem_ids==candidates.problem_ids
    assert labels.problem_ids==('10/A',) and labels.sensitivity_problem_ids==()


def test_first_ac_ties_are_ambiguous(case):
    _,event,*_ = case
    event()
    event(2,ptype='CONTESTANT')
    _,labels = sets(case)
    assert labels.problem_ids==()
    assert labels.exclusion_reasons['10/A']=='ambiguous_first_ac_time'


def test_window_end_is_exclusive(case):
    _,event,*_ = case
    event(when='2025-07-01T00:00:00Z')
    _,labels = sets(case)
    assert labels.problem_ids==()


def test_unrated_problem_is_excluded_but_empty_tags_allowed(case):
    _,_,_,problems,*_ = case
    problems[0].pop('rating')
    problems[1]['tags']=[]
    candidates,_=sets(case)
    assert candidates.exclusion_reasons['10/A']=='missing_rating'
    assert '10/B' in candidates.problem_ids


def test_candidate_filters_validate_and_only_use_metadata(case):
    user,_,make,*_=case
    _,view,_=make()
    assert build_candidates(view,user,{'rating_min':1300}).problem_ids==()
    with pytest.raises(ValueError):
        build_candidates(view,user,{'future_labels':['10/A']})


def test_future_events_do_not_change_candidates(case):
    user,event,make,*_=case
    _,first,_=make()
    before=build_candidates(first,user).problem_ids
    event()
    _,second,_=make()
    assert build_candidates(second,user).problem_ids==before


def test_development_run_is_immutable_and_gate_stays_pending(case):
    _,event,make,*_=case
    event()
    _,_,policy=make()
    result=run_development(policy)
    assert result['research_gate']=='PENDING'
    assert result['users_with_labels']==1
    with pytest.raises(FileExistsError):
        run_development(policy)


def test_practice_audit_cli(case):
    from pers.cli import main
    _,event,make,*_=case
    event()
    _,_,policy=make()
    assert main(['audit-practice','--config',str(policy)])==0


@pytest.mark.parametrize('window_end', ['2027-01-01T00:00:00Z','2026-01-03T00:00:00Z'])
def test_label_window_must_be_covered_by_boundary_and_user_collection(case,window_end):
    user,event,make,*_=case
    event()
    snapshot,view,policy=make()
    config=yaml.safe_load(policy.read_text())
    config['window_end']=window_end
    policy.write_text(yaml.safe_dump(config))
    candidates=build_candidates(view,user)
    with pytest.raises(ValueError,match='observ'):
        build_labels(snapshot,view.cutoff,datetime.fromisoformat(window_end.replace('Z','+00:00')),candidates,policy)


def test_label_snapshot_must_match_view_source_checksum_not_only_id(case):
    from pers.core.contracts import SnapshotManifest
    user,event,make,*_=case
    event()
    _,view,policy=make()
    config=yaml.safe_load(policy.read_text())
    source=Path(config['normalized_manifest'])
    publication=json.loads(source.read_text())
    publication['contract']['code_revision']='different-provenance-same-snapshot-id'
    alternate=source.with_name('alternate-manifest.json')
    alternate.write_text(json.dumps(publication))
    config['normalized_manifest']=str(alternate)
    policy.write_text(yaml.safe_dump(config))
    candidates=build_candidates(view,user)
    snapshot=SnapshotManifest.from_dict(publication['contract'])
    with pytest.raises(ValueError,match='provenance'):
        build_labels(snapshot,view.cutoff,datetime(2025,7,1,tzinfo=timezone.utc),candidates,policy)


def test_batch_candidates_match_single_user_results(case, monkeypatch):
    from pers.recommendation import candidates as module
    user,event,make,*_=case
    event(when='2024-12-01T00:00:00Z',ptype='CONTESTANT')
    _,view,_=make()
    users=[user,'u_empty']
    expected=[build_candidates(view,uid) for uid in users]
    availability_checks=0
    original=module.utc_datetime

    def count_availability(value, field):
        nonlocal availability_checks
        availability_checks += field == 'metadata availability'
        return original(value, field)

    monkeypatch.setattr(module,'utc_datetime',count_availability)
    actual=list(module.build_candidate_sets(view,users))
    assert actual==expected
    assert availability_checks==actual[0].counts['catalog']
    assert '10/A' not in actual[0].problem_ids
    assert '10/A' in actual[1].problem_ids


def test_development_batch_avoids_full_label_history_materialization(case,monkeypatch):
    from pers.evaluation import labels as module
    user,event,make,*_=case
    event(when='2024-12-01T00:00:00Z',ptype='CONTESTANT')
    event(2,problem='10/B')
    _,_,policy=make()
    original=module._rows
    def small_tables_only(db,path):
        if path.stem.startswith('submission_'):
            raise MemoryError('fixture label history exceeds Python memory budget')
        return original(db,path)
    monkeypatch.setattr(module,'_rows',small_tables_only)
    result=run_development(policy)
    output=Path(yaml.safe_load(policy.read_text())['output_root'])/result['run_id']
    assert json.loads((output/'labels'/(user+'.json')).read_text())['problem_ids']==['10/B']
    assert result['positive_pairs']==1 and result['research_gate']=='PENDING'
