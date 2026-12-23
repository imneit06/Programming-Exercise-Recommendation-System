"""Publish chronological split features and evaluator-only holdouts."""

from collections import defaultdict
from datetime import timezone
import json
from pathlib import Path
import shutil
from statistics import median
from tempfile import TemporaryDirectory

import duckdb

from pers.core.paths import record_path
from pers.core.provenance import _digest, _environment
from pers.experiments.analysis.per_user_ac_audit import chronological_partition, coverage
from pers.experiments.random_ac.preparation import (
    BENCHMARK_KINDS, CHRONOLOGICAL_POLICY as POLICY, FEATURE_KINDS, STAGES, _manifest, _verified_file, write_json,
)
from pers.recommendation.candidates import load_as_of


def _read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _first_accepted(db):
    accepted = {}
    cursor = db.execute('''SELECT user_id, problem_id,
        min(event_time) AT TIME ZONE 'UTC' AS first_any,
        (min(event_time) FILTER (WHERE train_activity_eligible)) AT TIME ZONE 'UTC' AS first_eligible
        FROM catalog_events WHERE verdict = 'OK' GROUP BY user_id, problem_id''')
    while batch := cursor.fetchmany(4096):
        for user, problem, first_any, first_eligible in batch:
            accepted[user, problem] = (first_any.replace(tzinfo=timezone.utc),
                first_eligible.replace(tzinfo=timezone.utc) if first_eligible is not None else None)
    return accepted


def _write_stage(db, destination, stage, users, catalog_size, catalog_view, history, dataset_id,
                 assignment, expected):
    directory = destination / stage
    directory.mkdir()
    keep = sorted(STAGES[stage])
    slots = ','.join('?' for _ in keep)
    db.execute(f'''CREATE OR REPLACE TEMP TABLE boundaries AS
        SELECT user_id, min(first_ac) AS boundary FROM assignment
        WHERE split NOT IN ({slots}) GROUP BY user_id''', keep)
    db.execute(f'''CREATE OR REPLACE TEMP TABLE observed AS
        SELECT e.* FROM catalog_events e
        LEFT JOIN assignment a USING (user_id, problem_id)
        LEFT JOIN boundaries b ON b.user_id = e.user_id
        WHERE (a.split IS NULL OR a.split IN ({slots}))
          AND (b.boundary IS NULL OR e.event_time < b.boundary
               OR (e.event_time = b.boundary AND a.split IS NOT NULL))''', keep)

    # Verify the materialized history against the independently aggregated audit.
    counts = defaultdict(set)
    positives = set()
    for user, problem, eligible in db.execute('''SELECT user_id, problem_id, bool_or(train_activity_eligible)
            FROM observed WHERE verdict='OK' GROUP BY user_id, problem_id''').fetchall():
        counts[user].add(problem)
        if eligible:
            positives.add((user, problem))
    expected_positive = {pair for pair, part in assignment.items() if part in keep}
    if positives != expected_positive:
        raise ValueError(f'{stage} materialized Train AC pairs differ from chronological split')
    candidate_counts = [catalog_size - len(counts[user]) for user in users]
    candidates = dict(min=min(candidate_counts), median=median(candidate_counts),
                      max=max(candidate_counts), total=sum(candidate_counts))
    labels = {user: [] for user in users}
    for (user, problem), part in sorted(assignment.items()):
        if part == stage:
            if problem in counts[user]:
                raise ValueError(f'{stage} chronological label excluded from full candidates')
            labels[user].append(problem)
    if (candidates != expected['candidate_counts']
            or sum(map(len, labels.values())) != expected['labels_in_candidates']
            or sum(bool(problems) for problems in labels.values()) != expected['users_with_labels']):
        raise ValueError(f'{stage} materialized coverage differs from the completed audit')

    db.execute('COPY observed TO ? (FORMAT PARQUET)', [str(directory / 'events.parquet')])
    for name in ('problems', 'contests'):
        shutil.copyfile(catalog_view.views[name], directory / f'{name}.parquet')
    audit = dict(retained_splits=keep, retained_ac_pairs=len(positives), coverage=expected,
                 history_policy='catalog events through each stage boundary; all holdout submissions masked',
                 retained_events=db.execute('SELECT count(*) FROM observed').fetchone()[0])
    write_json(directory / 'split-audit.json', audit)
    write_json(directory / 'manifest.json', dict(status='complete', artifact_kind=FEATURE_KINDS[POLICY],
        protocol_kind=POLICY, view_id=f'{dataset_id}-{stage}', snapshot_id=history.snapshot_id,
        cutoff=history.cutoff.isoformat(), observed_through=history.observed_through.isoformat(),
        policy_versions={**history.policy_versions, 'chronological_mask': POLICY},
        outputs={p.name: _digest(p) for p in directory.iterdir()}))
    label_file = f'{stage}-labels.json'
    write_json(destination / label_file, labels)
    return dict(view=f'{stage}/manifest.json', labels=label_file, audit=audit)


