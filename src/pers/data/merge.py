"""Audit and union immutable normalized snapshots into multi-source staging.

Exact rows only are deduplicated. Never resolves aliases, selects verdicts,
creates labels, grants G2 or mutates source snapshots.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from uuid import uuid4

import duckdb
import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, relocation_config, resolve_output
from pers.data.datasets import SCHEMAS, _exact_keys, _path, _user
from pers.core.provenance import _digest
from pers.core.provenance import _environment, _reference


KIND='merged_normalized_observations_not_as_of'
MERGE_POLICY='exact-observation-union-v1'
UNION_BUCKETS=32  # I/O partitioning only; never changes equality, labels or cohort.
EXECUTION=dict(memory_limit='512MB',threads=1,preserve_insertion_order=False,
    union_strategy='disk_hash_partition_then_exact_distinct',union_buckets=UNION_BUCKETS,
    parquet_row_group_size=2048,partitioned_write_flush_threshold=32768)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, data):
    # Canonical bytes keep the precomputed staged-manifest hash portable on Windows.
    path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8'))


def _id(value,name):
    if not isinstance(value,str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*',value):
        raise ValueError('invalid '+name)
    return value


def _sources(root,config,pinned):
    sources=[]
    names,paths,snapshot_ids,raw_ids=set(),set(),set(),set()
    expected_outputs={name+'.parquet' for name in SCHEMAS}|{'quality.json'}
    for spec in config['sources']:
        _exact_keys(spec,('name','manifest','expected_users'),'merge source')
        name=_id(spec['name'],'source name')
        if type(spec['expected_users']) is not int or spec['expected_users']<1:
            raise ValueError('positive source expected_users required')
        path,digest=_reference(root,spec['manifest'],'normalized manifest')
        if _digest(path)!=digest:raise ValueError('normalized manifest checksum mismatch')
        body=read(path)
        contract=SnapshotManifest.from_dict(body['contract'])
        if (body.get('status')!='complete' or body.get('artifact_kind')!='normalized_observations_not_as_of'
                or set(body.get('outputs',{}))!=expected_outputs):
            raise ValueError('completed single-source normalized snapshot required')
        if name in names or path in paths or contract.snapshot_id in snapshot_ids:
            raise ValueError('duplicate source identity/path/snapshot')
        names.add(name);paths.add(path);snapshot_ids.add(contract.snapshot_id)
        if (body['policy']['policy_id']!='temporal-evidence-v1'
                or contract.policy_versions.get('evidence')!='temporal-evidence-v1'
                or contract.policy_versions.get('normalization')!='p03-v1'):
            raise ValueError('unsupported source normalization/evidence policy')
        if sources and (body['policy']['metadata_snapshots']!=sources[0]['body']['policy']['metadata_snapshots']
                or body['policy']['reference_cutoff']!=sources[0]['body']['policy']['reference_cutoff']
                or dict(contract.policy_versions)!=dict(sources[0]['contract'].policy_versions)):
            raise ValueError('incompatible source metadata or policy')
        pinned[path]=digest
        for filename,digest in body['outputs'].items():
            file=path.parent/filename
            if _digest(file)!=digest:raise ValueError('normalized output checksum mismatch: '+name+'/'+filename)
            pinned[file]=digest
        raw_ref=body['raw_sources'][0]
        raw_path=_path(root,raw_ref['path'])
        if _digest(raw_path)!=raw_ref['sha256']:raise ValueError('raw manifest checksum mismatch')
        pinned[raw_path]=raw_ref['sha256']
        raw=read(raw_path)
        if (raw.get('status')!='complete' or raw.get('manifest_id')!=body['raw_manifest_id']
                or any(r.get('status')!='complete' for r in raw['users'].values())
                or len(raw['users'])!=spec['expected_users']):
            raise ValueError('complete raw cohort matching expected users required')
        if raw['manifest_id'] in raw_ids:raise ValueError('duplicate raw collection source')
        raw_ids.add(raw['manifest_id'])
        quality=read(path.parent/'quality.json')
        if quality['users']!=len(raw['users']):raise ValueError('source quality/raw cohort differ')
        users={}
        for handle,user in raw['users'].items():
            ids=user['observed_ids']
            if (not isinstance(ids,list) or any(type(sid) is not int or sid<=0 for sid in ids)
                    or len(set(ids))!=len(ids)):
                raise ValueError('raw observed_ids must be unique positive integers')
            users[handle]=dict(status=user['status'],observed_ids=ids)
        sources.append(dict(name=name,path=path,body=body,contract=contract,raw=dict(users=users),quality=quality))
        print(f'Verified normalized source {len(sources)}/{len(config["sources"])}: {name}',flush=True)
    return sources


def _exact_union_table(db,name,paths,working,*,buckets=UNION_BUCKETS):
    """One input scan to disk buckets, then exact DISTINCT one bucket at a time.

    Equal rows hash to the same bucket. Hash collisions are harmless because
    full rows, not hashes, are compared by DISTINCT inside each bucket.
    """
    _id(name,'union table')
    if type(buckets) is not int or not 1<=buckets<=256:raise ValueError('invalid union bucket count')
    working=Path(working).resolve()
    partitioned=working/(name+'-row-partitions')
    if partitioned.exists():raise ValueError('union scratch already exists')
    columns=[r[0] for r in db.execute('DESCRIBE SELECT * FROM read_parquet(?)',[paths]).fetchall()]
    if '__merge_bucket' in columns:raise ValueError('reserved merge scratch column in source')
    projection=', '.join('"'+column.replace('"','""')+'"' for column in columns)
    table='"'+name+'"'
    db.execute('SET preserve_insertion_order=false')
    db.execute(f'SET partitioned_write_max_open_files={buckets}')
    db.execute('SET partitioned_write_flush_threshold=32768')
    db.execute(f'CREATE TABLE {table} AS SELECT * FROM read_parquet(?) LIMIT 0',[paths])
    print(f'Hash partition: {name} -> up to {buckets} disk buckets',flush=True)
    db.execute(f'''COPY (SELECT t.*, hash(t)%{buckets} AS __merge_bucket FROM read_parquet($sources) t)
        TO $destination (FORMAT PARQUET, PARTITION_BY (__merge_bucket), ROW_GROUP_SIZE 2048)''',
        dict(sources=paths,destination=str(partitioned)))
    partitions=sorted(p for p in partitioned.iterdir() if p.is_dir()) if partitioned.exists() else []
    for index,part in enumerate(partitions,1):
        files=[str(p) for p in sorted(part.glob('*.parquet'))]
        db.execute(f'INSERT INTO {table} SELECT DISTINCT {projection} FROM read_parquet(?,hive_partitioning=false)',[files])
        if index%8==0 or index==len(partitions):
            print(f'Exact-row buckets: {name} {index}/{len(partitions)}',flush=True)
    if partitioned.exists():
        resolved=partitioned.resolve()
        if resolved==working or not resolved.is_relative_to(working):raise ValueError('union scratch escaped working directory')
        shutil.rmtree(resolved)


def _union(db,sources,working):
    tables={}
    for name,schema in SCHEMAS.items():
        paths=[]
        for source in sources:
            path=source['path'].parent/(name+'.parquet')
            actual=[(r[0],r[1]) for r in db.execute('DESCRIBE SELECT * FROM read_parquet(?)',[str(path)]).fetchall()]
            expected=[(key,kind.replace('TIMESTAMPTZ','TIMESTAMP WITH TIME ZONE')) for key,kind in schema.items()]
            if actual!=expected:raise ValueError('source table schema mismatch: '+source['name']+'/'+name)
            paths.append(str(path))
        _exact_union_table(db,name,paths,working)
        tables[name]=db.execute(f'SELECT count(*) FROM {name}').fetchone()[0]
        print(f'Exact-row union: {name} ({tables[name]} rows)',flush=True)
    # Source membership is an audit dimension; never added to normalized table schemas.
    for i,source in enumerate(sources):
        for table in ('submission_versions','submission_observations','user_aliases'):
            db.read_parquet(str(source['path'].parent/(table+'.parquet'))).project(f'*, {i} AS merge_source').create_view(f'source_{i}_{table}')
    for table in ('submission_versions','submission_observations','user_aliases'):
        db.execute(f'CREATE VIEW source_{table} AS '+' UNION ALL '.join(f'SELECT * FROM source_{i}_{table}' for i in range(len(sources))))
    return tables


def _audit(db,sources,config,counts,working):
    blockers=[]
    def block(code,count):
        if count:blockers.append(dict(code=code,count=int(count)))
    def scalar(sql,params=None):return int(db.execute(sql,params or []).fetchone()[0])
    expected_by_source=[{_user(handle) for handle in source['raw']['users']} for source in sources]
    collected=[u for ids in expected_by_source for u in ids]
    block('same_user_id_in_multiple_sources',len(collected)-len(set(collected)))
    block('collected_user_count_differs_from_expected',abs(len(set(collected))-config['expected_users']))
    actual_by_source=[set() for _ in sources]
    casefold=defaultdict(set)
    alias_hash_errors=0
    for uid,handle,index in db.sql('SELECT DISTINCT user_id,handle,merge_source FROM source_user_aliases').fetchall():
        actual_by_source[index].add(uid)
        if not isinstance(handle,str) or not handle or _user(handle)!=uid:alias_hash_errors+=1
        else:casefold[handle.casefold()].add(uid)
    block('user_id_handle_hash_mismatch',alias_hash_errors)
    block('casefold_alias_collisions',sum(len(ids)>1 for ids in casefold.values()))
    block('alias_raw_cohort_mismatch',sum(len(a.symmetric_difference(b)) for a,b in zip(actual_by_source,expected_by_source)))
    block('observation_user_outside_cohort',len({r[0] for r in db.sql('SELECT DISTINCT user_id FROM submission_observations').fetchall()}-set(collected)))
    # Stream the expected raw memberships to disk, not one giant Python set.
    expected_file=working/'expected-history.jsonl'
    membership_rows=0
    with expected_file.open('w',encoding='utf-8') as stream:
        for index,source in enumerate(sources):
            for handle,user in source['raw']['users'].items():
                uid=_user(handle)
                for sid in user['observed_ids']:
                    stream.write(json.dumps(dict(merge_source=index,user_id=uid,submission_id=sid),separators=(',',':'))+'\n')
                    membership_rows+=1
    if membership_rows:
        db.read_json(str(expected_file),columns=dict(merge_source='INTEGER',user_id='VARCHAR',submission_id='BIGINT'),
            format='newline_delimited').create_view('expected_histories')
    else:
        db.execute('CREATE TABLE expected_histories(merge_source INTEGER,user_id VARCHAR,submission_id BIGINT)')
    # Release one comparison's blocking operators before building the reverse one.
    db.execute('''CREATE TABLE history_membership_differences AS
        SELECT * FROM expected_histories EXCEPT
        SELECT merge_source,user_id,submission_id FROM source_submission_observations''')
    db.execute('''INSERT INTO history_membership_differences
        SELECT merge_source,user_id,submission_id FROM source_submission_observations EXCEPT
        SELECT * FROM expected_histories''')
    block('source_user_submission_history_differs_from_raw',scalar('SELECT count(*) FROM history_membership_differences'))
    if blockers and blockers[-1]['code']=='source_user_submission_history_differs_from_raw':
        blockers[-1]['examples']=[dict(zip(('source_index','user_id','submission_id'),row)) for row in
            db.sql('SELECT * FROM history_membership_differences ORDER BY merge_source,user_id,submission_id LIMIT 20').fetchall()]
    block('conflicting_rows_for_same_version_id',scalar('SELECT count(*) FROM (SELECT version_id FROM submission_versions GROUP BY version_id HAVING count(*)>1)'))
    block('broken_observation_version_link',scalar('''SELECT count(*) FROM submission_observations o
        LEFT JOIN submission_versions v USING(version_id)
        WHERE v.version_id IS NULL OR v.submission_id IS DISTINCT FROM o.submission_id
        OR v.observed_time IS DISTINCT FROM o.observed_time'''))
    block('conflicting_immutable_submission_identity',scalar('''SELECT count(*) FROM (
        SELECT submission_id FROM submission_versions GROUP BY submission_id
        HAVING count(DISTINCT problem_id)>1 OR count(DISTINCT event_time)>1)'''))
    block('verified_individual_submission_shared_by_users',scalar('''SELECT count(*) FROM (
        SELECT v.submission_id FROM submission_observations o JOIN submission_versions v USING(version_id,submission_id)
        WHERE v.is_team=false AND o.attribution_verified=true
        GROUP BY v.submission_id HAVING count(DISTINCT o.user_id)>1)'''))
    missing_reference=scalar('''SELECT count(DISTINCT o.user_id) FROM submission_observations o
        JOIN submission_versions v USING(version_id,submission_id)
        WHERE v.problem_id IS NULL AND (v.event_time IS NULL OR v.event_time<?::TIMESTAMPTZ)''',[config['reference_cutoff']])
    per_user=[]
    # Private report uses internal IDs; raw aliases stay only in the source/merged table.
    for row in db.execute('''SELECT o.user_id,count(*) observations,count(DISTINCT v.submission_id) submission_ids,
        count(*) FILTER (WHERE v.problem_id IS NULL) missing_problem_observations,
        count(*) FILTER (WHERE v.event_time IS NULL) missing_time_observations,
        count(*) FILTER (WHERE NOT coalesce(o.attribution_verified,false)) unverified_attribution_observations
        FROM submission_observations o JOIN submission_versions v USING(version_id,submission_id)
        GROUP BY o.user_id ORDER BY o.user_id''').fetchall():
        per_user.append(dict(zip(('user_id','observations','submission_ids','missing_problem_observations',
            'missing_time_observations','unverified_attribution_observations'),row)))
    summary=dict(users=len(set(collected)),expected_users=config['expected_users'],sources=len(sources),
        blockers=blockers,table_counts=counts,
        exact_duplicates_removed={name:sum(s['quality']['table_counts'][name] for s in sources)-n for name,n in counts.items()},
        unique_submission_ids=scalar('SELECT count(DISTINCT submission_id) FROM submission_versions'),
        cross_source_shared_submission_ids=scalar('''SELECT count(*) FROM (SELECT submission_id FROM source_submission_versions
            GROUP BY submission_id HAVING count(DISTINCT merge_source)>1)'''),
        verdict_changed_submission_ids=scalar('''SELECT count(*) FROM (SELECT submission_id FROM submission_versions
            GROUP BY submission_id HAVING count(DISTINCT verdict)>1)'''),
        missing_problem_observations=scalar('''SELECT count(*) FROM submission_observations o
            JOIN submission_versions v USING(version_id,submission_id) WHERE v.problem_id IS NULL'''),
        unknown_problem_users_before_reference=missing_reference,
        unverified_attribution_observations=scalar('SELECT count(*) FROM submission_observations WHERE NOT coalesce(attribution_verified,false)'),
        source_users_without_observations=len(set(collected)-{r['user_id'] for r in per_user}),
        reference_cutoff=config['reference_cutoff'],test_labels_loaded=False)
    return summary,per_user


def _report(summary):
    lines=['# Audit/gộp dữ liệu mở rộng','',
        'Trạng thái: '+('BLOCKED — cần review xung đột.' if summary['blockers'] else 'STAGED — đã gộp observations, chờ review/temporal adapter.'),
        'Gate vẫn PENDING. Không phải feature/as-of dataset hoặc quyền chạy main experiment.','',
        f"Nguồn: {summary['sources']}; user IDs: {summary['users']}; unique submission IDs sau union: {summary['unique_submission_ids']}.",
        f"Submission IDs có mặt nhiều nguồn: {summary['cross_source_shared_submission_ids']}; IDs có nhiều verdict: {summary['verdict_changed_submission_ids']}.",
        f"Observations thiếu problem ID: {summary['missing_problem_observations']}; user có lịch sử thiếu identity trước mốc tham chiếu: {summary['unknown_problem_users_before_reference']}.",'',
        '| Bảng | Dòng sau exact union | Dòng trùng hoàn toàn đã gỡ |','| --- | ---: | ---: |']
    for name,count in summary['table_counts'].items():lines.append(f"| {name} | {count} | {summary['exact_duplicates_removed'][name]} |")
    lines+=['','## Xung đột cần review','']
    lines.extend(f"- {r['code']}: {r['count']}" for r in summary['blockers'])
    if not summary['blockers']:lines.append('Không phát hiện blocker thuộc các kiểm tra đã hiện thực; không chứng minh mọi alias/đổi tên đã được giải quyết.')
    lines+=['','Giữ toàn bộ version/verdict và bằng chứng Accepted trên các loại hoạt động. '
        'Shared team submissions được giữ; không khử trùng theo submission ID đơn thuần. '
        'Missing identity/attribution vẫn cần xử lý bảo thủ trong temporal/labels. '
        'per_user.json chỉ mô tả lịch sử, không chọn cohort bằng nhãn tương lai. '
        'Consumer một raw manifest cũ từ chối artifact đa nguồn này; bước tích hợp provenance/temporal tiếp theo cần fixture/review riêng. '
        'Không xây nhãn Test, không thay protocol/G2 cũ.','']
    return '\n'.join(lines)


def run_merge(config_path):
    config_path=Path(config_path).resolve()
    config=yaml.safe_load(config_path.read_text(encoding='utf-8'))
    _exact_keys(config,('schema_version','merge_id','snapshot_id','output_root','audit_root','expected_users','reference_cutoff','sources'),'merge config')
    if config['schema_version']!='0.1':raise ValueError('unsupported merge schema')
    for key in ('merge_id','snapshot_id'):_id(config[key],key)
    if type(config['expected_users']) is not int or config['expected_users']<1:raise ValueError('positive expected_users required')
    utc_datetime(config['reference_cutoff'],'reference_cutoff')
    if not isinstance(config['sources'],list) or len(config['sources'])<2:raise ValueError('at least two sources required')
    root=config_root(config_path)
    output=(_path(root,config['output_root'])/config['snapshot_id']).resolve()
    audit=resolve_output(root, Path(config['audit_root']) / config['merge_id'])
    for path in (output,audit):
        if not path.is_relative_to(root.resolve()):raise ValueError('outputs must stay inside workspace')
        if path.exists():raise ValueError('merge/audit output already exists; use new IDs')
    if output==audit or output.is_relative_to(audit) or audit.is_relative_to(output):raise ValueError('merge/audit outputs must be separate')
    pinned={config_path:_digest(config_path)}
    registry=relocation_config(root)
    if registry is not None:pinned[registry]=_digest(registry)
    started=datetime.now(timezone.utc).isoformat()
    sources=_sources(root,config,pinned)
    protected=[s['path'].parent for s in sources]+[p.parent for p in pinned if p.name.startswith('manifest')]
    for destination in (output,audit):
        if any(destination.is_relative_to(parent) or parent.is_relative_to(destination) for parent in protected):
            raise ValueError('outputs must not overlap a published source/raw directory')
    if sum(len(s['raw']['users']) for s in sources)!=config['expected_users']:raise ValueError('source cohort count differs from expected total')
    environment=_environment(root)
    code_root=Path(__file__).resolve().parents[3]
    code=[Path(__file__),code_root/'src/pers/data/datasets.py',code_root/'src/pers/core/contracts.py',code_root/'src/pers/core/paths.py',code_root/'src/pers/core/provenance.py']
    code_hashes={p.relative_to(code_root).as_posix():_digest(p) for p in code}
    with tempfile.TemporaryDirectory(prefix='pers-merge-') as working,duckdb.connect(str(Path(working)/'merge.duckdb')) as db:
        db.execute("SET memory_limit='512MB'")
        db.execute('SET threads=1')
        db.execute('SET preserve_insertion_order=false')
        db.execute('SET temp_directory=?',[str(Path(working)/'spill')])
        counts=_union(db,sources,Path(working))
        print('Auditing raw history memberships and identity; no labels/models.',flush=True)
        summary,users=_audit(db,sources,config,counts,Path(working))
        audit.mkdir(parents=True)
        write(audit/'summary.json',summary)
        write(audit/'per_user.json',users)
        (audit/'report.md').write_text(_report(summary),encoding='utf-8')
        if not summary['blockers']:
            output.mkdir(parents=True)
            for name in SCHEMAS:
                db.table(name).write_parquet(str(output/(name+'.parquet')))
                print('Staged '+name,flush=True)
    # A source changed during union must not acquire a completed publication marker.
    for path,digest in pinned.items():
        if _digest(path)!=digest:raise ValueError('merge input changed before publication')
    for p in code:
        if _digest(p)!=code_hashes[p.relative_to(code_root).as_posix()]:raise ValueError('merge source changed before publication')
    staged=None
    if not summary['blockers']:
        contract=SnapshotManifest(uuid4().hex,'0.1',config['snapshot_id'],utc_datetime(config['reference_cutoff'],'reference_cutoff'),
            dict(evidence='temporal-evidence-v1',normalization='p03-v1',merge=MERGE_POLICY),
            pinned[config_path],environment['code_revision'] or 'unversioned-fixture')
        staged=dict(status='complete',artifact_kind=KIND,research_gate='PENDING',contract=contract.to_dict(),
            source_snapshots=[dict(path=record_path(s['path'],root),sha256=pinned[s['path']],snapshot_id=s['contract'].snapshot_id) for s in sources],
            policy=dict(merge=MERGE_POLICY,metadata_snapshots=sources[0]['body']['policy']['metadata_snapshots']),
            audit_manifest=record_path(audit/'manifest.json',root),
            source_sha256=code_hashes,execution=EXECUTION,outputs={p.name:_digest(p) for p in output.iterdir() if p.is_file()},
            limitations=['Multi-source staging, not a legacy single-raw snapshot or as-of features.',
                'Raw provenance and completeness remain in all source normalized/raw manifests.'])
    staged_hash=None if staged is None else hashlib.sha256((json.dumps(staged,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')).hexdigest()
    write(audit/'manifest.json',dict(schema_version='0.1',artifact_kind='multi_source_merge_audit',status='complete',
        merge_status='blocked' if summary['blockers'] else 'staged',research_gate='PENDING',
        started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),environment=environment,execution=EXECUTION,
        source_sha256=code_hashes,inputs={record_path(p,root):h for p,h in pinned.items()},
        staged_manifest=None if staged is None else dict(path=record_path(output/'manifest.json',root),sha256=staged_hash),
        outputs={p.name:_digest(p) for p in audit.iterdir() if p.is_file()},test_labels_loaded=False))
    if staged is not None:write(output/'manifest.json',staged)
    return audit/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    args=parser.parse_args()
    path=run_merge(args.config)
    print(path)
    if read(path)['merge_status']=='blocked':raise SystemExit(2)


if __name__=='__main__':
    main()
