"""Coverage of chronological AC-pair holdout over a published Random AC universe."""

import argparse
from collections import Counter, defaultdict
from datetime import timezone
import json
from pathlib import Path
from statistics import median

import duckdb
import yaml

from pers.core.paths import config_root, record_path, resolve_path
from pers.core.provenance import _digest, _environment, _reference
from pers.experiments.random_ac.preparation import STAGES, _manifest, _verified_file, write_json
from pers.recommendation.candidates import load_as_of

SPLITS = ('train', 'validation', 'test')
POLICY = 'per-user-chronological-ac-pairs-v1'


def chronological_partition(first_eligible, reference):
    """Preserve per-user Random AC split sizes while assigning by (first AC, problem ID)."""
    if set(first_eligible) != set(reference):
        raise ValueError('eligible AC-pair universe differs from the published Random AC benchmark')
    by_user = defaultdict(list)
    counts = defaultdict(Counter)
    for (user, problem), split in reference.items():
        if split not in SPLITS:
            raise ValueError('unknown split in reference assignments')
        by_user[user].append((first_eligible[user, problem], problem))
        counts[user][split] += 1

    assigned = {}
    for user, pairs in by_user.items():
        split_order = (split for split in SPLITS for _ in range(counts[user][split]))
        for (_, problem), split in zip(sorted(pairs), split_order, strict=True):
            assigned[user, problem] = split
    return assigned


def coverage(users, catalog, accepted, reference, history_end):
    """Return aggregate coverage using the stage-observable history and full catalog."""
    first_eligible = {pair: eligible for pair, (_, eligible) in accepted.items() if eligible is not None}
    assignment = chronological_partition(first_eligible, reference)
    by_user = defaultdict(dict)
    for (user, problem), (first_any, first_train) in accepted.items():
        by_user[user][problem] = first_any, first_train, assignment.get((user, problem))
    totals = Counter(assignment.values())
    both = set()
    stages = {}
    for stage, retained in STAGES.items():
        warm_items = {problem for (_, problem), split in assignment.items() if split in retained}
        counts = Counter()
        users_with_labels = set()
        candidate_counts = []
        for user in users:
            pairs = by_user[user]
            visible = {problem for problem, (_, _, split) in pairs.items() if split in retained}
            heldout = [first for _, first, split in pairs.values() if split is not None and split not in retained]
            boundary = min(heldout, default=history_end)
            labels = {problem for problem, (_, _, split) in pairs.items() if split == stage}
            # Hide entire holdout pairs. For a first-AC tie at the boundary, only
            # pairs assigned to a retained split can contribute events at that instant.
            known_accepted = visible | {problem for problem, (first, _, split) in pairs.items()
                                        if split is None and first < boundary}
            if labels & known_accepted:
                raise ValueError('heldout label is excluded from full candidates')
            candidate_counts.append(len(catalog) - len(known_accepted))
            if labels:
                users_with_labels.add(user)
            counts['labels_in_candidates'] += len(labels)
            counts['warm_label_pairs'] += len(labels & warm_items)
            counts['users_with_retained_catalog_ac'] += bool(visible)
            counts['users_with_boundary_tie'] += any(pairs[problem][1] == boundary for problem in visible)
            counts['auxiliary_ac_pairs_outside_observed_history'] += sum(
                split is None and first >= boundary for first, _, split in pairs.values())
        stages[stage] = dict(counts, users_with_labels=len(users_with_labels),
                             users_without_labels=len(users) - len(users_with_labels),
                             warm_catalog_items=len(warm_items), candidate_counts=dict(
                                 min=min(candidate_counts), median=median(candidate_counts),
                                 max=max(candidate_counts), total=sum(candidate_counts)))
        both = users_with_labels if stage == 'validation' else both & users_with_labels
    return dict(pairs_by_split={split: totals[split] for split in SPLITS},
                users_with_both_holdouts=len(both), stages=stages)