def prepare_dataset(destination, audit_path, reference_path, history_path, catalog_path, config_sha, root, verify):
    if destination.exists():
        raise ValueError('chronological dataset directory already exists')
    _, reference = _manifest(reference_path)
    audit = _read_json(audit_path)
    if (audit.get('status') != 'complete' or audit.get('audit_kind') != POLICY
            or audit['reference_dataset_id'] != reference['dataset_id']):
        raise ValueError('matching complete chronological audit required')
    for path in (reference_path, history_path):
        if audit['inputs'].get(record_path(path, root)) != _digest(path):
            raise ValueError('chronological preparation input differs from the completed audit')
    if _digest(catalog_path) != reference['source_views']['catalog']['sha256']:
        raise ValueError('catalog metadata differs from the published Random AC benchmark')
    history = load_as_of(history_path, include_events=False)
    catalog_view = load_as_of(catalog_path, include_events=False)
    if (history.snapshot_id != audit['snapshot_id'] or catalog_view.snapshot_id != history.snapshot_id
            or history.cutoff.isoformat() != audit['history_before']
            or catalog_view.cutoff.isoformat() != audit['catalog_cutoff']):
        raise ValueError('benchmark snapshot and source boundaries differ from the audit')

    def load_reference(name):
        path = _verified_file(reference_path.parent, reference, name)
        if audit['inputs'].get(record_path(path, root)) != reference['outputs'][name]:
            raise ValueError(f'{name} differs from the completed audit')
        return _read_json(path)

    users, catalog = load_reference('users.json'), load_reference('catalog.json')
    reference_pairs = {(row['user_id'], row['problem_id']): row['split']
                       for row in load_reference('assignments.json')}
    if len(users) != audit['cohort_size'] or len(catalog) != audit['catalog_size']:
        raise ValueError('cohort or catalog size differs from the audit')

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=destination.name + '-', dir=destination.parent) as scratch, duckdb.connect() as db:
        staging = Path(scratch) / 'dataset'
        db.execute('SET threads=1')
        db.execute("SET memory_limit='512MB'")
        db.execute('''CREATE TEMP TABLE catalog_events AS SELECT * FROM read_parquet(?)
                WHERE user_id IN (SELECT unnest(?::VARCHAR[]))
                AND problem_id IN (SELECT unnest(?::VARCHAR[]))''', [str(history.views['events']), users, catalog])
        accepted = _first_accepted(db)
        if coverage(users, catalog, accepted, reference_pairs, history.cutoff) != audit['coverage']:
            raise ValueError('recomputed chronological coverage differs from the completed audit')
        first_train = {pair: first for pair, (_, first) in accepted.items() if first is not None}
        assignment = chronological_partition(first_train, reference_pairs)
        db.execute('''CREATE TEMP TABLE assignment AS SELECT unnest(?::VARCHAR[]) AS user_id,
            unnest(?::VARCHAR[]) AS problem_id, unnest(?::VARCHAR[]) AS split,
            unnest(?::TIMESTAMPTZ[]) AS first_ac''', [
            [user for user, _ in assignment], [problem for _, problem in assignment], list(assignment.values()),
            [first_train[pair].isoformat() for pair in assignment],
        ])
        staging.mkdir()
        write_json(staging / 'users.json', users)
        write_json(staging / 'catalog.json', catalog)
        stages = {stage: _write_stage(db, staging, stage, users, len(catalog), catalog_view, history,
                                    destination.name, assignment, audit['coverage']['stages'][stage])
                  for stage in STAGES}
        verify()
        for view in (history, catalog_view):
            manifest = _read_json(view.views['events'].parent / 'manifest.json')
            if any(_digest(path) != manifest['outputs'][path.name] for path in view.views.values()):
                raise ValueError('source view changed during chronology preparation')
        for name in ('users.json', 'catalog.json', 'assignments.json'):
            _verified_file(reference_path.parent, reference, name)
        write_json(staging / 'manifest.json', dict(status='complete', artifact_kind=BENCHMARK_KINDS[POLICY],
            protocol_kind=POLICY, dataset_id=destination.name, snapshot_id=history.snapshot_id,
            history_before=audit['history_before'], catalog_cutoff=audit['catalog_cutoff'], ratios=audit['ratios'],
            stages=stages, benchmark_config_sha256=config_sha, audit_sha256=_digest(audit_path),
            environment=_environment(root), original_temporal_test_labels_loaded=False,
            label_definition='chronologically held-out personal Contest + Practice Accepted pairs',
            source_views={name: {'path': record_path(path, root), 'sha256': _digest(path)}
                          for name, path in (('history', history_path), ('catalog', catalog_path))},
            reference_benchmark={'path': record_path(reference_path, root), 'sha256': _digest(reference_path)},
            outputs={p.relative_to(staging).as_posix(): _digest(p) for p in staging.rglob('*') if p.is_file()}))
        staging.rename(destination)
    return destination / 'manifest.json'
