"""Cutoff views and audit under the approved temporal-evidence-v1 policy.

Historical verdict observations take precedence over the current-crawl proxy.
Future labels are never read or generated here. Practice/candidates belong to P04.
"""
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
import json
from itertools import groupby
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import uuid

import duckdb
import yaml

from pers.core.paths import config_root, record_path
from pers.core.contracts import AsOfDataset, SnapshotManifest, TemporalAudit, utc_datetime
from pers.data.datasets import SCHEMAS, _RowsOnDisk, _exact_keys, _json, _path, _sha
from pers.data.sources import read_normalized_sources


EVENT_SCHEMA = {
    'user_id': 'VARCHAR', 'submission_id': 'BIGINT', 'version_id': 'VARCHAR',
    'problem_id': 'VARCHAR', 'event_time': 'TIMESTAMPTZ', 'observed_time': 'TIMESTAMPTZ',
    'available_time': 'TIMESTAMPTZ', 'verdict': 'VARCHAR', 'participant_type': 'VARCHAR',
    'is_team': 'BOOLEAN', 'ghost': 'BOOLEAN', 'attribution_verified': 'BOOLEAN',
    'train_activity_eligible': 'BOOLEAN', 'verdict_basis': 'VARCHAR',
    'request_id': 'VARCHAR', 'source_reference': 'VARCHAR', 'uncertainty': 'VARCHAR[]',
}
CONTEST_SCHEMA = {key: value for key, value in SCHEMAS['contest_versions'].items() if key != 'name'}
CONTEST_SCHEMA['calendar_basis'] = 'VARCHAR'


