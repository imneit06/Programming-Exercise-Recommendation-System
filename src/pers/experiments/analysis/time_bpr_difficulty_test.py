"""Post-hoc Temporal Test of time-aware BPR (h = 180) fused with the Difficulty score.

Second post-hoc step: the fusion was chosen after the Test numbers of both of its parts had been seen. Nothing may be
tuned from the result. The method code must be that of its Validation run, the fusion weights are the locked CF +
Difficulty ones, and the criteria are the ones declared for Validation. The retrained time-aware rankings have to equal
those of the earlier time-aware Test run. Published BPR, Hybrid and CF + Difficulty rankings are read, not recomputed,
and have to reproduce their published numbers. All new rankings are on disk before the audited labels are opened.
"""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import math
from pathlib import Path
import re

import numpy as np
import yaml

from pers.core.paths import config_root, record_path, resolve_output, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files, source_root
from pers.data.datasets import _exact_keys, _json
from pers.evaluation.metrics import K
from pers.evaluation.temporal_test_audit import _prepare
from pers.experiments.analysis.time_bpr_difficulty import BASE, FUSED, REFERENCE, _cf_difficulty, _criteria
from pers.experiments.analysis.time_bpr_test import (HALF_LIFE, _check_reproduced, _levels, _ranked, _read_json,
                                                     _report)
from pers.experiments.analysis.time_bpr_validation import (_bootstrap, _extended_means, _family_means, _groups, _row,
                                                           _summarise)
from pers.experiments.temporal.test_runner import _audit_labels, _write
from pers.models.content import train_content
from pers.models.hybrid import train_hybrid
from pers.models.time_bpr import first_accept_entries, train_time_bpr
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import rank_offline

METHOD_SOURCES = ('src/pers/models/time_bpr.py', 'src/pers/models/hybrid.py',
                  'src/pers/experiments/analysis/time_bpr_difficulty.py')
READ_FAMILIES = ('bpr', 'hybrid', REFERENCE)
MIN_NDCG_CHANGE = -0.02


def _order(rankings):
    """{user: ordered problem IDs} of finished rankings."""
    return {r.user_id: [item.problem_id for item in r.items] for r in rankings}


