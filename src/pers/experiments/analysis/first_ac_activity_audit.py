"""Read-only Validation audit: which activity type holds each pair's first Accepted, and where it is lost.

Reproduces the published Validation Solved labels with the same identity replay, then counts how many
extra labels each activity type would add if it were also accepted. No training, scoring or Test labels.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys, _json, _path
from pers.data.temporal import _choose
from pers.evaluation.labels import _config, _label_reader, _labels_from_rows
from pers.evaluation.validation_preparation import _replay_cohort_size
from pers.experiments.analysis.acmsguru_replay import resolve_history, verified_keys
from pers.experiments.analysis.label_evidence_audit import _known_versions, _raw_missing
from pers.recommendation.candidates import build_candidate_sets, load_as_of

PRACTICE = 'PRACTICE'
UNKNOWN = 'UNKNOWN'
AMBIGUOUS = 'AMBIGUOUS_TIME'


def first_ac_types(rows, cutoff):
    """Activity type of each problem's earliest Accepted submission, over the whole observed history."""
    groups = defaultdict(list)
    for row in rows:
        if row['problem_id'] and row['event_time'] is not None and row['attribution_verified']:
            groups[row['submission_id']].append(row)
    earliest = {}
    for versions in groups.values():
        row, _ = _choose(versions, cutoff)
        if row['verdict'] != 'OK':
            continue
        when = utc_datetime(row['event_time'], 'event_time')
        current = earliest.get(row['problem_id'])
        if current is None or when < current[0]:
            earliest[row['problem_id']] = (when, [row])
        elif when == current[0]:
            current[1].append(row)
    return {pid: (AMBIGUOUS if len(found) != 1 else found[0]['participant_type'] or UNKNOWN)
            for pid, (_, found) in earliest.items()}


def _as_practice(rows, kinds):
    return [{**row, 'participant_type': PRACTICE} if row['participant_type'] in kinds else row for row in rows]


def audit_user_rows(rows, candidates, cutoff, end):
    """Practice labels, labels each extra activity type would add, and the funnel outcome per first-AC type."""
    types = first_ac_types(rows, cutoff)
    extra = {t for t in types.values() if t not in {PRACTICE, UNKNOWN, AMBIGUOUS}}
    practice = set(_labels_from_rows(rows, cutoff, end, candidates).problem_ids)
    everything = _labels_from_rows(_as_practice(rows, extra), cutoff, end, candidates)
    allowed = set(everything.problem_ids)
    if not practice <= allowed or any(types.get(pid) != PRACTICE for pid in practice):
        raise ValueError('Practice labels are not a Practice-typed subset of the any-activity labels')
    added = {}
    for kind in sorted(extra):
        found = set(_labels_from_rows(_as_practice(rows, {kind}), cutoff, end, candidates).problem_ids)
        if not practice <= found or any(types.get(pid) != kind for pid in found - practice):
            raise ValueError('activity-specific labels disagree with first-AC types')
        added[kind] = found - practice
    if set().union(*added.values()) != allowed - practice if added else allowed != practice:
        raise ValueError('activity-specific labels do not reconcile with any-activity labels')
    outcomes = Counter()
    for pid, kind in types.items():
        if pid in practice:
            outcome = 'label'
        elif pid in allowed:
            outcome = 'label_if_allowed'
        else:
            outcome = everything.exclusion_reasons.get(pid)
            if outcome is None:
                raise ValueError('first-AC problem has no label outcome')
        outcomes[kind, outcome] += 1
    return dict(practice=practice, added=added, outcomes=outcomes)


def _published(reference):
    manifest_path, digest = reference
    folder = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    summary = json.loads((folder / 'summary.json').read_text(encoding='utf-8'))
    per_user = {row['user_id']: row['solved']
                for row in json.loads((folder / 'per_user.json').read_text(encoding='utf-8'))}
    pins = {manifest_path: digest, folder / 'summary.json': _digest(folder / 'summary.json'),
            folder / 'per_user.json': _digest(folder / 'per_user.json')}
    return manifest, summary, per_user, pins