def _config(path):
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(config, ('schema_version', 'policy_id', 'normalized_manifest', 'output_root',
                         'view_id', 'cutoff', 'observed_through'), 'temporal config')
    if config['schema_version'] != '0.1' or config['policy_id'] != 'temporal-evidence-v1':
        raise ValueError('unsupported temporal policy')
    if not isinstance(config['view_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', config['view_id']):
        raise ValueError('invalid view_id')
    for name in ('cutoff', 'observed_through'):
        utc_datetime(config[name], name)
    return config


def _rows(db, path):
    return list(_query_rows(db,'SELECT to_json(t) FROM read_parquet(?) t',[str(path)]))


def _query_rows(db,query,parameters=None):
    # JSON projection avoids the optional pytz Python conversion dependency.
    db.execute("SET TimeZone='UTC'")
    cursor=db.execute(query,parameters or [])
    # DuckDB emits offset +00; Python 3.10 requires the full +00:00 suffix.
    while batch:=cursor.fetchmany(512):
        for item in batch:
            row=json.loads(item[0])
            for key in ('event_time', 'observed_time', 'available_time', 'start_time'):
                if row.get(key) is not None:
                    value = re.sub(r'\+00$', '+00:00', row[key])
                    value = re.sub(r'\.(\d{1,5})(?=\+00:00$)', lambda m: '.' + m.group(1).ljust(6, '0'), value)
                    row[key] = utc_datetime(value, key).isoformat()
            yield row


def _event_groups(directory,cutoff,boundary,summary,working):
    """Validate links globally, then stream one user/submission group at a time."""
    with duckdb.connect(str(working/'event-input.duckdb')) as db:
        db.execute("SET memory_limit='512MB'")
        db.execute('SET threads=1')
        db.execute('SET preserve_insertion_order=false')
        db.execute('SET temp_directory=?',[str(working/'event-spill')])
        for table in ('submission_versions','submission_observations'):
            db.read_parquet(str(directory/(table+'.parquet'))).create_view(table)
        n,unique=db.sql('SELECT count(*),count(DISTINCT version_id) FROM submission_versions').fetchone()
        if n!=unique:raise ValueError('duplicate normalized version IDs')
        summary['versions']=n
        summary['observations']=db.sql('SELECT count(*) FROM submission_observations').fetchone()[0]
        broken=db.sql('''SELECT count(*) FROM submission_observations o
            LEFT JOIN submission_versions v USING(version_id)
            WHERE v.version_id IS NULL OR v.submission_id IS DISTINCT FROM o.submission_id
               OR v.observed_time IS DISTINCT FROM o.observed_time''').fetchone()[0]
        if broken:raise ValueError('broken normalized observation/version link')
        # Materialize the join on disk so its working memory is released before the sort.
        # ISO values are normalized datetime objects, never arbitrary SQL text.
        db.execute(f'''CREATE TABLE event_input AS SELECT
            v.submission_id,v.version_id,v.problem_id,v.event_time,v.observed_time,
            v.available_time,v.verdict,v.participant_type,v.is_team,v.ghost,o.user_id,o.request_id,
            o.source_reference,o.attribution_verified,
            CASE WHEN v.observed_time > TIMESTAMPTZ '{boundary.isoformat()}' THEN 'observed_after_boundary'
                 WHEN v.event_time IS NULL THEN 'missing_event_time'
                 WHEN v.event_time >= TIMESTAMPTZ '{cutoff.isoformat()}' THEN 'event_at_or_after_cutoff'
                 WHEN v.problem_id IS NULL THEN 'missing_problem_id'
                 WHEN NOT coalesce(o.attribution_verified,false) THEN 'unverified_attribution'
            END AS exclusion
            FROM submission_observations o JOIN submission_versions v USING(version_id)''')
        summary['exclusions']=Counter(dict(db.sql('SELECT exclusion,count(*) FROM event_input WHERE exclusion IS NOT NULL GROUP BY exclusion').fetchall()))
        rows=_query_rows(db,'SELECT to_json(t) FROM (SELECT * FROM event_input WHERE exclusion IS NULL ORDER BY user_id,submission_id) t')
        for key,group in groupby(rows,key=lambda r:(r['user_id'],r['submission_id'])):
            yield key,list(group)


def _timestamp(row, key):
    return utc_datetime(row[key], key) if row.get(key) is not None else None


def _choose(rows, cutoff):
    """Do not overwrite a verdict already observed at prediction time."""
    known = [row for row in rows if _timestamp(row, 'observed_time') < cutoff]
    pool = known or rows
    last_time = max(_timestamp(row, 'observed_time') for row in pool)
    latest = [row for row in pool if _timestamp(row, 'observed_time') == last_time]
    if len({row.get('version_id', _json(row)) for row in latest}) != 1:
        raise ValueError('ambiguous versions at the same observed time')
    return latest[0], bool(known)


def _choose_calendar(rows, cutoff):
    """Equivalent calendar observations may have distinct raw provenance paths."""
    known=[row for row in rows if _timestamp(row,'observed_time')<cutoff]
    pool=known or rows
    last=max(_timestamp(row,'observed_time') for row in pool)
    latest=[row for row in pool if _timestamp(row,'observed_time')==last]
    fields=set(CONTEST_SCHEMA)-{'source_reference','calendar_basis'}
    if len({_json({k:row.get(k) for k in sorted(fields)}) for row in latest})!=1:
        raise ValueError('ambiguous calendar observations at the same observed time')
    return min(latest,key=lambda row:row.get('source_reference') or ''),bool(known)


def prepare_as_of(policy_path: Path) -> tuple[AsOfDataset, TemporalAudit]:
    path = policy_path.resolve()
    config = _config(path)
    root = config_root(path)
    publication = json.loads(_path(root, config['normalized_manifest']).read_text(encoding='utf-8'))
    return build_as_of(SnapshotManifest.from_dict(publication['contract']),
                       utc_datetime(config['cutoff'], 'cutoff'), path)


def build_as_of(snapshot: SnapshotManifest, cutoff: datetime, policy_path: Path) -> tuple[AsOfDataset, TemporalAudit]:
    with tempfile.TemporaryDirectory(prefix='pers-asof-') as working,ExitStack() as stack:
        return _build_as_of(snapshot,cutoff,policy_path,Path(working),stack)


def _build_as_of(snapshot,cutoff,policy_path,working,stack):
    from pers.core.provenance import _digest
    policy_path = policy_path.resolve()
    policy_digest=_digest(policy_path)
    config = _config(policy_path)
    cutoff = utc_datetime(cutoff, 'cutoff')
    if cutoff != utc_datetime(config['cutoff'], 'configured cutoff'):
        raise ValueError('cutoff differs from temporal config')
    boundary = utc_datetime(config['observed_through'], 'observed_through')
    root = config_root(policy_path)
    manifest_path = _path(root, config['normalized_manifest'])
    output = _path(root, Path(config['output_root']) / config['view_id'])
    if output.exists():
        raise FileExistsError(f'as-of directory already exists: {output}')
    publication_bytes = manifest_path.read_bytes()
    publication = json.loads(publication_bytes)
    verified=None
    if publication.get('artifact_kind')=='merged_normalized_observations_not_as_of':
        verified=read_normalized_sources(manifest_path,root=root,observed_through=boundary)
        if _sha(publication_bytes)!=verified.inputs[manifest_path]:
            raise ValueError('normalized manifest changed during temporal initial load')
        verified.require_complete_history_at_boundary(boundary)
        input_pins=verified.inputs
    else:
        if publication.get('artifact_kind')!='normalized_observations_not_as_of':
            raise ValueError('matching completed normalized snapshot required')
        expected={name+'.parquet' for name in SCHEMAS}|{'quality.json'}
        if set(publication['outputs'])!=expected:
            raise ValueError('normalized snapshot must declare all expected outputs')
        input_pins={manifest_path:_sha(publication_bytes)}
        from pers.core.provenance import _digest
        for name,digest in publication['outputs'].items():
            file=manifest_path.parent/name
            if _digest(file)!=digest:raise ValueError(f'normalized output checksum mismatch: {name}')
            input_pins[file]=digest
    if (publication.get('status')!='complete' or publication['contract'] != snapshot.to_dict()
            or snapshot.policy_versions.get('evidence') != config['policy_id']):
        raise ValueError('matching completed normalized snapshot required')
    input_pins[policy_path]=policy_digest
    with duckdb.connect() as db:
        tables = {name: _rows(db, manifest_path.parent / (name+'.parquet')) for name in ('problem_versions','contest_versions')}

    # Choose ONE global historical catalog, never fallback per missing problem.
    pinned = publication['policy']['metadata_snapshots']
    eligible_snapshots = []
    for source in pinned:
        capture = datetime.strptime(source['timestamp'], '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
        if capture < cutoff:
            eligible_snapshots.append((capture, source))
    if not eligible_snapshots:
        raise ValueError('no historical metadata snapshot before cutoff')
    capture, selected_source = max(eligible_snapshots, key=lambda pair: pair[0])
    metadata_by_id = {}
    collapsed_historical_rows = 0
    for row in tables['problem_versions']:
        if row['source_kind'] != 'wayback' or row['snapshot_timestamp'] != selected_source['timestamp']:
            continue
        if _timestamp(row, 'observed_time') > boundary:
            raise ValueError('selected snapshot was not observed by observation boundary')
        if (row['cdx_digest'] != selected_source['cdx_digest']
                or _timestamp(row, 'available_time') != capture):
            raise ValueError('historical metadata provenance mismatch')
        pid=row['problem_id']
        if not pid:
            raise ValueError('missing historical problem ID in snapshot '+selected_source['timestamp'])
        previous=metadata_by_id.get(pid)
        if previous is not None:
            if verified is None:
                raise ValueError('duplicate historical problem ID: '+pid)
            # Exact union deliberately retains distinct provenance paths. Only
            # identical metadata/evidence may share one cutoff catalog entry.
            differences=[key for key in SCHEMAS['problem_versions']
                if key!='source_reference' and previous.get(key)!=row.get(key)]
            if differences:
                raise ValueError('conflicting historical metadata for '+pid+': '+', '.join(differences))
            collapsed_historical_rows+=1
            if (row.get('source_reference') or '') < (previous.get('source_reference') or ''):
                metadata_by_id[pid]=row
        else:
            metadata_by_id[pid]=row
    metadata=list(metadata_by_id.values())
    if not metadata:
        raise ValueError('selected historical snapshot has no catalog rows')
    metadata.sort(key=lambda row: row['problem_id'])

    summary={}
    events=_RowsOnDisk(working/'events.jsonl',stack)
    duplicated=0
    exclusions = Counter(observed_after_boundary=0, missing_event_time=0, event_at_or_after_cutoff=0,
                         missing_problem_id=0, unverified_attribution=0)
    for key,rows in _event_groups(manifest_path.parent,cutoff,boundary,summary,working):
        duplicated+=len(rows)-1
        if len({(row['problem_id'], row['event_time']) for row in rows}) != 1:
            raise ValueError('conflicting identity/event time for one submission')
        row, known = _choose(rows, cutoff)
        uncertainty = [] if known else ['current_verdict_participant_proxy']
        if row['verdict'] is None:
            uncertainty.append('missing_verdict')
        if row['participant_type'] is None:
            uncertainty.append('missing_participant_type')
        if row['is_team'] is None:
            uncertainty.append('unknown_team_attribution')
        if row['ghost'] is True:
            uncertainty.append('ghost_not_training')
        events.append({**{name: row.get(name) for name in EVENT_SCHEMA},
            'train_activity_eligible': row['participant_type'] in {'CONTESTANT', 'PRACTICE'}
                and row['is_team'] is False and row['ghost'] is not True,
            'verdict_basis': 'observed_before_cutoff' if known else 'current_observation_proxy',
            'uncertainty': uncertainty})
    exclusions.update(summary['exclusions'])
    assert len(events) + duplicated + sum(exclusions.values()) == summary['observations']

    # Contest calendar is the P2 supporting source, not Practice confirmation.
    catalog_contests = {row['contest_id'] for row in metadata}
    calendar_groups = defaultdict(list)
    for row in tables['contest_versions']:
        if (row['contest_id'] in catalog_contests and _timestamp(row, 'observed_time') <= boundary
                and row['start_time'] is not None and _timestamp(row, 'start_time') < cutoff):
            calendar_groups[row['contest_id']].append(row)
    contests = []
    for identifier in sorted(calendar_groups):
        row, known = _choose_calendar(calendar_groups[identifier], cutoff)
        contests.append({**{key: row.get(key) for key in CONTEST_SCHEMA},
                         'calendar_basis': 'observed_before_cutoff' if known else 'current_calendar_proxy'})

    view_id = config['view_id']
    audit_id = uuid.uuid4().hex
    report = {
        'audit_id': audit_id, 'view_id': view_id, 'cutoff': cutoff.isoformat(),
        'policy_id': config['policy_id'], 'observed_through': boundary.isoformat(), 'research_gate': 'PENDING',
        'scope': 'P03 development as-of audit; no candidates, labels, model metrics or Gate decision',
        'metadata': {'snapshot_timestamp': selected_source['timestamp'], 'cdx_digest': selected_source['cdx_digest'],
            'source_reference': selected_source['path'], 'catalog_rows': len(metadata),
            'collapsed_equivalent_historical_rows': collapsed_historical_rows,
            'snapshot_gap_seconds': (cutoff-capture).total_seconds(),
            'current_api_rows_not_used': sum(r['source_kind']=='current_api' for r in tables['problem_versions']),
            'other_historical_rows_not_used': sum(r['source_kind']=='wayback' and r['snapshot_timestamp']!=selected_source['timestamp'] for r in tables['problem_versions']),
            'missing_rating': sum(r['rating'] is None for r in metadata),
            'missing_tags': sum(r['tags'] is None for r in metadata),
            'empty_tags': sum(r['tags']==[] for r in metadata)},
        'events': {'input_observation_rows': summary['observations'],
            'input_version_rows': summary['versions'], 'retained_user_submission_events': len(events),
            'distinct_submission_ids': len({r['submission_id'] for r in events}),
            'collapsed_repeat_observations': duplicated,
            'proxy_verdict_events': sum(r['verdict_basis']=='current_observation_proxy' for r in events),
            'historically_observed_events': sum(r['verdict_basis']=='observed_before_cutoff' for r in events),
            'team_events': sum(r['is_team'] is True for r in events),
            'skipped_events': sum(r['verdict']=='SKIPPED' for r in events),
            'participant_types': dict(Counter(r['participant_type'] or 'MISSING' for r in events)),
            'uncertainty_counts': dict(Counter(flag for r in events for flag in r['uncertainty'])),
            'train_activity_eligible_events': sum(r['train_activity_eligible'] for r in events)},
        'event_exclusions': dict(exclusions),
        'fields_not_exposed': {'user_aliases': 'private current aliases not needed in cutoff views',
            'rating_changes': 'not used; no approved backdating of current rating-history availability',
            'current_problem_metadata': 'only pinned historical catalog used',
            'contest_name': 'current display metadata not needed for temporal calendar'},
        'calendar': {'retained_rows': len(contests), 'input_rows': len(tables['contest_versions'])},
        'limitations': ['Metadata at cutoff inferred from earlier snapshot; intervening changes unobserved.',
            'Current verdict/participant proxy allowed by reviewed policy, not proven historical truth.',
            'Team AC retained for future solved-history checks, never individual training evidence.',
            'train_activity_eligible is activity eligibility, not a positive label or metadata completeness.',
            'SKIPPED sensitivity and Practice Availability/candidate eligibility are P04 work.'],
    }
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True, check=False)
    sources = {str(p.relative_to(root)): _sha(p.read_bytes())
               for folder, pattern in [('src','*.py'),('tests','*.py'),('configs','*.yaml')]
               for p in sorted((root/folder).rglob(pattern))}
    output.mkdir(parents=True, exist_ok=False)
    outputs = {}
    with tempfile.TemporaryDirectory(prefix='.working-', dir=output) as working, duckdb.connect() as db:
        for name, rows, schema in [('events',events,EVENT_SCHEMA), ('problems',metadata,SCHEMAS['problem_versions']),
                                    ('contests',contests,CONTEST_SCHEMA)]:
            if rows:
                if isinstance(rows,_RowsOnDisk):
                    rows.stream.flush()
                    temporary=rows.path
                else:
                    temporary = Path(working)/(name+'.jsonl')
                    temporary.write_text(''.join(_json(row)+'\n' for row in rows), encoding='utf-8')
                relation = db.read_json(str(temporary), columns=schema, format='newline_delimited')
            else:
                db.execute('CREATE TABLE empty_rows ('+', '.join(f'"{k}" {v}' for k,v in schema.items())+')')
                relation = db.table('empty_rows')
            dest = output/(name+'.parquet')
            relation.write_parquet(str(dest))
            if not rows:
                db.execute('DROP TABLE empty_rows')
            outputs[dest.name] = _digest(dest)
    audit_path = output/'temporal-audit.json'
    audit_path.write_text(_json(report)+'\n', encoding='utf-8')
    outputs[audit_path.name] = _sha(audit_path.read_bytes())
    result = {'status': 'complete', 'artifact_kind': 'as_of_development_views', 'view_id': view_id,
        'snapshot_id': snapshot.snapshot_id, 'cutoff': cutoff.isoformat(), 'observed_through': boundary.isoformat(),
        'policy_versions': {'evidence': config['policy_id'], 'temporal': 'p03-asof-v1'},
        'input_manifest': record_path(manifest_path, root), 'input_manifest_sha256': _sha(publication_bytes),
        'config': config, 'config_sha256': _sha(policy_path.read_bytes()), 'source_checksums': sources,
        'code_revision': revision.stdout.strip() if revision.returncode == 0 else 'unversioned-fixture',
        'runtime': {'python': platform.python_version(), 'duckdb': duckdb.__version__},
        'lockfile_sha256': _sha((root/'uv.lock').read_bytes()) if (root/'uv.lock').exists() else None,
        'outputs': outputs, 'research_gate': 'PENDING', 'created_at': datetime.now(timezone.utc).isoformat(),
        'inputs': {record_path(p, root): h for p,h in input_pins.items()},
        'source_manifests': [record_path(p, root) for p in verified.source_manifests] if verified else [record_path(manifest_path,root)],
        'raw_manifests': [record_path(p, root) for p in verified.raw_manifests] if verified else []}
    from pers.core.provenance import _digest
    for file,digest in input_pins.items():
        if _digest(file)!=digest:raise ValueError('temporal input changed before publication')
    with (output/'manifest.json').open('x', encoding='utf-8') as stream:
        stream.write(_json(result)+'\n')
    return (AsOfDataset(view_id, snapshot.snapshot_id, cutoff, boundary, result['policy_versions'],
                        {name: output/(name+'.parquet') for name in ('events','problems','contests')}),
            TemporalAudit(audit_id, view_id, cutoff, audit_path))
