"""Exploratory 70/15/15 coverage audit within the existing Validation horizon."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path

import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.temporal import _choose
from pers.evaluation.labels import _config as label_config, _label_reader
from pers.recommendation.candidates import _candidate_catalog, _read_view, load_as_of


def _first_accepted(rows, end):
    by_submission = defaultdict(list)
    uncertain = set()
    for row in rows:
        event = row['event_time']
        if event is not None and utc_datetime(event, 'event_time') >= end:
            continue
        problem = row['problem_id']
        if not problem:
            return None
        if event is None or not row['attribution_verified']:
            uncertain.add(problem)
        else:
            by_submission[row['submission_id']].append(row)

    by_problem = defaultdict(list)
    for versions in by_submission.values():
        if len({(row['problem_id'], row['event_time']) for row in versions}) != 1:
            raise ValueError('conflicting submission identity in audit history')
        row, _ = _choose(versions, end)
        if row['verdict'] is None:
            uncertain.add(row['problem_id'])
        elif row['verdict'] == 'OK':
            by_problem[row['problem_id']].append(row)

    first_accepted = []
    for problem, rows in by_problem.items():
        if problem in uncertain:
            continue
        times = [utc_datetime(row['event_time'], 'event_time') for row in rows]
        first_time = min(times)
        first = [row for row, time in zip(rows, times) if time == first_time]
        row = first[0]
        practice = (len(first) == 1 and row['is_team'] is False
                    and row['ghost'] is not True and row['participant_type'] == 'PRACTICE')
        first_accepted.append((first_time, problem, practice))
    return sorted(first_accepted)


def summarize(user_ids, rows_for_user, evidence, end):
    """Count audit risk and coverage without publishing users, candidates or labels."""
    evidence = sorted(evidence, key=lambda view: view[0])
    evidence_cutoffs = [cutoff for cutoff, _ in evidence]
    if len(set(evidence_cutoffs)) != len(evidence_cutoffs) or any(cutoff >= end for cutoff in evidence_cutoffs):
        raise ValueError('catalog evidence cutoffs must be unique and prior to the audit horizon')
    users = Counter()
    stages = {stage: Counter() for stage in ('train', 'validation', 'test_proxy')}
    months = {stage: Counter() for stage in ('validation', 'test_proxy')}
    for user in user_ids:
        accepted = _first_accepted(rows_for_user(user), end)
        if accepted is None:
            users['unresolved_problem_identity'] += 1
            continue
        count = len(accepted)
        if count < 3:
            users['too_few_pairs'] += 1
            continue
        times = [time for time, _, _ in accepted]
        validation_cutoff = times[count * 70 // 100]
        test_cutoff = times[count * 85 // 100]
        validation_start = bisect_left(times, validation_cutoff)
        test_start = bisect_left(times, test_cutoff)
        if validation_start == 0 or validation_start == test_start:
            users['empty_stage_due_to_ties'] += 1
            continue
        users['eligible'] += 1
        stages['train']['pairs'] += validation_start
        for stage, cutoff, block in (
            ('validation', validation_cutoff, accepted[validation_start:test_start]),
            ('test_proxy', test_cutoff, accepted[test_start:]),
        ):
            months[stage][cutoff.strftime('%Y-%m')] += 1
            totals = stages[stage]
            totals['pairs'] += len(block)
            practice = {problem for _, problem, individual_practice in block if individual_practice}
            totals['practice_first_ac_pairs'] += len(practice)
            evidence_index = bisect_right(evidence_cutoffs, cutoff) - 1
            if evidence_index < 0:
                totals['users_without_prior_view'] += 1
                totals['practice_pairs_without_prior_view'] += len(practice)
                continue
            totals['users_with_prior_view'] += 1
            supported = len(practice & evidence[evidence_index][1])
            totals['pairs_with_catalog_evidence'] += supported
            totals['practice_pairs_without_catalog_evidence'] += len(practice) - supported
            totals['users_with_catalog_evidence'] += int(bool(supported))
    return dict(users=dict(users), stages={name: dict(+counts) for name, counts in stages.items()},
                cutoff_months={name: dict(sorted(counts.items())) for name, counts in months.items()})


def run(config_path):
    config_path = config_path.resolve()
    root = config_root(config_path)
    pins = {}

    def pin(path, expected=None):
        digest = _digest(path)
        if (expected is not None and digest != expected) or (path in pins and pins[path] != digest):
            raise ValueError(f'audit input checksum mismatch: {path}')
        pins[path] = digest
        return path

    def pinned_reference(reference, name):
        return pin(*_reference(root, reference, name))

    config = yaml.safe_load(pin(config_path).read_text(encoding='utf-8'))
    if config['schema_version'] != '0.1' or config['audit_kind'] != 'per-user-temporal-coverage-probe':
        raise ValueError('unsupported audit configuration')
    output = resolve_path(root, config['output'])
    if not output.is_relative_to(root / 'output') or output.exists():
        raise ValueError('audit output must be a new file inside output/')
    protocol = yaml.safe_load(pin(resolve_path(root, config['protocol'])).read_text(encoding='utf-8'))
    end = utc_datetime(protocol['cutoffs']['t_test'], 'existing global Test cutoff')
    freeze = yaml.safe_load(pin(resolve_path(root, config['freeze_inputs'])).read_text(encoding='utf-8'))
    if protocol['state'] != 'locked' or freeze['freeze_id'] != protocol['protocol_version']:
        raise ValueError('matching locked source protocol required')
    cohort_path = pinned_reference(freeze['cohort'], 'frozen cohort')
    user_ids = json.loads(cohort_path.read_text(encoding='utf-8'))['user_ids']
    normalized = pinned_reference(freeze['normalized_manifest'], 'normalized manifest')
    snapshot = SnapshotManifest.from_dict(json.loads(normalized.read_text(encoding='utf-8'))['contract'])
    label_policy = pin(resolve_path(root, config['validation_label_policy']))
    policy, policy_root = label_config(label_policy)
    if (utc_datetime(policy['window_end'], 'Validation end') != end
            or resolve_path(policy_root, policy['normalized_manifest']) != normalized
            or resolve_path(policy_root, policy['as_of_manifest'])
            != pinned_reference(freeze['train_as_of_manifest'], 'frozen Train view')):
        raise ValueError('audit may use only the frozen Validation history')

    evidence = []
    for reference in config['catalog_views']:
        path = pinned_reference(reference, 'catalog view')
        view = load_as_of(path, include_events=False)
        if view.snapshot_id != snapshot.snapshot_id or view.cutoff >= end:
            raise ValueError('catalog must belong to the source snapshot and precede the audit horizon')
        tables = _read_view(view, include_events=False)
        eligible, _, _ = _candidate_catalog(view, tables)
        evidence.append((view.cutoff, set(eligible)))

    for path in source_files():
        pin(path)
    cutoff = utc_datetime(protocol['cutoffs']['t_train'], 'existing Train cutoff')
    with _label_reader(snapshot, cutoff, end, label_policy) as (_, _, reader):
        summary = summarize(user_ids, reader.observed_rows, evidence, end)
        verified_inputs = reader.sources.inputs
    for path, digest in pins.items():
        pin(path, digest)
    if any(path in pins and pins[path] != digest for path, digest in verified_inputs.items()):
        raise ValueError('verified Validation source differs from the initially pinned audit inputs')
    report = dict(audit_kind=config['audit_kind'], source_protocol=protocol['protocol_version'],
                  snapshot_id=snapshot.snapshot_id, history_before=end.isoformat(), cohort_size=len(user_ids),
                  catalog_cutoffs=sorted(cutoff.isoformat() for cutoff, _ in evidence), ratios=[70, 15, 15],
                  summary=summary, environment=_environment(root),
                  inputs={record_path(path, root): digest for path, digest in sorted((pins | verified_inputs).items())})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    print(run(args.config))


if __name__ == '__main__':
    main()
