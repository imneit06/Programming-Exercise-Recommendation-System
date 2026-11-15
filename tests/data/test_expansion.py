"""Synthetic collection expansion; never accesses Codeforces or real data."""
import pytest

from pers.data.expansion import partition_population


def test_partition_is_disjoint_and_excludes_case_aliases():
    rows = [dict(handle=h, contestId=2000, ratingUpdateTimeSeconds=10) for h in ['A','a','B','C','D','E','F']]
    batches = partition_population(rows, ['a','b'], contest_id=2000, cutoff_seconds=20,
                                   additional_users=4, batch_size=2, seed=42)
    assert len(batches) == 2 and all(len(b) == 2 for b in batches)
    selected = [h.casefold() for batch in batches for h in batch]
    assert len(set(selected)) == 4 and not set(selected)&{'a','b'}
    assert batches == partition_population(list(reversed(rows)), ['a','b'], contest_id=2000,
        cutoff_seconds=20, additional_users=4, batch_size=2, seed=42)


def test_future_or_missing_sampling_time_cannot_select_users():
    rows = [dict(handle='future',contestId=2000,ratingUpdateTimeSeconds=20),dict(handle='unknown',contestId=2000)]
    with pytest.raises(ValueError, match='population'):
        partition_population(rows, [], contest_id=2000, cutoff_seconds=20, additional_users=1, batch_size=1, seed=42)


@pytest.mark.parametrize('additional,batch', [(4001,500),(4000,501),(4000,1),(0,500)])
def test_expansion_cannot_exceed_authorized_scope(additional,batch):
    with pytest.raises(ValueError):
        partition_population([], [], contest_id=2000, cutoff_seconds=20,
                             additional_users=additional,batch_size=batch,seed=42)


@pytest.fixture
def expansion_fixture(tmp_path):
    import gzip,json,hashlib,yaml
    from pathlib import Path
    raw=tmp_path/'source'
    (raw/'responses').mkdir(parents=True)
    def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    def store(name,method,params,result):
        body=json.dumps(dict(status='OK',result=result)).encode()
        path=raw/'responses'/name
        path.write_bytes(gzip.compress(body))
        return dict(method=method,params=params,outcome='ok',raw_path='responses/'+name,
                    sha256=digest(path),body_sha256=hashlib.sha256(body).hexdigest())
    population=[dict(handle=h,contestId=2000,ratingUpdateTimeSeconds=1700000000) for h in 'ABCDEF']
    records=[store('ratings.gz','contest.ratingChanges',{'contestId':2000},population),
             store('contests.gz','contest.list',{'gym':'false'},[dict(id=2000,startTimeSeconds=1700000000,durationSeconds=7200)])]
    source=raw/'manifest.json'
    source.write_text(json.dumps(dict(status='complete',raw_integrity_verified=True,requests=records,
        users={h:dict(status='complete') for h in 'AB'},sampling=dict(selected_handles=['A','B'],contest_id=2000))),encoding='utf-8')
    config=tmp_path/'configs/collection/expansion.yaml'
    config.parent.mkdir(parents=True)
    data=dict(schema_version='0.1',expansion_id='fixture-expansion',
        source_manifest=dict(path=str(source),sha256=digest(source)),source_contest_id=2000,
        train_cutoff='2025-05-01T00:00:00Z',expected_existing_users=2,additional_users=4,batch_size=2,seed=42,
        plan_root='data/collection-plans',raw_output_root='data/raw/fixture-expansion',
        collector=dict(page_size=4,overlap=1,min_interval_seconds=2.1,max_attempts=3,timeout_seconds=5,
            max_pages_per_scan=10,max_scans=3,max_requests=100,max_elapsed_seconds=1000))
    def save():
        data['source_manifest']['sha256']=digest(source)
        config.write_text(yaml.safe_dump(data),encoding='utf-8')
        return config
    save()
    return dict(config=config,data=data,save=save,source=source,store=store,root=tmp_path,digest=digest)


def test_offline_plan_verifies_raw_and_never_creates_collection(expansion_fixture):
    import json
    from pers.data.expansion import build_plan
    f=expansion_fixture
    p=build_plan(f['config'])
    plan=json.loads(p.read_text())
    assert plan['target_handle_count']==6 and plan['research_gate']=='REVIEW_REQUIRED'
    assert not (f['root']/f['data']['raw_output_root']).exists()
    assert len({h for b in plan['batches'] for h in b['handles']})==4
    with pytest.raises(ValueError,match='exists'):build_plan(f['config'])


