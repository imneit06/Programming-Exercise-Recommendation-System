"""Synthetic fixtures for normalization, never research observations."""

import gzip
import hashlib
import json
from pathlib import Path

import duckdb
import pytest

from pers.data.datasets import prepare


def sha(body):
    return hashlib.sha256(body).hexdigest()


def rows(config, table):
    path = Path(config['output_root']) / config['snapshot_id'] / (table + '.parquet')
    with duckdb.connect() as db:
        # JSON projection preserves UTC offsets without DuckDB's optional pytz
        # adapter for Python datetime objects. No extra runtime dependency.
        result = db.execute('SELECT to_json(t) FROM read_parquet(?) t', [str(path)])
        return [json.loads(row[0]) for row in result.fetchall()]


def test_normalization_preserves_verdict_versions_and_deduplicates(inputs):
    config, _, save = inputs
    result = prepare(save())
    versions = rows(config, 'submission_versions')
    assert len(versions) == 2
    assert {v['verdict'] for v in versions} == {'OK', 'WRONG_ANSWER'}
    assert all(v['available_time'] is None for v in versions)
    assert all(v['event_time'] != v['observed_time'] for v in versions)
    assert len(rows(config, 'submission_observations')) == 2
    assert result.policy_versions['evidence'] == 'temporal-evidence-v1'
    quality = json.loads((Path(config['output_root']) / 'fixture' / 'quality.json').read_text())
    assert quality['submission_rows_read'] == 3
    assert quality['duplicate_observations'] == 1
    assert quality['unique_submission_ids'] == 1


def test_normalization_streams_staging_rows_under_small_write_budget(inputs,monkeypatch):
    config,_,save=inputs
    original=Path.write_text
    def limited_write(path,data,*args,**kwargs):
        if path.suffix=='.jsonl' and len(data)>128:
            raise MemoryError('fixture bulk staging write exceeds budget')
        return original(path,data,*args,**kwargs)
    monkeypatch.setattr(Path,'write_text',limited_write)
    prepare(save())
    assert len(rows(config,'submission_versions'))==2
    assert len(rows(config,'submission_observations'))==2


def test_historical_metadata_is_distinct_from_current_catalog(inputs):
    config, _, save = inputs
    prepare(save())
    metadata = rows(config, 'problem_versions')
    assert {m['rating'] for m in metadata} == {1200, 3000}
    archived = [m for m in metadata if m['source_kind'] == 'wayback'][0]
    assert archived['available_time'].startswith('2024-')
    assert archived['observed_time'].startswith('2026-')
    current = [m for m in metadata if m['source_kind'] == 'current_api'][0]
    assert current['available_time'] is None


def test_team_attribution_uses_request_user_and_keeps_all_types(inputs):
    config, manifest, save = inputs
    record = manifest['requests'][0]
    raw = Path(config['raw_manifest']).parent / record['raw_path']
    payload = json.loads(gzip.decompress(raw.read_bytes()))
    sub = payload['result'][0]
    sub['author'] = {'participantType': 'VIRTUAL', 'teamId': 42,
                     'members': [{'handle': 'Bob'}, {'handle': 'Alice'}]}
    payload['result'] = [sub]
    body = json.dumps(payload).encode()
    raw.write_bytes(gzip.compress(body))
    record.update(sha256=sha(raw.read_bytes()), body_sha256=sha(body))
    prepare(save())
    team = [v for v in rows(config, 'submission_versions') if v['is_team']][0]
    assert team['participant_type'] == 'VIRTUAL'
    assert team['train_eligible_type'] is False
    aliases = rows(config, 'user_aliases')
    assert {v['handle'] for v in aliases} == {'Alice'}
    assert all(v['user_id'] == aliases[0]['user_id'] for v in rows(config, 'submission_observations'))


def test_missing_fields_remain_missing(inputs):
    config, manifest, save = inputs
    record = manifest['requests'][0]
    raw = Path(config['raw_manifest']).parent / record['raw_path']
    body = json.dumps({'status': 'OK', 'result': [{'id': 1}]}).encode()
    raw.write_bytes(gzip.compress(body))
    record.update(sha256=sha(raw.read_bytes()), body_sha256=sha(body))
    prepare(save())
    incomplete = [v for v in rows(config, 'submission_versions') if v['verdict'] is None][0]
    assert incomplete['problem_id'] is None
    assert incomplete['is_team'] is None
    assert 'event_time' in json.loads(incomplete['missing_fields'])
    assert not incomplete['train_eligible_type']


@pytest.mark.parametrize('failure', ['raw_hash', 'body_hash', 'archive_hash', 'archive_body', 'escape', 'partial', 'future_snapshot', 'unknown_policy'])
def test_invalid_sources_fail_before_publishing(inputs, failure):
    config, manifest, save = inputs
    if failure == 'raw_hash':
        manifest['requests'][0]['sha256'] = '0' * 64
    elif failure == 'body_hash':
        manifest['requests'][0]['body_sha256'] = '0' * 64
    elif failure == 'archive_hash':
        config['metadata_snapshots'][0]['stored_sha256'] = '0' * 64
    elif failure == 'archive_body':
        config['metadata_snapshots'][0]['body_sha256'] = '0' * 64
    elif failure == 'escape':
        manifest['requests'][0]['raw_path'] = '../manifest.json'
    elif failure == 'partial':
        manifest['status'] = 'partial'
    elif failure == 'future_snapshot':
        config['metadata_snapshots'][0]['timestamp'] = '20251116133254'
    else:
        config['policy_id'] = 'unreviewed-policy'
    with pytest.raises(ValueError):
        prepare(save())
    assert not (Path(config['output_root']) / 'fixture' / 'manifest.json').exists()


def test_completed_snapshot_is_immutable(inputs):
    config, _, save = inputs
    prepare(save())
    path = Path(config['output_root']) / 'fixture' / 'manifest.json'
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        prepare(save())
    assert path.read_bytes() == original


def test_prepare_cli(inputs):
    from pers.cli import main
    _, _, save = inputs
    assert main(['prepare', '--config', str(save())]) == 0


def test_each_user_history_must_match_manifest_not_just_global_union(inputs):
    _, manifest, save = inputs
    manifest['users']['Bob'] = {'status': 'complete', 'observed_ids': []}
    manifest['requests'][1]['params']['handle'] = 'Bob'
    with pytest.raises(ValueError, match='per-user'):
        prepare(save())
