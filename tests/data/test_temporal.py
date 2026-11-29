"""Synthetic temporal invariants. These fixtures are not evaluation labels."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import duckdb
import pytest
import yaml

from pers.core.contracts import SnapshotManifest
from pers.data.datasets import SCHEMAS
from pers.data.temporal import build_as_of, prepare_as_of


CUTOFF = datetime(2025, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def source(tmp_path):
    normalized = tmp_path / 'normalized'
    normalized.mkdir()
    contract = SnapshotManifest('fixture-manifest', '0.1', 'fixture-snapshot', CUTOFF,
                                {'evidence': 'temporal-evidence-v1', 'normalization': 'p03-v1'}, 'a'*64, 'fixture')
    tables = {name: [] for name in SCHEMAS}
    for timestamp, rating in [('20240101000000', 1000), ('20241116000000', 1200)]:
        tables['problem_versions'].append(dict(problem_id='10/A', contest_id=10, problem_index='A',
            rating=rating, tags=['dp'], available_time='2024-01-01T00:00:00Z' if rating == 1000 else '2024-11-16T00:00:00Z',
            observed_time='2026-01-01T00:00:00Z', source_kind='wayback', snapshot_timestamp=timestamp,
            cdx_digest='FIXTURE-'+timestamp, source_reference='fixture-archive-'+timestamp))
    tables['problem_versions'].append(dict(problem_id='10/B', contest_id=10, problem_index='B', rating=3000,
        tags=['greedy'], observed_time='2026-01-01T00:00:00Z', source_kind='current_api', source_reference='current'))
    tables['contest_versions'] = [dict(contest_id=10, start_time='2024-01-01T00:00:00Z', duration_seconds=7200,
                                        observed_time='2026-01-01T00:00:00Z', source_reference='fixture-contests')]

    def event(sid, observed='2026-01-01T00:00:00Z', verdict='OK', event_time='2024-12-01T00:00:00Z', **extra):
        version = f'{sid}-{observed}-{verdict}'
        row = dict(submission_id=sid, version_id=version, problem_id='10/A', event_time=event_time,
                   observed_time=observed, verdict=verdict, participant_type='PRACTICE', is_team=False,
                   ghost=False, train_eligible_type=True, member_ids=['u_fixture'])
        row.update(extra)
        tables['submission_versions'].append(row)
        tables['submission_observations'].append(dict(user_id='u_fixture', submission_id=sid, version_id=version,
            observed_time=observed, request_id=version, source_reference='fixture-request', attribution_verified=True))
    event(1)
    config = dict(schema_version='0.1', policy_id='temporal-evidence-v1',
                  normalized_manifest=str(normalized/'manifest.json'), output_root=str(tmp_path/'asof'),
                  view_id='fixture-view', cutoff='2025-01-01T00:00:00Z', observed_through='2026-01-02T00:00:00Z')
    path = tmp_path / 'temporal.yaml'

    def save():
        outputs = {}
        with duckdb.connect() as db:
            for name, schema in SCHEMAS.items():
                rows = [{key: row.get(key) for key in schema} for row in tables[name]]
                if rows:
                    temp = tmp_path / (name+'.jsonl')
                    temp.write_text(''.join(json.dumps(row)+'\n' for row in rows))
                    relation = db.read_json(str(temp), columns=schema, format='newline_delimited')
                else:
                    db.execute('CREATE TABLE empty_table (' + ','.join(f'"{k}" {v}' for k,v in schema.items()) + ')')
                    relation = db.table('empty_table')
                dest = normalized/(name+'.parquet')
                relation.write_parquet(str(dest))
                if not rows:
                    db.execute('DROP TABLE empty_table')
                outputs[dest.name] = hashlib.sha256(dest.read_bytes()).hexdigest()
        (normalized/'quality.json').write_text('{}')
        outputs['quality.json'] = hashlib.sha256(b'{}').hexdigest()
        publication = dict(status='complete', artifact_kind='normalized_observations_not_as_of',
                           contract=contract.to_dict(), outputs=outputs,
                           policy={'metadata_snapshots': [dict(timestamp=t, cdx_digest='FIXTURE-'+t,
                                      path='fixture-archive-'+t) for t in ['20240101000000','20241116000000']]})
        (normalized/'manifest.json').write_text(json.dumps(publication))
        path.write_text(yaml.safe_dump(config))
        return path
    save()
    return contract, config, tables, event, save


def read(view, name):
    with duckdb.connect() as db:
        return [json.loads(row[0]) for row in db.execute('SELECT to_json(t) FROM read_parquet(?) t', [str(view.views[name])]).fetchall()]


def test_future_metadata_is_not_backdated(source):
    contract, _, _, _, save = source
    view, audit = build_as_of(contract, CUTOFF, save())
    assert [p['problem_id'] for p in read(view, 'problems')] == ['10/A']
    assert read(view, 'problems')[0]['rating'] == 1200
    report = json.loads(audit.report_path.read_text())
    assert report['metadata']['current_api_rows_not_used'] == 1
    assert 'labels' not in view.views


def test_event_sort_does_not_hold_the_normalized_join_open(source, monkeypatch):
    from pers.data import temporal

    contract, _, _, _, save = source
    query_rows = temporal._query_rows
    event_plans = []

    def inspect_plan(db, query, parameters=None):
        if 'FROM event_input' in query and 'ORDER BY' in query:
            plan = db.execute('EXPLAIN '+query, parameters or []).fetchall()
            event_plans.append(' '.join(text for _, text in plan))
        yield from query_rows(db, query, parameters)

    monkeypatch.setattr(temporal, '_query_rows', inspect_plan)
    view, _ = build_as_of(contract, CUTOFF, save())
    assert len(read(view, 'events')) == 1
    assert len(event_plans) == 1
    assert 'JOIN' not in event_plans[0]


def test_metadata_comes_from_latest_snapshot_before_cutoff(source):
    contract, _, tables, _, save = source
    tables['problem_versions'].append(dict(tables['problem_versions'][0], problem_id='10/C', problem_index='C'))
    view, _ = build_as_of(contract, CUTOFF, save())
    assert {r['problem_id'] for r in read(view, 'problems')} == {'10/A'}


def test_snapshot_after_cutoff_is_rejected(source):
    contract, config, _, _, save = source
    config['cutoff'] = '2023-01-01T00:00:00Z'
    with pytest.raises(ValueError, match='snapshot'):
        build_as_of(contract, datetime(2023,1,1,tzinfo=timezone.utc), save())


def test_rejudged_verdict_does_not_rewrite_history(source):
    contract, _, _, event, save = source
    event(1, observed='2024-12-02T00:00:00Z', verdict='WRONG_ANSWER')
    view, _ = build_as_of(contract, CUTOFF, save())
    rows = read(view, 'events')
    assert len(rows) == 1 and rows[0]['verdict'] == 'WRONG_ANSWER'
    assert rows[0]['verdict_basis'] == 'observed_before_cutoff'


def test_appending_future_events_preserves_as_of_view(source):
    contract, config, _, event, save = source
    first, _ = build_as_of(contract, CUTOFF, save())
    expected = read(first, 'events')
    event(2, event_time='2025-01-01T00:00:00Z')
    event(3, event_time='2025-02-01T00:00:00Z')
    event(1, observed='2026-02-01T00:00:00Z', verdict='WRONG_ANSWER')
    config['view_id'] = 'second-view'
    second, _ = build_as_of(contract, CUTOFF, save())
    assert read(second, 'events') == expected


def test_current_verdict_proxy_is_explicit_not_backdated(source):
    contract, _, _, _, save = source
    view, audit = build_as_of(contract, CUTOFF, save())
    event = read(view, 'events')[0]
    assert event['verdict_basis'] == 'current_observation_proxy'
    assert event['available_time'] is None
    assert event['observed_time'].startswith('2026-')
    assert json.loads(audit.report_path.read_text())['events']['proxy_verdict_events'] == 1


def test_team_and_other_types_are_retained_but_not_training(source):
    contract, _, _, event, save = source
    event(2, is_team=True, participant_type='CONTESTANT')
    event(3, participant_type='VIRTUAL')
    event(4, verdict='SKIPPED')
    view, _ = build_as_of(contract, CUTOFF, save())
    rows = {r['submission_id']: r for r in read(view, 'events')}
    assert not rows[2]['train_activity_eligible']
    assert not rows[3]['train_activity_eligible']
    assert rows[4]['verdict'] == 'SKIPPED'
    assert len(rows) == 4


def test_unverified_attribution_is_excluded_and_audited(source):
    contract, _, tables, _, save = source
    tables['submission_observations'][0]['attribution_verified'] = False
    view, audit = build_as_of(contract, CUTOFF, save())
    assert read(view, 'events') == []
    assert json.loads(audit.report_path.read_text())['event_exclusions']['unverified_attribution'] == 1


def test_utc_and_cutoff_must_match_config(source):
    contract, _, _, _, save = source
    with pytest.raises(ValueError):
        build_as_of(contract, datetime(2025,1,1), save())
    with pytest.raises(ValueError):
        build_as_of(contract, datetime(2024,1,1,tzinfo=timezone.utc), save())


def test_tampered_snapshot_cannot_publish(source):
    _, config, _, _, save = source
    path = save()
    manifest = Path(config['normalized_manifest'])
    (manifest.parent/'submission_versions.parquet').write_bytes(b'broken')
    with pytest.raises(ValueError, match='checksum'):
        prepare_as_of(path)
    assert not (Path(config['output_root'])/config['view_id']/'manifest.json').exists()


def test_completed_view_is_immutable(source):
    contract, _, _, _, save = source
    view, audit = build_as_of(contract, CUTOFF, save())
    before = audit.report_path.read_bytes()
    with pytest.raises(FileExistsError):
        build_as_of(contract, CUTOFF, save())
    assert audit.report_path.read_bytes() == before


def test_temporal_cli(source):
    from pers.cli import main
    _, _, _, _, save = source
    assert main(['prepare', '--config', str(save()), '--as-of']) == 0


@pytest.mark.parametrize('fraction', ['1', '12', '1234', '12345'])
def test_duckdb_fractional_seconds_are_read_as_utc(source, fraction):
    contract, _, _, event, save = source
    event(2, observed=f'2026-01-01T00:00:00.{fraction}Z')
    view, _ = build_as_of(contract, CUTOFF, save())
    assert len(read(view, 'events')) == 2


def test_observation_exactly_at_cutoff_is_not_historically_available(source):
    contract, _, _, event, save = source
    event(1, observed='2025-01-01T00:00:00Z', verdict='WRONG_ANSWER')
    view, _ = build_as_of(contract, CUTOFF, save())
    selected = read(view, 'events')[0]
    assert selected['verdict'] == 'OK'
    assert selected['verdict_basis'] == 'current_observation_proxy'


def test_calendar_observation_exactly_at_cutoff_uses_proxy_branch(source):
    contract, _, tables, _, save = source
    tables['contest_versions'].append(dict(tables['contest_versions'][0],
        observed_time='2025-01-01T00:00:00Z', duration_seconds=3600))
    view, _ = build_as_of(contract, CUTOFF, save())
    calendar = read(view, 'contests')[0]
    assert calendar['duration_seconds'] == 7200
    assert calendar['calendar_basis'] == 'current_calendar_proxy'
def test_asof_does_not_materialize_full_submission_tables_in_python(source,monkeypatch):
    from pers.data import temporal
    _,_,_,_,save=source
    original=temporal._rows
    def small_tables_only(db,path):
        if path.stem.startswith('submission_'):
            raise MemoryError('fixture full-history materialization exceeds memory budget')
        return original(db,path)
    monkeypatch.setattr(temporal,'_rows',small_tables_only)
    view,audit=temporal.prepare_as_of(save())
    assert view.view_id=='fixture-view'
    assert json.loads(audit.report_path.read_text())['events']['retained_user_submission_events']==1
