"""Synthetic multi-source merge/audit. Never processes real research data."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import shutil

import duckdb
import pytest
import yaml


def test_merged_reader_keeps_every_raw_parent_and_boundary(merge_fixture):
    from pers.data.merge import run_merge
    from pers.data.sources import read_normalized_sources
    from pers.data.datasets import _user
    f=merge_fixture
    run_merge(f['config'])
    result=read_normalized_sources(f['output']/'manifest.json',root=f['config'].parent,
        observed_through='2026-01-01T12:00:00Z')
    assert len(result.source_manifests)==2
    assert set(result.complete)=={_user('Alice'),_user('Bob')}
    assert all(result.complete.values())
    assert all(t.isoformat()=='2026-01-01T00:00:00+00:00' for t in result.observed_until.values())
    assert len(result.raw_manifests)==2
    assert all(p in result.inputs for p in result.source_manifests+result.raw_manifests)
    with pytest.raises(ValueError,match='observed collection boundary'):
        result.require_complete_history_at_boundary('2026-01-01T12:00:00Z')
    result.verify_unchanged()


@pytest.mark.parametrize('failure',['missing_parent','changed_parent','changed_raw','changed_response','changed_archive','changed_output','dropped_parent','duplicate_parent','changed_audit'])
def test_merged_reader_rejects_broken_provenance(merge_fixture,failure):
    from pers.data.merge import run_merge
    from pers.data.sources import read_normalized_sources
    f=merge_fixture
    run_merge(f['config'])
    path=f['output']/'manifest.json'
    body=json.loads(path.read_text())
    parent=f['sources'][-1]
    if failure=='missing_parent':parent.unlink()
    elif failure=='changed_parent':parent.write_text(parent.read_text()+' ')
    elif failure=='changed_raw':
        raw=json.loads(parent.read_text())['raw_sources'][0]['path']
        raw=f['config'].parent/raw
        raw.write_text(raw.read_text()+' ')
    elif failure in {'changed_response','changed_archive'}:
        refs=json.loads(parent.read_text())['raw_sources']
        ref=refs[1] if failure=='changed_response' else refs[-1]
        raw=f['config'].parent/ref['path']
        raw.write_bytes(b'changed')
    elif failure=='changed_output':(f['output']/'submission_observations.parquet').write_bytes(b'changed')
    elif failure=='dropped_parent':
        body['source_snapshots'].pop();path.write_text(json.dumps(body))
    elif failure=='duplicate_parent':
        body['source_snapshots'].append(body['source_snapshots'][0]);path.write_text(json.dumps(body))
    else:(f['audit']/'summary.json').write_text('{}')
    with pytest.raises((ValueError,FileNotFoundError)):
        read_normalized_sources(path,root=f['config'].parent,observed_through='2026-01-03T00:00:00Z')


@pytest.mark.parametrize('failure',['partial','duplicate_ids','unknown_request','none'])
def test_single_reader_preserves_coverage_and_rejects_incomplete_history(inputs,tmp_path,failure):
    from pers.data.datasets import prepare, _user
    from pers.data.sources import read_normalized_sources
    config,raw,save=inputs
    prepare(save())
    path=Path(config['output_root'])/config['snapshot_id']/'manifest.json'
    body=json.loads(path.read_text())
    raw_path=Path(config['raw_manifest'])
    if failure=='partial':raw['users']['Alice']['status']='partial'
    elif failure=='duplicate_ids':raw['users']['Alice']['observed_ids']=[1,1]
    elif failure=='unknown_request':raw['requests'][0]['params']['handle']='Unknown'
    raw_path.write_text(json.dumps(raw))
    body['raw_sources'][0]['sha256']=digest(raw_path)
    path.write_text(json.dumps(body))
    if failure!='none':
        with pytest.raises(ValueError):
            read_normalized_sources(path,root=tmp_path,observed_through='2026-01-03T00:00:00Z')
    else:
        result=read_normalized_sources(path,root=tmp_path,observed_through='2025-01-01T00:00:00Z')
        assert result.complete=={_user('Alice'):True}
        assert result.observed_until=={}
        response=tmp_path/body['raw_sources'][1]['path']
        assert response in result.inputs
        response.write_bytes(b'changed')
        with pytest.raises(ValueError,match='changed'):result.verify_unchanged()
        raw_path.write_text(raw_path.read_text()+' ')
        with pytest.raises(ValueError,match='changed'):result.verify_unchanged()


def test_reader_covers_all_nine_sources(merge_fixture,tmp_path):
    from pers.data.datasets import prepare
    from pers.data.merge import run_merge
    from pers.data.sources import read_normalized_sources
    f=merge_fixture
    template=yaml.safe_load((tmp_path/'normalization-b.yaml').read_text())
    for index in range(2,9):
        handle=f'FixtureUser{index}'
        directory=tmp_path/f'raw-{index}'
        shutil.copytree(tmp_path/'raw-b',directory)
        raw=json.loads((directory/'manifest.json').read_text())
        raw.update(manifest_id=f'raw-{index}',run_id=f'run-{index}',
            users={handle:dict(status='complete',observed_ids=[index+1])})
        for record in raw['requests']:
            if record['method']!='user.status':continue
            record['params']['handle']=handle
            response=directory/record['raw_path']
            payload=json.loads(gzip.decompress(response.read_bytes()))
            for row in payload['result']:
                row['id']=index+1
                row['author']['members']=[dict(handle=handle)]
            body=json.dumps(payload).encode()
            response.write_bytes(gzip.compress(body))
            record.update(sha256=digest(response),body_sha256=hashlib.sha256(body).hexdigest())
        (directory/'manifest.json').write_text(json.dumps(raw))
        config=dict(template,raw_manifest=str(directory/'manifest.json'),snapshot_id=f'source-{index}')
        policy=tmp_path/f'normalization-{index}.yaml'
        policy.write_text(yaml.safe_dump(config))
        prepare(policy)
        parent=Path(config['output_root'])/config['snapshot_id']/'manifest.json'
        f['recipe']['sources'].append(dict(name=f'source-{index}',
            manifest=dict(path=str(parent),sha256=digest(parent)),expected_users=1))
    f['recipe']['expected_users']=9
    run_merge(f['save']())
    result=read_normalized_sources(f['output']/'manifest.json',root=tmp_path,
        observed_through='2026-01-03T00:00:00Z')
    assert len(result.source_manifests)==len(result.raw_manifests)==9
    assert len(result.complete)==len(result.observed_until)==9


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def merge_fixture(inputs,tmp_path):
    from pers.data.datasets import prepare
    config,raw,save=inputs
    config.update(snapshot_id='source-a',reference_cutoff='2025-07-01T00:00:00Z')
    prepare(save())
    second=copy.deepcopy(config)
    second.update(snapshot_id='source-b')
    raw_dir=tmp_path/'raw-b'
    shutil.copytree(Path(config['raw_manifest']).parent,raw_dir)
    raw_b=copy.deepcopy(raw)
    raw_b.update(manifest_id='raw-b',run_id='source-b',users={'Bob':dict(status='complete',observed_ids=[2])})
    for record in raw_b['requests']:
        if record['method']=='user.status':
            record['params']['handle']='Bob'
            path=raw_dir/record['raw_path']
            payload=json.loads(gzip.decompress(path.read_bytes()))
            for row in payload['result']:
                row['id']=2
                row['author']['members']=[dict(handle='Bob')]
            body=json.dumps(payload).encode()
            path.write_bytes(gzip.compress(body))
            record.update(sha256=digest(path),body_sha256=hashlib.sha256(body).hexdigest())
    (raw_dir/'manifest.json').write_text(json.dumps(raw_b))
    second['raw_manifest']=str(raw_dir/'manifest.json')
    policy=tmp_path/'normalization-b.yaml'
    policy.write_text(yaml.safe_dump(second))
    prepare(policy)
    snapshots=[Path(config['output_root'])/name/'manifest.json' for name in ('source-a','source-b')]
    recipe=dict(schema_version='0.1',merge_id='fixture-merge',snapshot_id='merged-fixture',
        output_root='merged',audit_root='audit',expected_users=2,reference_cutoff='2025-05-01T00:00:00Z',
        sources=[dict(name=f'source-{i}',manifest=dict(path=str(p),sha256=digest(p)),expected_users=1) for i,p in enumerate(snapshots)])
    path=tmp_path/'merge.yaml'
    def save_merge():path.write_text(yaml.safe_dump(recipe));return path
    save_merge()
    def repin(index):
        manifest=snapshots[index]
        body=json.loads(manifest.read_text())
        for name in body['outputs']:body['outputs'][name]=digest(manifest.parent/name)
        manifest.write_text(json.dumps(body))
        recipe['sources'][index]['manifest']['sha256']=digest(manifest)
        save_merge()
    def update(index,table,sql):
        path=snapshots[index].parent/(table+'.parquet')
        temporary=path.with_suffix('.new.parquet')
        with duckdb.connect() as db:
            db.execute('CREATE TABLE t AS SELECT * FROM read_parquet(?)',[str(path)])
            db.execute(sql)
            db.table('t').write_parquet(str(temporary))
        temporary.replace(path)
        repin(index)
    return dict(config=path,recipe=recipe,save=save_merge,sources=snapshots,repin=repin,update=update,
        output=tmp_path/'merged'/'merged-fixture',audit=tmp_path/'audit'/'fixture-merge')


def test_merge_preserves_versions_observations_and_deduplicates_only_exact_rows(merge_fixture):
    from pers.data.merge import run_merge
    f=merge_fixture
    before={p:digest(p) for p in f['sources']}
    publication=run_merge(f['config'])
    audit=json.loads(publication.read_text())
    summary=json.loads((f['audit']/'summary.json').read_text())
    merged=json.loads((f['output']/'manifest.json').read_text())
    assert audit['merge_status']=='staged'
    assert audit['execution']['threads']==1
    assert audit['execution']['union_strategy']=='disk_hash_partition_then_exact_distinct'
    assert merged['artifact_kind']=='merged_normalized_observations_not_as_of'
    assert merged['research_gate']=='PENDING'
    assert summary['users']==2 and summary['unique_submission_ids']==2
    assert summary['verdict_changed_submission_ids']==2
    assert summary['table_counts']['submission_versions']==4
    assert summary['table_counts']['submission_observations']==4
    assert summary['exact_duplicates_removed']['problem_versions']==1
    assert len(merged['source_snapshots'])==2
    assert audit['staged_manifest']['sha256']==digest(f['output']/'manifest.json')
    assert all(digest(p)==h for p,h in before.items())
    assert 'Gate' in (f['audit']/'report.md').read_text(encoding='utf-8')
    with pytest.raises(ValueError,match='exists'):run_merge(f['config'])


def test_merge_refuses_to_recreate_relocated_snapshot(merge_fixture, tmp_path):
    from pers.data.merge import run_merge

    fixture = merge_fixture
    fixture['recipe']['output_root'] = 'data/processed'
    policy = fixture['save']()
    source = 'data/processed/merged-fixture'
    target = 'data/processed/cf5000/merged-fixture'
    (tmp_path / target).mkdir(parents=True)
    registry = tmp_path / 'configs' / 'artifact-relocations.json'
    registry.parent.mkdir()
    registry.write_text(json.dumps(dict(schema_version='0.1', aliases=[dict(source=source, target=target)])))

    with pytest.raises(ValueError, match='merge/audit output already exists'):
        run_merge(policy)
    assert not (tmp_path / source).exists()


@pytest.mark.parametrize('failure',['manifest_hash','parquet_hash','raw_hash','policy','duplicate_source'])
def test_invalid_sources_fail_before_publication(merge_fixture,failure):
    from pers.data.merge import run_merge
    f=merge_fixture
    if failure=='manifest_hash':f['recipe']['sources'][0]['manifest']['sha256']='0'*64
    elif failure=='parquet_hash':
        (f['sources'][0].parent/'submission_versions.parquet').write_bytes(b'corrupted')
    elif failure=='raw_hash':
        source=json.loads(f['sources'][0].read_text())
        (f['config'].parent/Path(source['raw_sources'][0]['path'])).write_text('{}')
    elif failure=='policy':
        body=json.loads(f['sources'][0].read_text());body['policy']['policy_id']='different'
        f['sources'][0].write_text(json.dumps(body));f['repin'](0)
    else:f['recipe']['sources'][1]=copy.deepcopy(f['recipe']['sources'][0])
    f['save']()
    with pytest.raises(ValueError):run_merge(f['config'])
    assert not (f['output']/'manifest.json').exists()
    assert not (f['audit']/'manifest.json').exists()


@pytest.mark.parametrize('failure',['case_alias','broken_observation','version_collision','submission_identity','shared_individual'])
def test_semantic_conflicts_block_merge_but_publish_audit(merge_fixture,failure):
    from pers.data.merge import run_merge
    f=merge_fixture
    if failure=='case_alias':
        from pers.data.datasets import _user
        f['update'](1,'user_aliases',f"UPDATE t SET handle='alice',user_id='{_user('alice')}'")
    elif failure=='broken_observation':
        f['update'](1,'submission_observations',"UPDATE t SET version_id='missing'")
    elif failure=='version_collision':
        with duckdb.connect() as db:
            version=db.execute('SELECT version_id FROM read_parquet(?) ORDER BY observed_time LIMIT 1',
                [str(f['sources'][0].parent/'submission_versions.parquet')]).fetchone()[0]
        f['update'](1,'submission_versions',f"UPDATE t SET version_id='{version}'")
    elif failure=='submission_identity':
        f['update'](1,'submission_versions',"UPDATE t SET problem_id='20/Z' WHERE verdict='OK'")
    else:
        f['update'](1,'submission_versions','UPDATE t SET submission_id=1')
        f['update'](1,'submission_observations','UPDATE t SET submission_id=1')
    path=run_merge(f['config'])
    assert json.loads(path.read_text())['merge_status']=='blocked'
    assert json.loads((f['audit']/'summary.json').read_text())['blockers']
    assert not (f['output']/'manifest.json').exists()


def test_shared_team_submission_is_preserved_and_not_an_individual_identity_conflict(merge_fixture):
    from pers.data.merge import run_merge
    f=merge_fixture
    for i in range(2):
        f['update'](i,'submission_versions','UPDATE t SET submission_id=1,is_team=true,team_id=42')
        f['update'](i,'submission_observations','UPDATE t SET submission_id=1')
    # This fixture now represents the same collected team submission in both histories.
    manifest=f['sources'][1]
    body=json.loads(manifest.read_text())
    raw=f['config'].parent/Path(body['raw_sources'][0]['path'])
    collected=json.loads(raw.read_text())
    collected['users']['Bob']['observed_ids']=[1]
    raw.write_text(json.dumps(collected))
    body['raw_sources'][0]['sha256']=digest(raw)
    manifest.write_text(json.dumps(body))
    f['repin'](1)
    path=run_merge(f['config'])
    assert json.loads(path.read_text())['merge_status']=='staged'
    summary=json.loads((f['audit']/'summary.json').read_text())
    assert summary['cross_source_shared_submission_ids']==1
    assert summary['unique_submission_ids']==1


def test_missing_problem_identity_is_retained_and_audited_at_reference_cutoff(merge_fixture):
    from pers.data.merge import run_merge
    f=merge_fixture
    f['update'](1,'submission_versions',"UPDATE t SET problem_id=NULL,missing_fields='[\"problem_id\"]'")
    run_merge(f['config'])
    summary=json.loads((f['audit']/'summary.json').read_text())
    assert summary['unknown_problem_users_before_reference']==1
    assert summary['table_counts']['submission_versions']==4


@pytest.mark.parametrize('metadata_variant',['unchanged','provenance_only','conflicting_rating','missing_id'])
def test_merged_temporal_and_dual_labels_keep_future_out_of_candidates(merge_fixture,metadata_variant):
    from pers.data.merge import run_merge
    from pers.data.temporal import prepare_as_of
    from pers.evaluation.validation_preparation import prepare_validation
    from pers.data.datasets import _user
    f=merge_fixture
    for i,verdict in enumerate(['OK','WRONG_ANSWER']):
        f['update'](i,'submission_versions',f"UPDATE t SET event_time=TIMESTAMPTZ '2025-06-01T00:00:00Z',verdict='{verdict}'")
    if metadata_variant=='provenance_only':
        f['update'](1,'problem_versions',"UPDATE t SET source_reference='fixture-alternate-provenance' WHERE source_kind='wayback'")
    elif metadata_variant=='conflicting_rating':
        f['update'](1,'problem_versions',"UPDATE t SET rating=2500 WHERE source_kind='wayback'")
    elif metadata_variant=='missing_id':
        f['update'](1,'problem_versions',"UPDATE t SET problem_id=NULL WHERE source_kind='wayback'")
    run_merge(f['config'])
    config=f['config'].parent/'asof.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        normalized_manifest=str(f['output']/'manifest.json'),output_root=str(f['config'].parent/'asof'),
        view_id='merged-train',cutoff='2025-05-01T00:00:00Z',observed_through='2026-01-03T00:00:00Z')))
    if metadata_variant in {'conflicting_rating','missing_id'}:
        message='conflicting historical metadata' if metadata_variant=='conflicting_rating' else 'missing historical problem ID'
        with pytest.raises(ValueError,match=message):prepare_as_of(config)
        assert not (f['config'].parent/'asof'/'merged-train'/'manifest.json').exists()
        return
    view,audit=prepare_as_of(config)
    if metadata_variant=='provenance_only':
        assert json.loads(audit.report_path.read_text())['metadata']['collapsed_equivalent_historical_rows']==1
    with duckdb.connect() as db:
        assert db.execute('SELECT count(*) FROM read_parquet(?)',[str(view.views['events'])]).fetchone()[0]==0
        refs=db.execute('SELECT source_reference FROM read_parquet(?)',[str(view.views['problems'])]).fetchall()
        assert len(refs)==1
        if metadata_variant=='provenance_only':
            expected=db.execute("SELECT min(source_reference) FROM read_parquet(?) WHERE source_kind='wayback'",
                [str(f['output']/'problem_versions.parquet')]).fetchone()[0]
            assert refs[0][0]==expected
    view_path=view.views['events'].parent/'manifest.json'
    publication=json.loads(view_path.read_text())
    assert all(str(p.relative_to(f['config'].parent)).replace('\\','/') in publication['inputs'] for p in f['sources'])
    policy=f['config'].parent/'validation.yaml'
    policy.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        as_of_manifest=str(view_path),normalized_manifest=str(f['output']/'manifest.json'),
        window_end='2025-07-01T00:00:00Z',output_root=str(f['config'].parent/'validation'),run_id='dual-fixture')))
    summary=prepare_validation(policy)
    assert summary['users']==2
    assert summary['solved']['positive_pairs']==1 and summary['solved']['users_with_labels']==1
    assert summary['attempted']['positive_pairs']==2 and summary['attempted']['users_with_labels']==2
    assert summary['train']['rated_individual_ac_pairs']==0
    out=f['config'].parent/'validation'/'dual-fixture'
    for user in ['Alice','Bob']:
        candidate=json.loads(gzip.decompress((out/'candidates'/(_user(user)+'.json.gz')).read_bytes()))
        assert candidate['problem_ids']==['10/A']
    manifest=json.loads((out/'manifest.json').read_text())
    assert manifest['test_labels_loaded'] is False and manifest['research_gate']=='PENDING'
    assert len(manifest['raw_manifests'])==2
    with pytest.raises(FileExistsError):prepare_validation(policy)


def test_merged_temporal_rejects_raw_mutation_before_publication(merge_fixture,monkeypatch):
    from pers.data.merge import run_merge
    from pers.data import temporal
    f=merge_fixture
    run_merge(f['config'])
    config=f['config'].parent/'asof.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        normalized_manifest=str(f['output']/'manifest.json'),output_root=str(f['config'].parent/'asof'),
        view_id='mutation',cutoff='2025-05-01T00:00:00Z',observed_through='2026-01-03T00:00:00Z')))
    original=temporal._event_groups
    def mutate(*args):
        yield from original(*args)
        body=json.loads(f['sources'][-1].read_text())
        file=f['config'].parent/body['raw_sources'][1]['path']
        file.write_bytes(b'changed')
    monkeypatch.setattr(temporal,'_event_groups',mutate)
    with pytest.raises(ValueError,match='changed'):temporal.prepare_as_of(config)
    assert not (f['config'].parent/'asof'/'mutation'/'manifest.json').exists()


def test_same_time_calendar_conflicts_still_fail():
    from pers.data.temporal import _choose_calendar
    from pers.core.contracts import utc_datetime
    cutoff=utc_datetime('2025-05-01T00:00:00Z','cutoff')
    a=dict(contest_id=1,observed_time='2026-01-01T00:00:00Z',
        start_time='2024-01-01T00:00:00Z',duration_seconds=7200,source_reference='a')
    b=dict(a,source_reference='b')
    row,known=_choose_calendar([b,a],cutoff)
    assert row['source_reference']=='a' and not known
    with pytest.raises(ValueError,match='ambiguous calendar'):
        _choose_calendar([a,dict(b,duration_seconds=3600)],cutoff)


def test_preparation_rejects_config_mutation_during_initial_load(case,monkeypatch):
    from pers.evaluation import validation_preparation as module
    _,_,make,_,_,_=case
    _,_,policy=make()
    original=module.load_as_of
    def mutate(*args,**kwargs):
        view=original(*args,**kwargs)
        policy.write_text(policy.read_text()+'\n')
        return view
    monkeypatch.setattr(module,'load_as_of',mutate)
    with pytest.raises(ValueError,match='changed during initial load'):module.prepare_validation(policy)
    config=yaml.safe_load(policy.read_text())
    assert not (Path(config['output_root'])/config['run_id']/'manifest.json').exists()


def test_temporal_rejects_manifest_change_between_initial_and_verified_read(merge_fixture,monkeypatch):
    from pers.data.merge import run_merge
    from pers.data import temporal
    f=merge_fixture
    run_merge(f['config'])
    config=f['config'].parent/'asof.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        normalized_manifest=str(f['output']/'manifest.json'),output_root=str(f['config'].parent/'asof'),
        view_id='race',cutoff='2025-05-01T00:00:00Z',observed_through='2026-01-03T00:00:00Z')))
    original=temporal.read_normalized_sources
    def change(path,**kwargs):
        body=json.loads(path.read_text());body['limitations'].append('synthetic concurrent edit')
        path.write_text(json.dumps(body))
        audit_path=f['audit']/'manifest.json'
        audit=json.loads(audit_path.read_text())
        audit['staged_manifest']['sha256']=digest(path)
        audit_path.write_text(json.dumps(audit))
        return original(path,**kwargs)
    monkeypatch.setattr(temporal,'read_normalized_sources',change)
    with pytest.raises(ValueError,match='changed during temporal initial load'):temporal.prepare_as_of(config)
    assert not (f['config'].parent/'asof'/'race'/'manifest.json').exists()


def test_wrong_manifest_pin_stops_before_union(merge_fixture,monkeypatch):
    from pers.data import merge
    f=merge_fixture
    f['recipe']['sources'][0]['manifest']['sha256']='0'*64
    f['save']()
    monkeypatch.setattr(merge,'_union',lambda *args:pytest.fail('bad manifest reached real union'))
    with pytest.raises(ValueError):merge.run_merge(f['config'])


def test_audit_publication_failure_never_publishes_staged_manifest(merge_fixture,monkeypatch):
    from pers.data import merge
    f=merge_fixture
    original=merge.write
    def fail_audit_manifest(path,data):
        if path==f['audit']/'manifest.json':raise OSError('fixture failed audit publication')
        return original(path,data)
    monkeypatch.setattr(merge,'write',fail_audit_manifest)
    with pytest.raises(OSError):merge.run_merge(f['config'])
    assert not (f['output']/'manifest.json').exists()


def test_outputs_cannot_be_created_inside_published_source(merge_fixture):
    from pers.data.merge import run_merge
    f=merge_fixture
    f['recipe']['audit_root']=str(f['sources'][0].parent)
    f['save']()
    with pytest.raises(ValueError):run_merge(f['config'])
    assert not (f['sources'][0].parent/'fixture-merge').exists()


@pytest.mark.parametrize('failure',['swapped_user','missing_history'])
def test_each_source_user_submission_membership_must_match_raw(merge_fixture,failure):
    from pers.data.merge import run_merge
    from pers.data.datasets import _user
    f=merge_fixture
    sql=f"UPDATE t SET user_id='{_user('Alice')}'" if failure=='swapped_user' else 'DELETE FROM t'
    f['update'](1,'submission_observations',sql)
    path=run_merge(f['config'])
    assert json.loads(path.read_text())['merge_status']=='blocked'
    assert not (f['output']/'manifest.json').exists()


@pytest.mark.parametrize('partial',['collection','user'])
def test_raw_completeness_is_required_even_with_valid_checksums(merge_fixture,partial):
    from pers.data.merge import run_merge
    f=merge_fixture
    path=f['sources'][0]
    body=json.loads(path.read_text())
    raw_path=f['config'].parent/Path(body['raw_sources'][0]['path'])
    raw=json.loads(raw_path.read_text())
    if partial=='collection':raw['status']='partial'
    else:raw['users']['Alice']['status']='partial'
    raw_path.write_text(json.dumps(raw))
    body['raw_sources'][0]['sha256']=digest(raw_path)
    path.write_text(json.dumps(body))
    f['repin'](0)
    with pytest.raises(ValueError,match='complete raw cohort'):run_merge(f['config'])
    assert not (f['output']/'manifest.json').exists()


def test_partitioned_exact_union_handles_wide_list_rows_under_small_memory(tmp_path):
    from pers.data.merge import _exact_union_table
    source=tmp_path/'synthetic-wide.parquet'
    with duckdb.connect() as db:
        db.sql("SELECT i AS id, repeat(sha256(i::VARCHAR),8) AS payload, "
            "[sha256(i::VARCHAR),sha256((i+1)::VARCHAR)] AS member_ids "
            "FROM range(120000) t(i)").write_parquet(str(source),row_group_size=2048)
    with duckdb.connect(str(tmp_path/'bounded.duckdb')) as db:
        db.execute("SET memory_limit='64MB'")
        db.execute('SET threads=1')
        db.execute('SET preserve_insertion_order=false')
        db.execute('SET temp_directory=?',[str(tmp_path/'spill')])
        _exact_union_table(db,'fixture_rows',[str(source),str(source)],tmp_path)
        assert db.sql('SELECT count(*) FROM fixture_rows').fetchone()[0]==120000
        assert db.sql('SELECT count(*) FROM fixture_rows WHERE payload IS NULL OR length(payload)<>512 OR len(member_ids)<>2').fetchone()[0]==0


def test_partitioned_union_keeps_full_row_equality_nulls_and_hash_collisions(tmp_path):
    from pers.data.merge import _exact_union_table
    source=tmp_path/'nested.parquet'
    with duckdb.connect() as db:
        db.sql("SELECT * FROM (VALUES (1,NULL::VARCHAR,['a','b']), (1,NULL::VARCHAR,['a','b']), "
            "(1,'different',['a','b']), (1,NULL::VARCHAR,['b','a']), (2,'x',NULL::VARCHAR[])) t(id,payload,member_ids)").write_parquet(str(source))
        expected=db.sql('SELECT DISTINCT * FROM read_parquet(?)',params=[str(source)]).fetchall()
        # One bucket forces hash partition collisions; actual dedup must still compare full rows.
        _exact_union_table(db,'fixture_rows',[str(source),str(source)],tmp_path,buckets=1)
        actual=db.sql('SELECT * FROM fixture_rows').fetchall()
        assert sorted(map(repr,actual))==sorted(map(repr,expected))
