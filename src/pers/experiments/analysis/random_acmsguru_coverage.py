"""Audit acmsguru coverage opportunities on the existing random Validation split."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from types import SimpleNamespace

import yaml

from pers.core.contracts import utc_datetime
from pers.core.paths import config_root, record_path, resolve_path
from pers.core.provenance import _digest, _reference, source_files
from pers.data.datasets import _exact_keys
from pers.data.sources import read_normalized_sources
from pers.data.temporal import _choose
from pers.experiments.analysis.acmsguru_replay import verified_keys
from pers.experiments.analysis.label_evidence_audit import _known_versions, _raw_missing
from pers.experiments.analysis.temporal_label_audit import _write
from pers.experiments.random_ac.preparation import _manifest, _verified_file


def count_coverage(evidence, known_submission_ids, labels, catalog, cutoff, *, catalog_cutoff=None):
    keys = verified_keys(evidence, known_submission_ids)
    observations = defaultdict(list)
    ratings = defaultdict(set)
    pre_catalog = set()
    problems = set(keys.values())
    for row in evidence:
        key = keys.get((row['submission_id'], row['version_id']))
        if key is None or row['user_id'] not in labels or row['attribution_verified'] is not True:
            continue
        if row['event_time'] is None:
            continue
        when = utc_datetime(row['event_time'], 'event time')
        if when >= cutoff:
            raise ValueError('audit evidence reaches the history cutoff')
        if catalog_cutoff is not None and when < catalog_cutoff:
            pre_catalog.add(key)
        observations[row['user_id'], row['submission_id']].append({**row, 'problem_id': key})
        rating = row['raw_rating']
        if type(rating) is int and rating > 0:
            ratings[key].add(rating)
    pairs = set()
    for (user, _), versions in observations.items():
        if len({(row['problem_id'], row['event_time']) for row in versions}) != 1:
            raise ValueError('conflicting acmsguru submission identity/event time')
        row, _ = _choose(versions, cutoff)
        if row['verdict'] == 'OK' and row['train_eligible_type'] is True:
            pairs.add((user, row['problem_id']))
    rated = {pid for pid, values in ratings.items() if len(values) == 1}
    rated_pairs = {(u, p) for u, p in pairs if p in rated}
    old_users = {u for u in labels if labels[u]}
    ac_users = {u for u, _ in pairs}
    rated_users = {u for u, _ in rated_pairs}
    counts = Counter(p for _, p in pairs)
    details = [dict(problem_id=pid, eligible_ac_users=counts[pid], raw_ratings=sorted(ratings[pid]),
                    has_submission_before_catalog_cutoff=pid in pre_catalog, in_current_catalog=pid in catalog)
               for pid in sorted(problems)]
    summary = dict(
        users=len(labels), baseline_validation_users=len(old_users),
        baseline_validation_pairs=sum(len(values) for values in labels.values()),
        verified_submission_versions=len(keys), verified_submissions=len({sid for sid, _ in keys}),
        verified_problems=len(problems), problems_with_consistent_raw_rating=len(rated),
        problems_with_conflicting_raw_ratings=sum(len(v)>1 for v in ratings.values()),
        problems_without_raw_rating=len(problems)-sum(bool(v) for v in ratings.values()),
        problems_with_submission_before_catalog_cutoff=len(pre_catalog),
        eligible_ac_pairs=len(pairs), eligible_ac_problems=len(counts), eligible_ac_users=len(ac_users),
        eligible_ac_pairs_already_in_catalog=sum(p in catalog for _, p in pairs),
        eligible_ac_pairs_with_consistent_raw_rating=len(rated_pairs),
        currently_unlabelled_users_with_eligible_ac=len(ac_users-old_users),
        currently_unlabelled_users_with_rated_eligible_ac=len(rated_users-old_users))
    return summary, details


def run_audit(config_path):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    config = yaml.safe_load(config_path.read_bytes())
    _exact_keys(config, ('schema_version','random_manifest','normalized_manifest','output'), 'acmsguru audit config')
    if config['schema_version'] != '0.1':
        raise ValueError('unsupported acmsguru audit config')
    output = resolve_path(root, config['output'])
    if output.exists() or not output.is_relative_to(root):
        raise ValueError('audit requires a new output directory inside the workspace')
    pins = {config_path: _digest(config_path)}
    refs = {}
    for name in ('random_manifest','normalized_manifest'):
        path, expected = _reference(root, config[name], name)
        if _digest(path) != expected:
            raise ValueError(f'{name} checksum mismatch')
        refs[name], pins[path] = path, expected
    code = {p: _digest(p) for p in source_files()}
    dataset, manifest = _manifest(refs['random_manifest'])
    cutoff = utc_datetime(manifest['history_before'], 'history cutoff')
    catalog_cutoff = utc_datetime(manifest['catalog_cutoff'], 'catalog cutoff')
    if (cutoff != utc_datetime('2025-07-01T00:00:00Z', 'coverage end')
            or catalog_cutoff != utc_datetime('2025-05-01T00:00:00Z', 'catalog start')
            or manifest['dataset_id'] != 'cf1000-random-ac-v1'
            or manifest['original_temporal_test_labels_loaded'] is not False):
        raise ValueError('audit requires the original cf1000 random Validation scope')

    def read(name):
        p = _verified_file(dataset, manifest, name)
        pins[p] = manifest['outputs'][name]
        return json.loads(p.read_text(encoding='utf-8'))

    users, catalog = read('users.json'), set(read('catalog.json'))
    labels = read('validation-labels.json')
    view = read('validation/manifest.json')
    if (len(users) != 1000 or len(set(users)) != 1000 or set(labels) != set(users)
            or any(len(values) != len(set(values)) or not set(values) <= catalog for values in labels.values())
            or view['view_id'] != manifest['dataset_id']+'-validation'
            or view['snapshot_id'] != manifest['snapshot_id'] or utc_datetime(view['cutoff'], 'view cutoff') != cutoff):
        raise ValueError('Validation labels or feature metadata differ from the pinned split')
    boundary = utc_datetime(view['observed_through'], 'observation boundary')
    sources = read_normalized_sources(refs['normalized_manifest'], root=root, observed_through=boundary)
    if sources.publication['contract']['snapshot_id'] != manifest['snapshot_id']:
        raise ValueError('normalized snapshot differs from random benchmark')
    sources.require_complete_history_at_boundary(boundary)
    if not all(sources.complete.get(u) and sources.observed_until.get(u, catalog_cutoff) >= cutoff for u in users):
        raise ValueError('random cohort history is incomplete at cutoff')
    context = SimpleNamespace(observed_through=boundary)
    print('Checking bounded acmsguru raw evidence and random Validation labels.', flush=True)
    evidence = _raw_missing(sources, users, context, cutoff, root, include_training_evidence=True)
    known = _known_versions(sources, evidence, context, cutoff)
    summary, details = count_coverage(evidence, known, labels, catalog, cutoff, catalog_cutoff=catalog_cutoff)
    summary.update(history_before=cutoff.isoformat(), catalog_cutoff=catalog_cutoff.isoformat(),
                   random_test_labels_loaded=False, temporal_test_labels_loaded=False,
                   scope='descriptive_only_no_catalog_admissions')
    sources.verify_unchanged()
    for p, expected in {**pins, **code}.items():
        if _digest(p) != expected:
            raise ValueError('audit input or source changed')
    output.mkdir(parents=True, exist_ok=False)
    _write(output/'summary.json', summary)
    _write(output/'problem_evidence.json', details)
    _write(output/'manifest.json', dict(status='complete', stage='random_validation', scope=summary['scope'],
        random_test_labels_loaded=False, temporal_test_labels_loaded=False,
        inputs={record_path(p,root):h for p,h in {**pins, **sources.inputs}.items()},
        source_checksums={record_path(p,root):h for p,h in code.items()},
        outputs={p.name:_digest(p) for p in output.iterdir()}))
    return output/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    print(f'Complete: {run_audit(args.config)}')


if __name__ == '__main__':
    main()