def run(config_path):
    config_path = config_path.resolve()
    root = config_root(config_path)
    pins = {config_path: _digest(config_path), Path(__file__).resolve(): _digest(Path(__file__))}
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    required = {'schema_version', 'random_benchmark_manifest', 'history_manifest', 'output'}
    if not isinstance(config, dict) or set(config) != required or config['schema_version'] != '0.1':
        raise ValueError('invalid chronological AC audit config')
    output = resolve_path(root, config['output'])
    if not output.is_relative_to(root / 'output') or output.exists():
        raise ValueError('audit output must be a new file inside output/')

    references = {}
    for name in ('random_benchmark_manifest', 'history_manifest'):
        path, digest = _reference(root, config[name], name)
        if _digest(path) != digest:
            raise ValueError(f'{name} checksum mismatch')
        references[name] = path
        pins[path] = digest
    reference_path = references['random_benchmark_manifest']
    history_path = references['history_manifest']
    directory, previous = _manifest(reference_path)
    if previous['source_views']['history']['sha256'] != pins[history_path] or previous['ratios'] != [70, 15, 15]:
        raise ValueError('audit history and ratios must match the Random AC reference')
    view = load_as_of(history_path, include_events=False)
    if view.snapshot_id != previous['snapshot_id'] or view.cutoff.isoformat() != previous['history_before']:
        raise ValueError('history snapshot or boundary differs from the Random AC reference')
    pins[view.views['events']] = json.loads(history_path.read_text(encoding='utf-8'))['outputs']['events.parquet']

    def reference_data(name):
        path = _verified_file(directory, previous, name)
        pins[path] = previous['outputs'][name]
        return json.loads(path.read_text(encoding='utf-8'))

    users, catalog = reference_data('users.json'), reference_data('catalog.json')
    if not users or not catalog or len(set(users)) != len(users) or len(set(catalog)) != len(catalog):
        raise ValueError('reference cohort and catalog must be unique and nonempty')
    rows = reference_data('assignments.json')
    reference = {(row['user_id'], row['problem_id']): row['split'] for row in rows}
    if len(reference) != len(rows):
        raise ValueError('duplicate reference assignment')
    del rows

    accepted = {}
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        db.execute("SET memory_limit='512MB'")
        cursor = db.execute('''
            SELECT user_id, problem_id, min(event_time) AT TIME ZONE 'UTC' AS first_any,
                (min(event_time) FILTER (WHERE train_activity_eligible)) AT TIME ZONE 'UTC' AS first_eligible
            FROM read_parquet(?) WHERE verdict='OK'
              AND user_id IN (SELECT unnest(?::VARCHAR[]))
              AND problem_id IN (SELECT unnest(?::VARCHAR[]))
            GROUP BY user_id, problem_id
        ''', [str(view.views['events']), users, catalog])
        while batch := cursor.fetchmany(4096):
            for user, problem, first_any, first_eligible in batch:
                accepted[user, problem] = (first_any.replace(tzinfo=timezone.utc),
                    first_eligible.replace(tzinfo=timezone.utc) if first_eligible is not None else None)

    summary = coverage(users, catalog, accepted, reference, view.cutoff)
    if any(summary['pairs_by_split'] != data['audit']['positive_pairs'] for data in previous['stages'].values()):
        raise ValueError('split totals differ from the published Random AC audit')
    if any(_digest(path) != digest for path, digest in pins.items()):
        raise ValueError('chronological AC audit input changed')
    report = dict(status='complete', audit_kind=POLICY, reference_dataset_id=previous['dataset_id'],
                  snapshot_id=view.snapshot_id, catalog_cutoff=previous['catalog_cutoff'],
                  history_before=view.cutoff.isoformat(), cohort_size=len(users), catalog_size=len(catalog),
                  ratios=previous['ratios'], coverage=summary, environment=_environment(root),
                  inputs={record_path(path, root): digest for path, digest in sorted(pins.items())})
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, report)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    print(run(args.config))


if __name__ == '__main__':
    main()
