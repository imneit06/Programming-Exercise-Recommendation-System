"""Synthetic provenance and temporal evidence; never real raw/Parquet data."""
import gzip
import json

import pytest
import yaml

from pers.core.contracts import utc_datetime
from pers.core.provenance import _digest
from pers.data.datasets import _json, _sha
from pers.experiments.analysis.label_evidence_audit import raw_identity, match_raw_payload, classify_outside, run_audit

CUTOFF=utc_datetime('2025-05-01T00:00:00Z','cutoff')
END=utc_datetime('2025-07-01T00:00:00Z','end')


@pytest.mark.parametrize('problem,extra,category',[
    ({'contestId':10,'index':'A'}, {}, 'raw_valid_key_normalized_missing'),
    ({'problemsetName':'other','index':'A'}, {}, 'named_problemset_without_contest_id'),
    ({'index':'A'}, {'contestId':10}, 'top_level_contest_id_hint_requires_review'),
    ({'index':'A'}, {}, 'raw_missing_contest_id'),
    ({'contestId':10}, {}, 'raw_missing_index'),
    ({}, {}, 'raw_missing_both_key_fields'),
])
def test_raw_identity_is_evidence_not_a_repair(problem,extra,category):
    result=raw_identity(dict(problem=problem,**extra))
    assert result['category']==category
    assert result['automatic_repair_applied'] is False
    if category=='raw_valid_key_normalized_missing':assert result['raw_problem_id']=='10/A'
    if category=='top_level_contest_id_hint_requires_review':assert result['raw_problem_id'] is None


def test_raw_matching_binds_content_hash_and_does_not_inspect_unrelated_test_payloads():
    sub=dict(id=1,creationTimeSeconds=int(CUTOFF.timestamp()),problem={'problemsetName':'other','index':'A'})
    key=(1,_sha(_json(sub).encode()))
    blob=gzip.compress(json.dumps(dict(status='OK',result=[sub,dict(id=999,creationTimeSeconds=int(END.timestamp()),secret='ignored')])).encode())
    result=match_raw_payload(blob,{key},END)
    assert set(result)=={key}
    assert result[key]['category']=='named_problemset_without_contest_id'
    with pytest.raises(ValueError,match='payload'):
        match_raw_payload(blob,{(1,'0'*64)},END)
    future=dict(sub,creationTimeSeconds=int(END.timestamp()))
    blob=gzip.compress(json.dumps(dict(status='OK',result=[future])).encode())
    with pytest.raises(ValueError,match='Validation end'):
        match_raw_payload(blob,{(1,_sha(_json(future).encode()))},END)


def test_missing_observation_query_matches_pinned_raw_and_boundaries(tmp_path):
    from types import SimpleNamespace
    import duckdb
    from pers.experiments.analysis.label_evidence_audit import _raw_missing
    sub=dict(id=1,creationTimeSeconds=int(CUTOFF.timestamp()),problem={'index':'A','problemsetName':'other','rating':1300})
    raw=tmp_path/'raw.gz';raw.write_bytes(gzip.compress(json.dumps(dict(status='OK',result=[sub])).encode()))
    with duckdb.connect() as db:
        db.execute('CREATE TABLE v(submission_id BIGINT,version_id VARCHAR,event_time TIMESTAMPTZ,observed_time TIMESTAMPTZ,payload_sha256 VARCHAR,problem_id VARCHAR,verdict VARCHAR,train_eligible_type BOOLEAN)')
        db.execute("INSERT INTO v VALUES (1,'v',?,?,?,NULL,'OK',true)",[CUTOFF.isoformat(),END.isoformat(),_sha(_json(sub).encode())])
        db.execute('CREATE TABLE o(user_id VARCHAR,version_id VARCHAR,source_reference VARCHAR,attribution_verified BOOLEAN)')
        db.execute("INSERT INTO o VALUES ('u','v',?,true)",[str(raw)])
        for name in ['v','o']:db.execute(f"COPY {name} TO '{(tmp_path/(name+'.parquet')).as_posix()}' (FORMAT PARQUET)")
    sources=SimpleNamespace(tables=dict(submission_versions=tmp_path/'v.parquet',submission_observations=tmp_path/'o.parquet'),inputs={raw:_digest(raw)})
    view=SimpleNamespace(observed_through=END)
    result=_raw_missing(sources,['u'],view,END,tmp_path)
    assert len(result)==1 and result[0]['category']=='named_problemset_without_contest_id'
    assert result[0]['event_time']==CUTOFF.isoformat()
    detailed = _raw_missing(sources, ['u'], view, END, tmp_path, include_training_evidence=True)[0]
    assert (detailed['raw_rating'], detailed['verdict'], detailed['train_eligible_type'],
            detailed['attribution_verified']) == (1300, 'OK', True, True)
    assert _raw_missing(sources,['other'],view,END,tmp_path)==[]
    sources.inputs={}
    with pytest.raises(ValueError,match='not pinned'):_raw_missing(sources,['u'],view,END,tmp_path)