def test_sampling_raw_corruption_is_rejected(expansion_fixture):
    from pers.data.expansion import build_plan
    f=expansion_fixture
    (f['source'].parent/'responses/ratings.gz').write_bytes(b'bad')
    with pytest.raises(ValueError,match='checksum'):build_plan(f['config'])


def test_plan_rejects_future_contest_even_with_valid_checksums(expansion_fixture):
    import json
    from pers.data.expansion import build_plan
    f=expansion_fixture
    manifest=json.loads(f['source'].read_text())
    manifest['requests'][1]=f['store']('contests.gz','contest.list',{'gym':'false'},
        [dict(id=2000,startTimeSeconds=1800000000,durationSeconds=7200)])
    f['source'].write_text(json.dumps(manifest),encoding='utf-8')
    f['save']()
    with pytest.raises(ValueError,match='cutoff'):build_plan(f['config'])


class Clock:
    def __init__(self):self.now=0.
    def monotonic(self):return self.now
    def sleep(self,seconds):self.now+=seconds


def api_handler(*,bad_handle=None,calls=None):
    import httpx
    def respond(request):
        method=request.url.path.rsplit('/',1)[-1]
        handle=request.url.params.get('handle')
        if calls is not None:calls.append((method,handle))
        if handle==bad_handle and bad_handle is not None:
            return httpx.Response(200,json=dict(status='FAILED',comment='handle not found'))
        if method=='problemset.problems':result={'problems':[]}
        elif method=='contest.list':result=[]
        elif method=='user.rating':result=[]
        else:
            assert method=='user.status'
            result=[dict(id=ord(handle),creationTimeSeconds=1700000000,verdict='OK',
                problem=dict(contestId=2000,index='A'),author=dict(participantType='PRACTICE',members=[dict(handle=handle)]))]
        return httpx.Response(200,json=dict(status='OK',result=result))
    return respond


def test_partial_user_does_not_block_others_and_explicit_resume_preserves_history(expansion_fixture):
    import json,httpx
    from pers.data.expansion import build_plan,collect_batch
    f=expansion_fixture
    plan_path=build_plan(f['config'])
    handles=json.loads(plan_path.read_text())['batches'][0]['handles']
    clock=Clock();calls=[]
    result=collect_batch(f['config'],1,client=httpx.Client(transport=httpx.MockTransport(api_handler(bad_handle=handles[0],calls=calls))),
                         monotonic=clock.monotonic,sleep=clock.sleep)
    manifest=json.loads(result.manifest_path.read_text())
    assert result.status=='partial'
    assert manifest['users'][handles[0]]['status']=='partial' and manifest['users'][handles[1]]['status']=='complete'
    old_hash=f['digest'](result.manifest_path)
    checkpoint=result.manifest_path.parent/'checkpoint.json'
    elapsed=json.loads(checkpoint.read_text())['expansion_elapsed_seconds']
    with pytest.raises(ValueError,match='resume'):collect_batch(f['config'],1)
    resumed=collect_batch(f['config'],1,resume=True,
        client=httpx.Client(transport=httpx.MockTransport(api_handler())),monotonic=clock.monotonic,sleep=clock.sleep)
    assert resumed.status=='complete' and f['digest'](result.manifest_path)==old_hash
    assert json.loads(checkpoint.read_text())['expansion_elapsed_seconds']>elapsed
    with pytest.raises(ValueError,match='immutable'):collect_batch(f['config'],1,resume=True)


@pytest.mark.parametrize('budget', ['requests','elapsed'])
def test_resume_cannot_renew_batch_budget(expansion_fixture,budget):
    import httpx,json
    from pers.data.expansion import build_plan,collect_batch,BudgetExceeded
    f=expansion_fixture
    f['data']['collector']['max_requests' if budget=='requests' else 'max_elapsed_seconds']=3 if budget=='requests' else 12
    f['save']();build_plan(f['config'])
    clock=Clock();calls=[]
    client=lambda:httpx.Client(transport=httpx.MockTransport(api_handler(calls=calls)))
    result=collect_batch(f['config'],1,client=client(),monotonic=clock.monotonic,sleep=clock.sleep)
    assert result.status=='partial'
    count=len(calls)
    with pytest.raises(BudgetExceeded):
        collect_batch(f['config'],1,resume=True,client=client(),monotonic=clock.monotonic,sleep=clock.sleep)
    assert len(calls)==count
    assert not (f['root']/'data/raw/.codeforces-expansion-network.lock').exists()


