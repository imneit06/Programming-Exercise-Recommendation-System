"""Count candidate and Practice-label coverage for the February or March 2025 cutoff."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path
from pers.core.provenance import _digest, _reference, source_files
from pers.data.datasets import _exact_keys, _path
from pers.evaluation.labels import _config, _label_reader, _labels_from_rows
from pers.experiments.analysis.acmsguru_replay import replay_user, verified_keys
from pers.experiments.analysis.label_evidence_audit import _known_versions, _raw_missing, _selected
from pers.experiments.analysis.temporal_label_audit import _first_rejection, _write
from pers.recommendation.candidates import build_candidate_sets, load_as_of


def check_window(cutoff, end):
    allowed_cutoffs = {datetime(2025, month, 1, tzinfo=timezone.utc) for month in (2, 3)}
    if cutoff not in allowed_cutoffs or end != datetime(2025, 7, 1, tzinfo=timezone.utc):
        raise ValueError('coverage audit requires February 1 or March 1 through (exclusive) July 1, 2025 UTC')


def summarize(rows, counts):
    return {
        'users': len(rows),
        'catalog_problems': counts['catalog'],
        'global_candidates': counts['global_candidates'],
        'candidate_coverage_within_snapshot': (
            counts['global_candidates'] / counts['catalog'] if counts['catalog'] else None),
        'candidate_pairs': sum(row['candidates'] for row in rows),
        'min_candidates_per_user': min(row['candidates'] for row in rows),
        'users_with_labels': sum(row['replayed_labels'] > 0 for row in rows),
        'labels': sum(row['replayed_labels'] for row in rows),
        'users_with_labels_before_identity_replay': sum(row['baseline_labels'] > 0 for row in rows),
        'labels_before_identity_replay': sum(row['baseline_labels'] for row in rows),
        'first_practice_outside_catalog_pairs': sum(row['first_practice_outside_catalog'] for row in rows),
    }


def run_audit(path):
    path = Path(path).resolve()
    root = config_root(path)
    config = yaml.safe_load(path.read_text(encoding='utf-8'))
    fields = ('schema_version', 'cohort', 'label_policy', 'output')
    if isinstance(config, dict) and 'cutoff' in config:
        fields += ('cutoff',)
    _exact_keys(config, fields, 'coverage audit config')
    if config['schema_version'] != '0.1':
        raise ValueError('unsupported coverage audit config')
    refs = {name: _reference(root, config[name], name) for name in ('cohort', 'label_policy')}
    pins = {path: _digest(path), **{file: digest for file, digest in refs.values()}}
    sources = {file: _digest(file) for file in source_files()}

    def verify():
        for file, digest in {**pins, **sources}.items():
            if _digest(file) != digest:
                raise ValueError(f'coverage audit input or source checksum mismatch: {file.name}')

    verify()
    output = _path(root, config['output'])
    if output.exists() or not output.is_relative_to(root):
        raise ValueError('coverage audit requires a new output directory inside the workspace')
    policy_path = refs['label_policy'][0]
    policy, policy_root = _config(policy_path)
    end = utc_datetime(policy['window_end'], 'audit end')
    cutoff = utc_datetime(config.get('cutoff', '2025-03-01T00:00:00Z'), 'audit cutoff')
    check_window(cutoff, end)
    view_path = _path(policy_root, policy['as_of_manifest'])
    pins[view_path] = _digest(view_path)
    view = load_as_of(view_path, include_events=False)
    if view.cutoff != cutoff:
        raise ValueError('coverage audit cutoff does not match as-of view')
    audit_path = view_path.parent / 'temporal-audit.json'
    temporal_audit = json.loads(audit_path.read_text(encoding='utf-8'))
    pins[audit_path] = _digest(audit_path)
    cohort = json.loads(refs['cohort'][0].read_text(encoding='utf-8'))['user_ids']
    if len(cohort) != len(set(cohort)) or len(cohort) != 1000:
        raise ValueError('expected the frozen 1,000-user cohort')
    normalized = _path(policy_root, policy['normalized_manifest'])
    publication = json.loads(normalized.read_text(encoding='utf-8'))
    snapshot = SnapshotManifest.from_dict(publication['contract'])
    rows = []
    counts = None
    with _label_reader(snapshot, cutoff, end, policy_path) as (_, complete, build):
        if not set(cohort) <= {user for user, done in complete.items() if done}:
            raise ValueError('coverage audit cohort lacks complete collected histories')
        missing = _raw_missing(build.sources, cohort, view, end, root)
        keys = verified_keys(missing, _known_versions(build.sources, missing, view, end))
        for candidate in build_candidate_sets(view, cohort):
            if counts is None:
                counts = dict(candidate.counts)
            history = list(build.observed_rows(candidate.user_id))
            baseline = _labels_from_rows(history, cutoff, end, candidate)
            selected = _selected(history, cutoff, end)
            first = {pid for pid, events in selected.items() if _first_rejection(events, cutoff) is None}
            outside = first.difference(candidate.problem_ids, candidate.exclusion_reasons)
            account = replay_user(history, candidate, baseline, keys, first)
            rows.append(dict(account, candidates=len(candidate.problem_ids),
                             first_practice_outside_catalog=len(outside)))
            if len(rows) % 100 == 0:
                print(f'Coverage at {cutoff.date()}: {len(rows)}/{len(cohort)} users', flush=True)
        pins.update(build.sources.inputs)
    if {row['user_id'] for row in rows} != set(cohort) or len(rows) != len(cohort):
        raise ValueError('coverage audit output cohort differs from frozen cohort')
    verify()
    summary = dict(summarize(rows, counts), cutoff=cutoff.isoformat(), window_end=end.isoformat(),
                   snapshot_timestamp=temporal_audit['metadata']['snapshot_timestamp'],
                   snapshot_gap_days=temporal_audit['metadata']['snapshot_gap_seconds'] / 86400,
                   resolved_observations=sum(row['resolved_observations'] for row in rows),
                   test_labels_loaded=False, research_gate='PENDING')
    output.mkdir(parents=True, exist_ok=False)
    _write(output/'summary.json', summary)
    _write(output/'per_user.json', rows)
    _write(output/'manifest.json', dict(
        status='complete', artifact_kind=f'development_{cutoff:%B}'.lower() + '_coverage', research_gate='PENDING',
        test_labels_loaded=False, new_training_runs=0,
        inputs={record_path(file, root): digest for file, digest in pins.items()},
        source_checksums={record_path(file, root): digest for file, digest in sources.items()},
        outputs={file.name: _digest(file) for file in output.iterdir()}))
    return output/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    args = parser.parse_args()
    print(f'Complete: {run_audit(args.config)}')


if __name__ == '__main__':
    main()