def calendar(day,duration=7200):
    return dict(start_time=day+'T00:00:00Z',duration_seconds=duration)


@pytest.mark.parametrize('event,archive,cal,expected',[
    ('2025-04-01',False,None,'pre_cutoff_presence_evidence'),
    (None,True,None,'pre_cutoff_presence_evidence'),
    ('2025-04-01',False,calendar('2025-06-01'),'conflicting_time_evidence'),
    (None,False,calendar('2025-06-01'),'contest_starts_at_or_after_cutoff'),
    (None,False,calendar('2025-05-01'),'contest_starts_at_or_after_cutoff'),
    (None,False,calendar('2025-04-01'),'contest_ended_before_cutoff_only'),
    (None,False,calendar('2025-04-30',172800),'contest_spans_cutoff_or_not_ended'),
    (None,False,None,'insufficient_time_evidence'),
    ('2025-05-01',False,None,'insufficient_time_evidence'),
])
def test_outside_catalog_distinguishes_evidence_without_admitting_candidates(event,archive,cal,expected):
    when=utc_datetime(event+'T00:00:00Z','event') if event else None
    result=classify_outside(CUTOFF,when,archive,cal)
    assert result['category']==expected
    assert result['historical_availability_proven'] is False


@pytest.fixture
def case(case,request,tmp_path):
    """Optionally extend the shared synthetic source before its freeze is built."""
    if getattr(request,'param',False):
        _,add,_,_,raw,replace=case
        add(3,problem='20/A',when='2025-02-03T00:00:00Z')
        record=next(r for r in raw['requests'] if r['method']=='contest.list')
        existing=json.loads(gzip.decompress((tmp_path/'raw'/record['raw_path']).read_bytes()))['result']
        existing.append(dict(id=20,name='fixture later contest',
            startTimeSeconds=int(utc_datetime('2025-01-15T00:00:00Z','start').timestamp()),durationSeconds=7200))
        replace(record,existing)
    return case


@pytest.fixture
def config(validation_run,tmp_path):
    from pers.experiments.analysis.temporal_label_audit import run_audit as run_funnel
    def ref(path):return dict(path=str(path),sha256=_digest(path))
    common=dict(schema_version='0.1',run_id='fixture-funnel',output_root=str(tmp_path/'funnel'),
        run_config=ref(validation_run[0]),label_policy=ref(tmp_path/'p04.yaml'),expected_freeze_id='synthetic-freeze',expected_users=1)
    path=tmp_path/'funnel.yaml';path.write_text(yaml.safe_dump(common))
    manifest=run_funnel(path)
    common.update(run_id='fixture-evidence',output_root=str(tmp_path/'evidence'),funnel_manifest=ref(manifest))
    path=tmp_path/'evidence.yaml';path.write_text(yaml.safe_dump(common));return path,common