def test_five_hundred_limit_is_separate_from_legacy(expansion_fixture):
    from pers.data.expansion import ExpansionBatchConfig
    from pers.data.ingestion import PilotConfig
    f=expansion_fixture
    values=dict(run_id='fixture',output_root=f['root']/'raw',seed=42,sample_size=500,
                sampling_contest_id=2000,**f['data']['collector'])
    with pytest.raises(ValueError):PilotConfig(**values)
    config=ExpansionBatchConfig(**values,plan_path=f['root']/'plan.json',plan_sha256='0'*64,batch_index=1)
    assert config.sample_size==500 and config.to_dict()['sample_size']==500


def test_changed_config_and_parallel_collector_stop_before_network(expansion_fixture):
    import httpx
    from pers.data.expansion import build_plan,collect_batch
    f=expansion_fixture
    build_plan(f['config'])
    calls=[]
    lock=f['root']/'data/raw/.codeforces-expansion-network.lock'
    lock.parent.mkdir(parents=True)
    lock.write_text('another writer',encoding='utf-8')
    with pytest.raises(ValueError,match='network lock'):
        collect_batch(f['config'],1,client=httpx.Client(transport=httpx.MockTransport(api_handler(calls=calls))))
    assert calls==[] and lock.read_text()=='another writer'
    f['data']['collector']['max_requests']=99
    f['save']()
    with pytest.raises(ValueError,match='changed'):
        collect_batch(f['config'],1,client=httpx.Client(transport=httpx.MockTransport(api_handler(calls=calls))))
    assert calls==[]


def test_checkpoint_created_just_before_lock_still_requires_resume(expansion_fixture,monkeypatch):
    from pathlib import Path
    from pers.data.expansion import build_plan,collect_batch
    f=expansion_fixture
    build_plan(f['config'])
    checkpoint=f['root']/'data/raw/fixture-expansion/fixture-expansion-b01/checkpoint.json'
    original=Path.open
    def raced_open(self,mode='r',*args,**kwargs):
        if self.name=='.codeforces-expansion-network.lock' and mode=='x':
            checkpoint.parent.mkdir(parents=True,exist_ok=True)
            checkpoint.write_text('{}',encoding='utf-8')
        return original(self,mode,*args,**kwargs)
    monkeypatch.setattr(Path,'open',raced_open)
    with pytest.raises(ValueError,match='resume'):collect_batch(f['config'],1)
    assert not (f['root']/'data/raw/.codeforces-expansion-network.lock').exists()


def test_expansion_publication_reports_cumulative_budget(expansion_fixture):
    import json,httpx
    from pers.data.expansion import build_plan,collect_batch
    f=expansion_fixture
    build_plan(f['config'])
    clock=Clock()
    result=collect_batch(f['config'],1,client=httpx.Client(transport=httpx.MockTransport(api_handler())),
                         monotonic=clock.monotonic,sleep=clock.sleep)
    manifest=json.loads(result.manifest_path.read_text())
    assert manifest['elapsed_seconds_cumulative'] >= manifest['elapsed_seconds_this_invocation']
    assert any('cumulative' in text for text in manifest['limitations'])
    assert not any('max_elapsed_seconds is per invocation' in text for text in manifest['limitations'])


def test_completed_expansion_batch_can_be_normalized(expansion_fixture, inputs):
    """Collector output feeds the existing normalizer without rewriting raw."""
    import json
    import httpx
    import yaml
    import duckdb
    from pers.data.expansion import build_plan, collect_batch
    from pers.data.datasets import prepare

    f = expansion_fixture
    build_plan(f['config'])
    clock = Clock()
    collected = collect_batch(
        f['config'], 1,
        client=httpx.Client(transport=httpx.MockTransport(api_handler())),
        monotonic=clock.monotonic, sleep=clock.sleep,
    )
    original = f['digest'](collected.manifest_path)
    config, _, _ = inputs
    config.update(raw_manifest=str(collected.manifest_path), snapshot_id='expansion-normalized-fixture')
    policy = f['root'] / 'configs' / 'normalization.yaml'
    policy.write_text(yaml.safe_dump(config), encoding='utf-8')
    result = prepare(policy)
    output = f['root'] / 'processed' / result.snapshot_id
    report = json.loads((output / 'manifest.json').read_text(encoding='utf-8'))
    assert report['status'] == 'complete'
    assert report['artifact_kind'] == 'normalized_observations_not_as_of'
    with duckdb.connect() as db:
        users = db.execute('SELECT count(DISTINCT user_id) FROM read_parquet(?)',
            [str(output / 'user_aliases.parquet')]).fetchone()[0]
    assert users == 2
    assert f['digest'](collected.manifest_path) == original
