"""P03 offline normalization. Outputs contain future events, NOT as-of features.

Only manifest.json marks a published snapshot. Raw responses remain immutable.
Temporal selection, candidates, profiles and labels must use separate consumers.
"""

from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

import duckdb
import yaml

from pers.contracts import RawManifest, SnapshotManifest, utc_datetime


SCHEMAS = {
    'user_aliases': {'user_id': 'VARCHAR', 'handle': 'VARCHAR', 'observed_time': 'TIMESTAMPTZ',
                     'request_id': 'VARCHAR', 'source_reference': 'VARCHAR'},
    'submission_versions': {'submission_id': 'BIGINT', 'version_id': 'VARCHAR', 'problem_id': 'VARCHAR',
                            'event_time': 'TIMESTAMPTZ', 'observed_time': 'TIMESTAMPTZ',
                            'available_time': 'TIMESTAMPTZ', 'verdict': 'VARCHAR',
                            'participant_type': 'VARCHAR', 'is_team': 'BOOLEAN', 'team_id': 'BIGINT',
                            'ghost': 'BOOLEAN', 'member_ids': 'VARCHAR[]', 'train_eligible_type': 'BOOLEAN',
                            'missing_fields': 'VARCHAR', 'payload_sha256': 'VARCHAR'},
    'submission_observations': {'user_id': 'VARCHAR', 'submission_id': 'BIGINT', 'version_id': 'VARCHAR',
                                'observed_time': 'TIMESTAMPTZ', 'request_id': 'VARCHAR',
                                'source_reference': 'VARCHAR', 'attribution_verified': 'BOOLEAN'},
    'problem_versions': {'problem_id': 'VARCHAR', 'contest_id': 'BIGINT', 'problem_index': 'VARCHAR',
                         'name': 'VARCHAR', 'rating': 'INTEGER', 'tags': 'VARCHAR[]',
                         'available_time': 'TIMESTAMPTZ', 'observed_time': 'TIMESTAMPTZ',
                         'source_kind': 'VARCHAR', 'snapshot_timestamp': 'VARCHAR',
                         'cdx_digest': 'VARCHAR', 'source_reference': 'VARCHAR',
                         'missing_fields': 'VARCHAR'},
    'contest_versions': {'contest_id': 'BIGINT', 'name': 'VARCHAR', 'start_time': 'TIMESTAMPTZ',
                         'duration_seconds': 'BIGINT', 'observed_time': 'TIMESTAMPTZ',
                         'available_time': 'TIMESTAMPTZ', 'source_reference': 'VARCHAR'},
    'rating_changes': {'user_id': 'VARCHAR', 'contest_id': 'BIGINT', 'event_time': 'TIMESTAMPTZ',
                       'old_rating': 'INTEGER', 'new_rating': 'INTEGER', 'observed_time': 'TIMESTAMPTZ',
                       'available_time': 'TIMESTAMPTZ', 'source_reference': 'VARCHAR'},
}


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def _time(value):
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise ValueError('event timestamp must be a nonnegative integer')
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


def _user(handle: str) -> str:
    # Exact observed aliases only: no guessed rename or fuzzy merge.
    if not isinstance(handle, str) or not handle.strip():
        raise ValueError('missing request handle')
    return 'u_' + _sha(handle.encode())[:24]


def _problem(problem):
    contest, index = problem.get('contestId'), problem.get('index')
    if contest is None or index is None:
        return None
    if type(contest) is not int or contest <= 0 or not isinstance(index, str) or not index:
        raise ValueError('invalid problem key')
    return f'{contest}/{index}'


def _decoded(raw: bytes) -> bytes:
    # Original Content-Encoding may remain inside our storage gzip layer.
    for _ in range(3):
        if raw[:2] != b'\x1f\x8b':
            return raw
        raw = gzip.decompress(raw)
    if raw[:2] == b'\x1f\x8b':
        raise ValueError('too many gzip layers')
    return raw


def _exact_keys(value, keys, name):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f'invalid {name} fields')