def run_audit(config_path):
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'label_config', 'cohort', 'published_preparation'),
                'first-AC activity audit config')
    if data['schema_version'] != '0.1' or not isinstance(data['run_id'], str) \
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
        raise ValueError('invalid first-AC activity audit config')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('audit output escapes workspace or already exists')
    refs = {name: _reference(root, data[name], name) for name in ('label_config', 'cohort', 'published_preparation')}
    pins = {path: _digest(path), refs['label_config'][0]: refs['label_config'][1], refs['cohort'][0]: refs['cohort'][1]}
    published, published_summary, published_per_user, published_pins = _published(refs['published_preparation'])
    pins.update(published_pins)
    sources = {p: _digest(p) for p in source_files()}

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
            raise ValueError('audit input/source checksum mismatch')
    verify()
    started = datetime.now(timezone.utc).isoformat()
    environment = _environment(root)
    label_path = refs['label_config'][0]
    config, _ = _config(label_path)
    end = utc_datetime(config['window_end'], 'window_end')
    if end != datetime(2025, 7, 1, tzinfo=timezone.utc):
        raise ValueError('audit is Validation only; window must end 2025-07-01')
    view_path = _path(root, config['as_of_manifest'])
    pins[view_path] = _digest(view_path)
    view = load_as_of(view_path, include_events=False)
    expected_size = _replay_cohort_size(view)
    cohort = json.loads(refs['cohort'][0].read_text(encoding='utf-8'))['user_ids']
    if len(cohort) != expected_size or len(set(cohort)) != len(cohort):
        raise ValueError(f'audit requires {expected_size} distinct cohort users')
    if (published['identity_replay']['cohort_sha256'] != refs['cohort'][1]
            or published_summary['cutoff'] != view.cutoff.isoformat()
            or published_summary['window_end'] != end.isoformat()):
        raise ValueError('published preparation was built on a different cohort or window')
    normalized_path = _path(root, config['normalized_manifest'])
    snapshot = SnapshotManifest.from_dict(json.loads(normalized_path.read_text(encoding='utf-8'))['contract'])

    outcomes = Counter()
    added_labels, added_users = Counter(), Counter()
    practice_labels = practice_users = any_users = resolved_total = 0
    per_user = []
    print('Auditing first-AC activity types; Validation only, no training or Test.', flush=True)
    with _label_reader(snapshot, view.cutoff, end, label_path) as (bounded, complete, build):
        pins.update(build.sources.inputs)
        if not all(complete.get(user, False) for user in cohort):
            raise ValueError('cohort contains users without complete collected histories')
        missing = _raw_missing(build.sources, cohort, bounded, end, root)
        keys = verified_keys(missing, _known_versions(build.sources, missing, bounded, end))
        for index, candidate in enumerate(build_candidate_sets(bounded, cohort), 1):
            rows, resolved = resolve_history(list(build.observed_rows(candidate.user_id)), candidate, keys)
            resolved_total += resolved
            result = audit_user_rows(rows, candidate, view.cutoff, end)
            uid = candidate.user_id
            if len(result['practice']) != published_per_user[uid]:
                raise ValueError('Practice labels differ from the published Validation preparation')
            practice_labels += len(result['practice'])
            practice_users += bool(result['practice'])
            any_users += bool(result['practice'] or any(result['added'].values()))
            outcomes.update(result['outcomes'])
            for kind, found in result['added'].items():
                added_labels[kind] += len(found)
                added_users[kind] += bool(found)
            per_user.append(dict(user_id=uid, practice=len(result['practice']),
                                 added={k: len(v) for k, v in sorted(result['added'].items()) if v}))
            if index % 100 == 0 or index == len(cohort):
                print(f'Audited {index}/{len(cohort)} users; Practice labels match published.', flush=True)
    solved = published_summary['solved']
    if (practice_labels != solved['positive_pairs'] or practice_users != solved['users_with_labels']
            or resolved_total != published['identity_replay']['resolved_observations']):
        raise ValueError('reproduced Validation totals differ from the published preparation')
    verify()
    total_added = sum(added_labels.values())
    table = defaultdict(dict)
    for (kind, outcome), count in sorted(outcomes.items()):
        table[kind][outcome] = count
    summary = dict(users=len(cohort), cutoff=view.cutoff.isoformat(), window_end=end.isoformat(),
        practice_labels=practice_labels, practice_users=practice_users,
        added_labels_by_activity=dict(sorted(added_labels.items())),
        users_with_added_labels_by_activity=dict(sorted(added_users.items())),
        added_labels_all_activities=total_added,
        users_with_labels_any_activity=any_users, newly_labelled_users=any_users - practice_users,
        relative_label_increase=(total_added / practice_labels if practice_labels else None),
        first_ac_outcomes={kind: dict(sorted(row.items())) for kind, row in sorted(table.items())},
        published_reproduced=True, test_labels_loaded=False, labels_or_candidates_changed=False)
    output.mkdir(parents=True)
    (output / 'summary.json').write_bytes((_json(summary) + '\n').encode('utf-8'))
    (output / 'per_user.json').write_bytes((_json(per_user) + '\n').encode('utf-8'))
    reasons = sorted({o for row in table.values() for o in row})
    lines = ['# Audit loại hoạt động của First AC', '',
        'Validation only. Nhãn Practice tái hiện đúng số đã công bố; không đổi candidates, không train, không mở Test.', '',
        '| Chỉ số | Giá trị |', '| --- | ---: |',
        f'| Nhãn Solved (Practice) | {practice_labels} |', f'| User có nhãn (Practice) | {practice_users} |',
        f'| Nhãn thêm nếu nhận mọi loại hoạt động | {total_added} |',
        f'| User có nhãn nếu nhận mọi loại | {any_users} |', f'| User mới có nhãn | {any_users - practice_users} |', '',
        '| Loại hoạt động nếu được nhận | Nhãn thêm | User có nhãn thêm |', '| --- | ---: | ---: |']
    lines += [f'| {kind} | {added_labels[kind]} | {added_users[kind]} |' for kind in sorted(added_labels)]
    lines += ['', '## Phễu theo loại hoạt động của First AC (số cặp user–bài)', '',
        '| Loại hoạt động | ' + ' | '.join(reasons) + ' |', '| --- | ' + ' | '.join('---:' for _ in reasons) + ' |']
    lines += [f'| {kind} | ' + ' | '.join(str(row.get(r, 0)) for r in reasons) + ' |' for kind, row in sorted(table.items())]
    lines += ['', '`label` là nhãn Practice hợp lệ. `label_if_allowed` là cặp sẽ thành nhãn nếu loại hoạt động đó được nhận. '
        'Các cột còn lại là lý do cặp bị loại ở tầng trước đó (catalog, candidates, trước cutoff, mơ hồ).', '']
    (output / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    manifest = dict(status='complete', artifact_kind='validation_first_ac_activity_audit', run_id=data['run_id'],
        started_at=started, finished_at=datetime.now(timezone.utc).isoformat(), test_labels_loaded=False,
        new_training_runs=0, new_scoring_runs=0, main_protocol_unchanged=True, environment=environment,
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in sources.items()},
        outputs={name: _digest(output / name) for name in ('summary.json', 'per_user.json', 'report.md')})
    (output / 'manifest.json').write_bytes((_json(manifest) + '\n').encode('utf-8'))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    summary = run_audit(parser.parse_args().config)
    print(json.dumps({k: v for k, v in summary.items() if k != 'first_ac_outcomes'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