def test_runner_preserves_baseline_and_does_not_overwrite(config):
    path,_=config;manifest=run_audit(path)
    body=json.loads(manifest.read_text());summary=json.loads((manifest.parent/'summary.json').read_text())
    assert body['test_labels_loaded'] is False and body['status']=='complete'
    assert summary['frozen_label_parity'] is True and summary['funnel_parity'] is True
    assert summary['missing_identity']['observations']==0
    assert summary['outside_catalog']['pairs']==0
    with pytest.raises(ValueError,match='already exists'):run_audit(path)


def test_opt_in_replay_publishes_baseline_when_no_identities_need_repair(config):
    path, data = config
    path.write_text(yaml.safe_dump({**data, 'replay_acmsguru': True}))
    manifest = run_audit(path)
    summary = json.loads((manifest.parent/'summary.json').read_text())
    replay = summary['acmsguru_validation_replay']
    assert replay['baseline_labels'] == replay['replayed_labels'] == 1
    assert replay['added_labels'] == replay['newly_labelled_users'] == 0
    assert (manifest.parent/'replay_per_user.json').exists()


def test_contest_comparison_reports_same_counts_on_practice_only_fixture(config):
    path, data = config
    path.write_text(yaml.safe_dump({**data, 'replay_acmsguru': True, 'compare_contest': True}))
    manifest = run_audit(path)
    summary = json.loads((manifest.parent/'summary.json').read_text())
    result = summary['contest_practice_comparison']
    assert result['practice_labels'] == result['contest_practice_labels'] == 1
    assert result['practice_users'] == result['contest_practice_users'] == 1
    assert result['added_labels'] == result['newly_labelled_users'] == 0


@pytest.mark.parametrize('case',[True],indirect=True)
def test_runner_nonempty_outside_pairs_with_calendar(config,case):
    path,_=config;manifest=run_audit(path)
    summary=json.loads((manifest.parent/'summary.json').read_text())
    rows=json.loads((manifest.parent/'problem_evidence.json').read_text())
    assert summary['outside_catalog']['pairs']==1 and len(rows)==1
    assert rows[0]['problem_id']=='20/A'
    assert rows[0]['category']=='contest_starts_at_or_after_cutoff'
    assert rows[0]['historical_availability_proven'] is False


def test_window_guard_precedes_label_reader(config,tmp_path,monkeypatch):
    import pers.experiments.analysis.label_evidence_audit as module
    path,data=config;policy=tmp_path/'p04.yaml';body=yaml.safe_load(policy.read_text())
    body['window_end']='2025-09-01T00:00:00Z';policy.write_text(yaml.safe_dump(body))
    data['label_policy']['sha256']=_digest(policy);path.write_text(yaml.safe_dump(data))
    monkeypatch.setattr(module,'_label_reader',lambda *a:pytest.fail('Test rows opened'))
    with pytest.raises(ValueError,match='Validation only'):run_audit(path)


def test_funnel_tamper_stops_publication(config):
    path,data=config;manifest_path=data['funnel_manifest']['path']
    from pathlib import Path
    summary=Path(manifest_path).parent/'summary.json';summary.write_text('{}')
    with pytest.raises(ValueError,match='checksum'):run_audit(path)


def test_resealed_wrong_funnel_population_still_fails(config):
    from pathlib import Path
    path,data=config;manifest=Path(data['funnel_manifest']['path'])
    users=manifest.parent/'per_user.json';rows=json.loads(users.read_text())
    rows[0]['stages']['first_ac_practice']+=1
    users.write_text(json.dumps(rows))
    publication=json.loads(manifest.read_text());publication['outputs']['per_user.json']=_digest(users)
    manifest.write_text(json.dumps(publication));data['funnel_manifest']['sha256']=_digest(manifest)
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError,match='population differs'):run_audit(path)