def _load_policy(path: Path):
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(config, ('schema_version', 'policy_id', 'raw_manifest', 'output_root',
                        'snapshot_id', 'reference_cutoff', 'metadata_snapshots'), 'normalization policy')
    if config['schema_version'] != '0.1' or config['policy_id'] != 'temporal-evidence-v1':
        raise ValueError('unsupported normalization policy')
    if not isinstance(config['snapshot_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', config['snapshot_id']):
        raise ValueError('invalid snapshot_id')
    utc_datetime(config['reference_cutoff'], 'reference_cutoff')
    if not isinstance(config['metadata_snapshots'], list) or not config['metadata_snapshots']:
        raise ValueError('metadata snapshots required')
    return config


def _path(root: Path, value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def prepare(policy_path: Path) -> SnapshotManifest:
    """Load a config relative to its repo root (configs/) or containing directory."""
    policy_path = policy_path.resolve()
    config = _load_policy(policy_path)
    root = policy_path.parent.parent if policy_path.parent.name == 'configs' else policy_path.parent
    manifest_path = _path(root, config['raw_manifest'])
    report = json.loads(manifest_path.read_text(encoding='utf-8'))
    raw = RawManifest(report['manifest_id'], report['run_id'], report['status'], manifest_path,
                      report['config_hash'], len(report['requests']),
                      len({i for user in report['users'].values() for i in user['observed_ids']}))
    return normalize(raw, policy_path)


def normalize(raw: RawManifest, policy_path: Path) -> SnapshotManifest:
    """Normalize all observations; cutoff is a development reference, not a filter."""
    policy_path = policy_path.resolve()
    config = _load_policy(policy_path)
    root = policy_path.parent.parent if policy_path.parent.name == 'configs' else policy_path.parent
    cutoff = utc_datetime(config['reference_cutoff'], 'reference_cutoff')
    output = _path(root, config['output_root']) / config['snapshot_id']
    if output.exists():
        raise FileExistsError(f'snapshot directory already exists: {output}')
    manifest_path = raw.manifest_path.resolve()
    if manifest_path != _path(root, config['raw_manifest']):
        raise ValueError('raw manifest differs from policy input')
    manifest_bytes = manifest_path.read_bytes()
    report = json.loads(manifest_bytes)
    if (raw.status != 'complete' or report['status'] != 'complete'
            or report['manifest_id'] != raw.manifest_id or report['config_hash'] != raw.config_hash
            or any(u['status'] != 'complete' for u in report['users'].values())):
        raise ValueError('complete matching raw manifest required')
    tables = {name: [] for name in SCHEMAS}
    sources = [{'path': str(manifest_path), 'sha256': _sha(manifest_bytes)}]
    seen_versions, seen_observations, seen_aliases = set(), set(), set()
    submission_ids = set()
    user_submission_ids = {handle: set() for handle in report['users']}
    quality = Counter(submission_rows_read=0, duplicate_observations=0, unsuccessful_requests=0,
                      problem_rows_without_key=0)

    def add_problem(problem, observed, source, kind, available=None, timestamp=None, digest=None):
        identifier = _problem(problem)
        if identifier is None:
            quality['problem_rows_without_key'] += 1
        rating, tags = problem.get('rating'), problem.get('tags')
        if rating is not None and (type(rating) is not int or rating < 0):
            raise ValueError('invalid problem rating')
        if tags is not None and (not isinstance(tags, list) or any(not isinstance(t, str) for t in tags)):
            raise ValueError('invalid problem tags')
        tables['problem_versions'].append(dict(problem_id=identifier, contest_id=problem.get('contestId'),
            problem_index=problem.get('index'), name=problem.get('name'), rating=rating, tags=tags,
            available_time=available, observed_time=observed, source_kind=kind,
            snapshot_timestamp=timestamp, cdx_digest=digest, source_reference=source,
            missing_fields=_json([k for k, v in {'problem_id': identifier, 'rating': rating, 'tags': tags}.items() if v is None])))

    # Validate every stored response, including unused endpoints/error responses.
    for request in report['requests']:
        source = (manifest_path.parent / request['raw_path']).resolve()
        if not source.is_relative_to((manifest_path.parent / 'responses').resolve()):
            raise ValueError('raw response path escapes responses directory')
        compressed = source.read_bytes()
        if _sha(compressed) != request['sha256']:
            raise ValueError('raw checksum mismatch')
        body = gzip.decompress(compressed)
        if _sha(body) != request['body_sha256']:
            raise ValueError('raw body checksum mismatch')
        sources.append({'path': str(source), 'sha256': _sha(compressed), 'body_sha256': _sha(body),
                        'request_id': request['request_id']})
        if request['outcome'] != 'ok':
            quality['unsuccessful_requests'] += 1
            continue
        payload = json.loads(body)
        if payload.get('status') != 'OK':
            raise ValueError('successful request has non-OK envelope')
        observed = utc_datetime(request['received_at'], 'received_at').isoformat()
        result, method = payload['result'], request['method']
        reference = str(source)
        if method in {'user.status', 'user.rating'}:
            handle = request['params']['handle']
            if handle not in report['users']:
                raise ValueError('response handle outside collected cohort')
            user_id = _user(handle)
            alias_key = (user_id, request['request_id'])
            if alias_key not in seen_aliases:
                tables['user_aliases'].append(dict(user_id=user_id, handle=handle, observed_time=observed,
                    request_id=request['request_id'], source_reference=reference))
                seen_aliases.add(alias_key)
        if method == 'user.status':
            for sub in result:
                quality['submission_rows_read'] += 1
                sid = sub.get('id')
                if type(sid) is not int or sid <= 0:
                    raise ValueError('submission ID required for deduplication')
                submission_ids.add(sid)
                user_submission_ids[handle].add(sid)
                content_hash = _sha(_json(sub).encode())
                version = _sha(_json([sid, observed, content_hash]).encode())
                author = sub.get('author') or {}
                members = author.get('members')
                is_team = (True if author.get('teamId') is not None else
                           len(members) > 1 if isinstance(members, list) and members else None)
                ptype = author.get('participantType')
                event = _time(sub.get('creationTimeSeconds'))
                problem_id = _problem(sub.get('problem') or {})
                missing = [key for key, value in dict(problem_id=problem_id, event_time=event,
                    verdict=sub.get('verdict'), participant_type=ptype, is_team=is_team).items() if value is None]
                if version not in seen_versions:
                    tables['submission_versions'].append(dict(submission_id=sid, version_id=version,
                        problem_id=problem_id, event_time=event, observed_time=observed, available_time=None,
                        verdict=sub.get('verdict'), participant_type=ptype, is_team=is_team,
                        team_id=author.get('teamId'), ghost=author.get('ghost'),
                        member_ids=[_user(m['handle']) for m in (members or []) if m.get('handle')],
                        train_eligible_type=(is_team is False and author.get('ghost') is not True
                                             and ptype in {'CONTESTANT', 'PRACTICE'}),
                        missing_fields=_json(missing), payload_sha256=content_hash))
                    seen_versions.add(version)
                key = (user_id, version, request['request_id'])
                if key in seen_observations:
                    quality['duplicate_observations'] += 1
                    continue
                seen_observations.add(key)
                attribution = any(m.get('handle', '').casefold() == handle.casefold() for m in (members or []))
                tables['submission_observations'].append(dict(user_id=user_id, submission_id=sid,
                    version_id=version, observed_time=observed, request_id=request['request_id'],
                    source_reference=reference, attribution_verified=attribution))
        elif method == 'problemset.problems':
            for problem in result['problems']:
                add_problem(problem, observed, reference, 'current_api')
        elif method == 'contest.list':
            for contest in result:
                tables['contest_versions'].append(dict(contest_id=contest['id'], name=contest.get('name'),
                    start_time=_time(contest.get('startTimeSeconds')), duration_seconds=contest.get('durationSeconds'),
                    observed_time=observed, available_time=None, source_reference=reference))
        elif method == 'user.rating':
            for change in result:
                tables['rating_changes'].append(dict(user_id=user_id, contest_id=change['contestId'],
                    event_time=_time(change.get('ratingUpdateTimeSeconds')), old_rating=change.get('oldRating'),
                    new_rating=change.get('newRating'), observed_time=observed, available_time=None,
                    source_reference=reference))

    expected_ids = {sid for u in report['users'].values() for sid in u['observed_ids']}
    if submission_ids != expected_ids:
        raise ValueError('normalized submission IDs differ from completed raw manifest')
    if any(user_submission_ids[handle] != set(user['observed_ids']) for handle, user in report['users'].items()):
        raise ValueError('per-user submission IDs differ from completed raw manifest')
    for snapshot in config['metadata_snapshots']:
        _exact_keys(snapshot, ('path', 'timestamp', 'observed_at', 'cdx_digest', 'stored_sha256', 'body_sha256'), 'metadata snapshot')
        timestamp = datetime.strptime(snapshot['timestamp'], '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
        observed = utc_datetime(snapshot['observed_at'], 'observed_at')
        if timestamp >= cutoff or observed < timestamp:
            raise ValueError('snapshot must precede reference cutoff and observed time')
        if not snapshot['cdx_digest']:
            raise ValueError('CDX digest required')
        source = _path(root, snapshot['path'])
        compressed = source.read_bytes()
        if _sha(compressed) != snapshot['stored_sha256']:
            raise ValueError('archive checksum mismatch')
        body = _decoded(compressed)
        if _sha(body) != snapshot['body_sha256']:
            raise ValueError('archive decoded body checksum mismatch')
        payload = json.loads(body)
        if payload.get('status') != 'OK':
            raise ValueError('archive must be an OK API envelope')
        sources.append(dict(path=str(source), sha256=_sha(compressed), body_sha256=_sha(body),
                            timestamp=snapshot['timestamp'], cdx_digest=snapshot['cdx_digest']))
        for problem in payload['result']['problems']:
            add_problem(problem, observed.isoformat(), str(source), 'wayback', timestamp.isoformat(),
                        snapshot['timestamp'], snapshot['cdx_digest'])

    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True, check=False)
    code_revision = revision.stdout.strip() if revision.returncode == 0 else 'unversioned-fixture'
    contract = SnapshotManifest(uuid.uuid4().hex, '0.1', config['snapshot_id'], cutoff,
                                {'evidence': config['policy_id'], 'normalization': 'p03-v1'},
                                _sha(policy_path.read_bytes()), code_revision)
    provenance = {str(path.relative_to(root)): _sha(path.read_bytes())
                  for folder, pattern in [('src', '*.py'), ('tests', '*.py'), ('configs', '*.yaml')]
                  for path in sorted((root / folder).rglob(pattern))}
    quality.update(unique_submission_ids=len(submission_ids), users=len(report['users']),
                   submission_versions=len(tables['submission_versions']),
                   submission_observations=len(tables['submission_observations']))
    quality_report = dict(quality)
    quality_report['missing_submission_fields'] = dict(Counter(
        field for row in tables['submission_versions'] for field in json.loads(row['missing_fields'])))
    quality_report['table_counts'] = {name: len(rows) for name, rows in tables.items()}
    output.mkdir(parents=True, exist_ok=False)
    outputs = {}
    # Manifest is written LAST; failed outputs must never be consumed as snapshots.
    with tempfile.TemporaryDirectory(prefix='.working-', dir=output) as working, duckdb.connect() as db:
        for name, schema in SCHEMAS.items():
            temporary = Path(working) / (name + '.jsonl')
            temporary.write_text(''.join(_json(row) + '\n' for row in tables[name]), encoding='utf-8')
            if tables[name]:
                relation = db.read_json(str(temporary), columns=schema, format='newline_delimited')
            else:
                db.execute('CREATE TABLE empty_rows (' + ', '.join(f'"{key}" {kind}' for key, kind in schema.items()) + ')')
                relation = db.table('empty_rows')
            destination = output / (name + '.parquet')
            relation.write_parquet(str(destination))
            if not tables[name]:
                db.execute('DROP TABLE empty_rows')
            outputs[destination.name] = _sha(destination.read_bytes())
    (output / 'quality.json').write_text(_json(quality_report) + '\n', encoding='utf-8')
    outputs['quality.json'] = _sha((output / 'quality.json').read_bytes())
    publication = {'status': 'complete', 'artifact_kind': 'normalized_observations_not_as_of',
        'contract': contract.to_dict(), 'created_at': datetime.now(timezone.utc).isoformat(),
        'raw_manifest_id': raw.manifest_id, 'raw_sources': sources,
        'policy_path': str(policy_path), 'policy': config, 'source_checksums': provenance,
        'lockfile_sha256': _sha((root / 'uv.lock').read_bytes()) if (root / 'uv.lock').exists() else None,
        'duckdb_version': duckdb.__version__, 'outputs': outputs, 'research_gate': 'PENDING',
        'limitations': ['Contains ALL event times; not safe as profile/trainer/scorer input.',
                       'Reference cutoff is illustrative, not a locked research cutoff.',
                       'Current verdict and participantType do not reconstruct rejudge history.',
                       'Private alias table and raw references must remain local.',
                       'Archive availability denotes snapshot capture, not original metadata publication.']}
    with (output / 'manifest.json').open('x', encoding='utf-8') as stream:
        stream.write(_json(publication) + '\n')
    return contract
