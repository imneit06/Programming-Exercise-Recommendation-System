"""Build sealed Temporal Test labels under the reviewed G3 plan, without scoring."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import inspect
import json
from pathlib import Path

import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys, _json
from pers.data.run_inputs import _verified_validation
from pers.evaluation.labels import _config, _label_reader
from pers.evaluation.validation_preparation import _payload, _replay_acmsguru_labels
from pers.experiments.analysis.acmsguru_replay import verified_keys
from pers.experiments.analysis.label_evidence_audit import _known_versions, _raw_missing
from pers.recommendation.candidates import build_candidate_sets, load_as_of


def _verify_replay(original, replay, users):
    for manifest in (original, replay):
        if manifest['status'] != 'complete' or manifest['test_labels_loaded'] is not False:
            raise ValueError('completed Validation-only evidence required')
    if original['config'] != dict(replay['config'], run_id=original['config']['run_id']):
        raise ValueError('Validation replay inputs differ')
    if original['identity_replay'] != replay['identity_replay']:
        raise ValueError('Validation replay identity evidence differs')
    for group in ('candidates/', 'solved/', 'attempted/'):
        expected = {n: h for n, h in original['outputs'].items() if n.startswith(group)}
        actual = {n: h for n, h in replay['outputs'].items() if n.startswith(group)}
        if len(expected) != users or expected != actual:
            raise ValueError(f'Validation replay artifacts differ for {group}')


def _review_failures(invalid, positives, coverage, min_coverage, candidates, min_candidates):
    return [reason for failed, reason in (
        (bool(invalid), 'label_outside_cutoff_candidates'),
        (not positives, 'empty_solved'),
        (coverage < min_coverage, 'cutoff_coverage_below_g2_threshold'),
        (candidates < min_candidates, 'cutoff_candidates_below_g2_threshold'),
    ) if failed]


def _prepare(config_path, *, require_new_output=True):
    path = Path(config_path).resolve()
    root = config_root(path)
    pins = {path: _digest(path)}

    def pin(ref, name):
        target, digest = _reference(root, ref, name)
        if _digest(target) != digest:
            raise ValueError(f'{name} checksum mismatch')
        pins[target] = digest
        return target

    cfg = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(cfg, ('g3_lock', 'validation_run', 'validation_replay', 'label_recipe'), 'Test audit config')
    lock_path = pin(cfg['g3_lock'], 'G3 lock')
    lock = yaml.safe_load(lock_path.read_text(encoding='utf-8'))
    if (lock.get('schema_version') != '0.1' or lock.get('status') != 'LOCKED'
            or lock.get('test_labels_loaded_at_review') is not False or not lock.get('approval')):
        raise ValueError('locked pre-Test G3 review required')
    policy = lock['test_identity_policy']
    if (policy['policy_id'] != 'verified-acmsguru-problemset-index-v1'
            or policy['scope'] != 'test_label_construction_and_audit_only'
            or policy['applies_to_training_profiles_scoring_or_candidates'] is not False):
        raise ValueError('unsupported Test identity policy')
    validation_config = pin(cfg['validation_run'], 'Validation run')
    validated, recipe, recipe_root, frozen = _verified_validation(validation_config)
    validation_cfg = yaml.safe_load(validation_config.read_text(encoding='utf-8'))
    if (recipe_root != root or validated.context_id != lock['validation_evidence']['context_id']
            or frozen['cutoffs'] != lock['cutoffs']
            or validation_cfg['frozen_manifest'] != lock['frozen_dataset']
            or recipe['validation_manifest'] != policy['validation_preparation_manifest']
            or recipe['cohort'] != policy['cohort'] or recipe['study_policy'] != lock['study_policy']):
        raise ValueError('G3 lock differs from reviewed dataset and Validation context')
    for key in ('protocol', 'g2_review', 'feasibility_review', 'frozen_dataset', 'study_policy'):
        pin(lock[key], key)
    original = json.loads(pin(recipe['validation_manifest'], 'sealed Validation manifest').read_text(encoding='utf-8'))
    replay = json.loads(pin(cfg['validation_replay'], 'Validation replay').read_text(encoding='utf-8'))
    cohort_path = pin(recipe['cohort'], 'cohort')
    users = tuple(json.loads(cohort_path.read_text(encoding='utf-8'))['user_ids'])
    if users != validated.user_ids or len(set(users)) != len(users) or not users:
        raise ValueError('Test cohort differs from the frozen cohort')
    _verify_replay(original, replay, len(users))
    if replay['identity_replay']['policy'] != policy['policy_id'] or replay['identity_replay']['cohort_sha256'] != recipe['cohort']['sha256']:
        raise ValueError('Validation identity replay policy or cohort mismatch')
    for key, implementation in (('identity_rules_source', verified_keys), ('current_evidence_extractor', _raw_missing)):
        ref = policy[key]
        target = pin(ref, key)
        if (Path(inspect.getfile(implementation)).resolve() != target
                or replay['source_checksums'].get(ref['path']) != ref['sha256']):
            raise ValueError(f'Validation replay does not match the loaded {key}')
    label_path = pin(cfg['label_recipe'], 'Test label recipe')
    labels, label_root = _config(label_path)
    view_path = pin(recipe['test_as_of_manifest'], 'Test cutoff view')
    normalized = pin(recipe['normalized_manifest'], 'normalized manifest')
    end = utc_datetime(lock['cutoffs']['t_end'], 'Test end')
    if (root != label_root or labels['as_of_manifest'] != recipe['test_as_of_manifest']['path']
            or labels['normalized_manifest'] != recipe['normalized_manifest']['path']
            or utc_datetime(labels['window_end'], 'label end') != end):
        raise ValueError('Test label recipe differs from the locked window and inputs')
    view = load_as_of(view_path, include_events=False)
    if (view.cutoff != utc_datetime(lock['cutoffs']['t_test'], 'Test cutoff')
            or view.snapshot_id != validated.as_of.snapshot_id or view.view_id != frozen['split_ids']['test_cutoff']
            or view.observed_through < end):
        raise ValueError('Test view differs from the locked cutoff, snapshot or observation boundary')
    snapshot = SnapshotManifest.from_dict(json.loads(normalized.read_text(encoding='utf-8'))['contract'])
    output = resolve_output(root, Path(labels['output_root']) / labels['run_id'])
    if not output.is_relative_to(root/'output') or (require_new_output and output.exists()):
        raise ValueError('Test audit output must be new and inside output/')
    return root, pins, frozen, view, snapshot, end, users, label_path, lock_path, output


def _build_records(root, frozen, view, snapshot, end, users, label_path, *, label_end=None):
    label_end = end if label_end is None else label_end
    if not view.cutoff < label_end <= end:
        raise ValueError('label window must be contained in the locked Test window')
    records = {}
    totals = {name: Counter() for name in ('solved', 'attempted')}
    exclusions = Counter()
    invalid = resolved = 0
    candidate_counts = []
    coverage = 0.0
    print(f'Opening bounded P10 label audit for {len(users)} users.', flush=True)
    with _label_reader(snapshot, view.cutoff, end, label_path) as (bounded, complete, build):
        if not all(complete.get(uid, False) for uid in users):
            raise ValueError('Test cohort lacks complete observed history; REVIEW_REQUIRED')
        missing = _raw_missing(build.sources, users, bounded, end, root)
        keys = verified_keys(missing, _known_versions(build.sources, missing, bounded, end))
        for index, candidate in enumerate(build_candidate_sets(view, users), 1):
            rows = build.observed_rows(candidate.user_id)
            if label_end < end:
                rows = [row for row in rows if row['event_time'] is None
                        or utc_datetime(row['event_time'], 'label event time') < label_end]
            solved, attempted, count = _replay_acmsguru_labels(rows, candidate, label_end, keys)
            resolved += count
            candidate_counts.append(len(candidate.problem_ids))
            if index == 1 and candidate.counts['catalog']:
                coverage = candidate.counts['global_candidates'] / candidate.counts['catalog']
            exclusions.update(solved.exclusion_reasons.values())
            row = {'solved': _payload(solved), 'attempted': dict(
                user_id=candidate.user_id, candidate_set_id=candidate.candidate_set_id,
                cutoff=view.cutoff.isoformat(), window_end=label_end.isoformat(), **attempted)}
            records[candidate.user_id] = row
            allowed = set(candidate.problem_ids)
            sensitivity = set(candidate.sensitivity_problem_ids)
            for name, label in row.items():
                hits = set(label['problem_ids'])
                sensitivity_hits = set(label['sensitivity_problem_ids'])
                invalid += len(hits - allowed) + len(sensitivity_hits - sensitivity)
                totals[name].update(users_with_labels=int(bool(hits)), positive_pairs=len(hits),
                                    sensitivity_positive_pairs=len(sensitivity_hits))
            if index % 100 == 0:
                print(f'Audited Test users: {index}/{len(users)}', flush=True)
    if set(records) != set(users):
        raise ValueError('Test candidate users differ from frozen cohort; REVIEW_REQUIRED')
    thresholds = frozen['gate_thresholds']
    failures = _review_failures(invalid, totals['solved']['positive_pairs'], coverage,
                                thresholds['coverage_min'], min(candidate_counts), thresholds['candidates_per_user_min'])
    for name in totals:
        totals[name]['users_without_labels'] = len(users) - totals[name]['users_with_labels']
    summary = dict(users=len(users), solved=dict(totals['solved']), attempted=dict(totals['attempted']),
                   resolved_acmsguru_observations=resolved, solved_exclusion_counts=dict(exclusions),
                   candidate_pairs=sum(candidate_counts), minimum_candidates=min(candidate_counts),
                   catalog_coverage=coverage, failures=failures)
    return records, summary


def run(config_path):
    root, pins, frozen, view, snapshot, end, users, label_path, lock_path, output = _prepare(config_path)
    code = {path: _digest(path) for path in source_files()}
    records, summary = _build_records(root, frozen, view, snapshot, end, users, label_path)
    failures = summary['failures']
    for path, digest in {**pins, **code}.items():
        if _digest(path) != digest:
            raise ValueError(f'Test audit input changed during execution: {path.name}')
    output.mkdir(parents=True)
    (output/'summary.json').write_text(_json(summary)+'\n', encoding='utf-8')
    status = 'REVIEW_REQUIRED' if failures else 'complete'
    if not failures:
        (output/'labels.json.gz').write_bytes(gzip.compress((_json(records)+'\n').encode('utf-8'), mtime=0))
    manifest = dict(schema_version='0.1', artifact_kind='temporal_test_label_audit', status=status,
                    stage='test', snapshot_id=view.snapshot_id, view_id=view.view_id,
                    cutoff=view.cutoff.isoformat(), window_end=end.isoformat(),
                    created_at=datetime.now(timezone.utc).isoformat(), test_labels_loaded=True,
                    training_runs=0, g3_lock_sha256=pins[lock_path], environment=_environment(root),
                    inputs={record_path(p, root): h for p, h in pins.items()},
                    source_checksums={record_path(p, root): h for p, h in code.items()},
                    outputs={p.name: _digest(p) for p in output.iterdir()})
    path = output/'manifest.json'
    path.write_text(_json(manifest)+'\n', encoding='utf-8')
    return path, status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    path, status = run(args.config)
    print(f'{status}: {path}', flush=True)
    return int(status != 'complete')


if __name__ == '__main__':
    raise SystemExit(main())