def run_study(config_path) -> Path:
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'audit_config', 'audit_manifest', 'published_test',
                       'validation_run', 'time_bpr_test', 'earlier_cohort'), 'time-aware fusion Test config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid time-aware fusion Test config')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('output escapes workspace or already exists')
    pins = {path: _digest(path)}

    def pin(ref, name):
        target, digest = _reference(root, ref, name)
        if _digest(target) != digest:
            raise ValueError(f'{name} checksum mismatch')
        pins[target] = digest
        return target

    def output_of(manifest_path, manifest, name):
        target = manifest_path.parent / name
        if _digest(target) != manifest['outputs'][name]:
            raise ValueError(f'{name} checksum mismatch')
        pins[target] = manifest['outputs'][name]
        return target

    code = {source: _digest(source) for source in source_files()}
    validation = _read_json(pin(data['validation_run'], 'validation run'))
    if (validation['artifact_kind'] != 'time_bpr_difficulty_validation' or validation['status'] != 'complete'
            or any(validation['source_checksums'].get(name) != _digest(resolve_path(source_root(), name))
                   for name in METHOD_SOURCES)):
        raise ValueError('the method differs from its Validation run')

    published_path = pin(data['published_test'], 'published Test run')
    published = _read_json(published_path)
    earlier_path = pin(data['time_bpr_test'], 'time-aware Test run')
    time_only = _read_json(earlier_path)
    if (published['artifact_kind'] != 'temporal_test_evaluation' or published['status'] != 'complete'
            or time_only['artifact_kind'] != 'time_bpr_test' or time_only['status'] != 'complete'):
        raise ValueError('complete published and time-aware Test runs are required')
    published_file = output_of(published_path, published, 'rankings-top50.json.gz')
    summary_file = output_of(published_path, published, 'top-k-summary.json')
    time_file = output_of(earlier_path, time_only, 'rankings-top50.json.gz')

    audit_config = pin(data['audit_config'], 'audit config')
    audit_path = pin(data['audit_manifest'], 'audit manifest')
    actual_root, inputs, _, view, _, end, users, _, lock_path, audit_dir = _prepare(
        audit_config, require_new_output=False)
    pins.update(inputs)
    lock = yaml.safe_load(lock_path.read_text(encoding='utf-8'))
    audit = _read_json(audit_path)
    labels_sha = audit['outputs']['labels.json.gz']
    if (actual_root != root or audit_path != audit_dir / 'manifest.json' or audit['status'] != 'complete'
            or audit['g3_lock_sha256'] != pins[lock_path]
            or (published['view_id'], published['snapshot_id'], published['label_payload_sha256'])
            != (view.view_id, view.snapshot_id, labels_sha)
            or time_only['label_payload_sha256'] != labels_sha):
        raise ValueError('published Test run, time-aware Test run, audit and view must match')
    seeds = lock['fit']['model_seeds']
    configs = {name: pin(ref, name) for name, ref in lock['fit']['config_refs'].items()}
    earlier = set()
    if data['earlier_cohort'] is not None:
        earlier = set(_read_json(pin(data['earlier_cohort'], 'earlier_cohort'))['user_ids'])

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **code}.items()):
            raise ValueError('input or source checksum mismatch')

    environment = _environment(source_root())
    started = datetime.now(timezone.utc).isoformat()
    print(f'Building profiles and candidates for {len(users)} users at the Test cutoff.', flush=True)
    profiles = build_profiles(view, users, configs['profiles_config'])
    candidate_sets = list(build_candidate_sets(view, users))
    base_rankings = {run: _ranked(rows) for run, rows in _read_json(time_file).items()
                     if run.startswith(f'{BASE}/')}
    expected_sets = {r.user_id: r.candidate_set_id for r in next(iter(base_rankings.values()))}
    if {c.user_id: c.candidate_set_id for c in candidate_sets} != expected_sets:
        raise ValueError('candidate sets differ from the time-aware Test run')
    content = train_content(view, profiles, configs['content_config'])  # cutoff-only user fallback
    entry_users, _, ages, user_index, item_index = first_accept_entries(view)
    counts = np.bincount(entry_users, minlength=len(user_index))
    newest = np.full(len(user_index), np.inf)
    np.minimum.at(newest, entry_users, ages)
    history = {u: int(counts[user_index[u]]) if u in user_index else 0 for u in users}
    age = {u: float(newest[user_index[u]]) if u in user_index else None for u in users}
    warm = set(item_index)

    fused = {}
    for seed in seeds:
        print(f'{BASE}/seed-{seed}: training; Test labels not loaded.', flush=True)
        raw = train_time_bpr(view, configs['bpr_config'], seed, HALF_LIFE)
        print(f'{BASE}/seed-{seed}: scoring to check it against the time-aware Test run.', flush=True)
        again = rank_offline(replace(raw, scorer=replace(raw.scorer, fallback=content.scorer)), view,
                             candidate_sets, k=50)
        if _order(again) != _order(base_rankings[f'{BASE}/seed-{seed}']):
            raise ValueError('retrained rankings differ from the time-aware Test run')
        print(f'{FUSED}/seed-{seed}: scoring.', flush=True)
        bundle = _cf_difficulty(FUSED, train_hybrid(view, profiles, raw, configs['hybrid_config']))
        if not all(math.isclose(a, b, abs_tol=1e-12)
                   for a, b in zip(bundle.scorer.weights, lock['fit']['fusion'][REFERENCE])):
            raise ValueError('fusion weights differ from the locked CF + Difficulty ones')
        fused[f'{FUSED}/seed-{seed}'] = rank_offline(bundle, view, candidate_sets, k=50)
    output.mkdir(parents=True)  # not earlier: an interrupted training leaves nothing behind
    _write(output / 'rankings-top50.json.gz', {run: [
        dict(user_id=r.user_id, candidate_set_id=r.candidate_set_id, items=[vars(i) for i in r.items])
        for r in ranked] for run, ranked in fused.items()})
    verify()

    print('All rankings written. Opening the audited Test labels.', flush=True)
    candidates = {c.user_id: c for c in candidate_sets}
    labels = _audit_labels(audit_dir / 'labels.json.gz', labels_sha, view, end, candidates)
    stored = _read_json(published_file)
    read_names = [run for run in stored if run.split('/')[0] in READ_FAMILIES]
    everything = {**fused, **base_rankings}
    for run in read_names:
        everything[run] = _ranked(stored.pop(run))
    del stored
    positives = {label.user_id: set(label.problem_ids) for label in labels['solved']}

    rows, extended, reproduced, bands = {}, {}, {}, {}
    for truth, branch in labels.items():
        print(f'Evaluating {truth}.', flush=True)
        by_run = {}
        for run, ranked in everything.items():
            report, by_run[run] = _levels(ranked, branch, profiles, configs['profiles_config'])
            if truth == 'solved':
                top = {user: items[:K] for user, items in _order(ranked).items()}
                rows[run] = [_row(u.user_id, u.ndcg, u.recall, u.hit, positives[u.user_id], warm, top[u.user_id])
                             for u in report.users if u.positives]
                bands[run] = {u.user_id: u.band_ratio for u in report.users if u.positives}
        extended[truth] = _extended_means(by_run)
        reproduced[truth] = _extended_means({run: by_run[run] for run in read_names})
    _check_reproduced(reproduced, _read_json(summary_file))

    compare = [(FUSED, other) for other in (BASE, REFERENCE, 'bpr', 'hybrid')]
    bootstrap = lock['inference']['bootstrap']
    options = dict(samples=bootstrap['resamples'], seed=bootstrap['seed'])
    means = _family_means(rows)
    labelled = sorted(user for user, found in positives.items() if found)
    members_by_group = _groups(labelled, history, age, earlier)
    groups = {name: _summarise(means, members, compare, **options) for name, members in members_by_group.items()}

    def band_of(family, user):
        values = [by_user[user] for run, by_user in bands.items()
                  if run.startswith(f'{family}/') and by_user[user] is not None]
        return float(np.mean(values)) if values else None

    pairs = [(band_of(FUSED, u), band_of(BASE, u))
             for u in members_by_group['not_in_earlier_cohort' if earlier else 'all']]
    gained = np.array([a - b for a, b in pairs if a is not None and b is not None])
    band = _bootstrap(gained, **options) if len(gained) else dict(mean=None, ci95=None)
    summary = dict(stage='test', post_hoc=True, published_run=published_path.parent.name, half_life=HALF_LIFE,
                   seeds=seeds, groups=groups, extended=extended,
                   criteria=_criteria(groups, earlier, band, MIN_NDCG_CHANGE),
                   cold_positive_share=sum(len(found - warm) for found in positives.values())
                   / max(1, sum(map(len, positives.values()))))
    verify()
    tables = _report(dict(summary, go=summary['criteria']))
    lines = ['# Time-aware BPR h=180 + Difficulty, Temporal Test (hậu kiểm lần hai)', '',
             f"So với `{summary['published_run']}`, cùng candidates, nhãn và seeds. Đây là **hậu kiểm lần hai**: bản "
             'kết hợp được chọn sau khi đã thấy số Test của cả hai thành phần. Không tuning theo kết quả này.', '',
             '## Tiêu chí đã chốt trên Validation (so với decay_180)', '']
    lines += [f'- {key}: {value}' for key, value in summary['criteria'].items()]
    _write(output / 'summary.json', summary)
    _write(output / 'per_user.json', rows)
    text = '\n'.join(lines) + '\n' + tables[tables.index('\n## all ('):] + '\n'
    (output / 'report.md').write_bytes(text.encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='time_bpr_difficulty_test', status='complete', stage='test',
        post_hoc=True, started_at=started, finished_at=datetime.now(timezone.utc).isoformat(),
        environment=environment, test_labels_loaded=True, future_labels_used_by_trainers=False,
        refit_cutoff=view.cutoff.isoformat(), window_end=end.isoformat(), label_payload_sha256=labels_sha,
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in code.items()},
        outputs={p.name: _digest(p) for p in output.iterdir()})
    (output / 'manifest.json').write_bytes((_json(record) + '\n').encode('utf-8'))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    output = run_study(parser.parse_args().config)
    print((output / 'report.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
