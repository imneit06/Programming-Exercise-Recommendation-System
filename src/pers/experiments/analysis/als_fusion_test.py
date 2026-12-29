"""Post-hoc Temporal Test of ALS + Difficulty, ALS + Topics + Difficulty and time-aware ALS (h = 180).

The arms were designed after the Test labels had been opened for the published models, so this is not a blind
evaluation and nothing may be tuned from the result. The method code must be that of its Validation run, ALS is refitted
and its top 10 has to equal the published Test run, the other families are read from that run and have to reproduce
their published numbers, and the criteria are the ones declared for Validation. All new rankings are on disk before the
audited labels are opened; if the evaluation then fails, running the same command again reuses them without training.
"""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re

import numpy as np
import yaml

from pers.core.paths import config_root, record_path, resolve_output, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files, source_root
from pers.data.datasets import _exact_keys, _json
from pers.evaluation.metrics import K
from pers.evaluation.temporal_test_audit import _prepare
from pers.experiments.analysis.als_fusion import (COMPARE, FUSIONS, HALF_LIFE, TIMED, _als_hybrid, _fusion_criteria,
                                                  _report, _timed_criteria)
from pers.experiments.analysis.time_bpr_difficulty import _cf_difficulty, _problem_lists
from pers.experiments.analysis.time_bpr_test import _check_reproduced, _levels, _ranked, _read_json
from pers.experiments.analysis.time_bpr_validation import (_bootstrap, _extended_means, _family_means, _groups, _row,
                                                           _summarise)
from pers.experiments.temporal.test_runner import _audit_labels, _write
from pers.models.als import train_als
from pers.models.content import train_content
from pers.models.time_als import train_time_als
from pers.models.time_bpr import first_accept_entries
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import rank_offline

METHOD_SOURCES = ('src/pers/models/als.py', 'src/pers/models/time_als.py', 'src/pers/models/hybrid.py',
                  'src/pers/experiments/analysis/als_fusion.py')
READ_FAMILIES = ('popularity', 'itemknn', 'bpr', 'hybrid', 'cf_difficulty', 'als')
CONFIGS = ('profiles_config', 'content_config', 'hybrid_config', 'additional_cf_config')
CONTRASTS = COMPARE + [(TIMED, 'bpr'), (TIMED, 'cf_difficulty')]


def _runs(path, chunk=1 << 20):
    """Yield (run, rows) of a rankings file one run at a time; parsed as a whole, two such files exhaust the memory."""
    decoder = json.JSONDecoder()
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        buffer = stream.read(chunk).lstrip()
        while not buffer:
            buffer = stream.read(chunk).lstrip()
        if not buffer.startswith('{'):
            raise ValueError(f'{path.name} is not a rankings object')
        buffer = buffer[1:]

        def more():
            nonlocal buffer
            piece = stream.read(max(chunk, len(buffer)))  # doubling keeps the retries linear
            if not piece:
                raise ValueError(f'{path.name} is truncated')
            buffer += piece

        def value():
            nonlocal buffer
            while True:
                buffer = buffer.lstrip(' \t\r\n,:')
                try:
                    found, end = decoder.raw_decode(buffer)
                except json.JSONDecodeError:
                    more()
                    continue
                buffer = buffer[end:]
                return found

        while True:
            buffer = buffer.lstrip(' \t\r\n,')
            if buffer.startswith('}'):
                return
            if not buffer:
                more()
                continue
            run = value()
            yield run, value()


def run_study(config_path) -> Path:
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'audit_config', 'audit_manifest', 'published_test',
                       'validation_run', 'earlier_cohort', 'min_ndcg_change', 'min_ndcg_gain'), 'ALS Test config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid ALS Test config')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    rankings_path, checkpoint = output / 'rankings-top50.json.gz', output / 'scoring.json'
    resumed = checkpoint.is_file() and not (output / 'manifest.json').exists()
    if not output.resolve().is_relative_to(root.resolve()) or (output.exists() and not resumed):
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
    method = {name: _digest(resolve_path(source_root(), name)) for name in METHOD_SOURCES}
    validation = _read_json(pin(data['validation_run'], 'validation run'))
    if (validation['artifact_kind'] != 'als_fusion_validation' or validation['status'] != 'complete'
            or any(validation['source_checksums'].get(name) != sha for name, sha in method.items())):
        raise ValueError('the method differs from its Validation run')

    published_path = pin(data['published_test'], 'published Test run')
    published = _read_json(published_path)
    if published['artifact_kind'] != 'temporal_test_evaluation' or published['status'] != 'complete':
        raise ValueError('a complete published Test run is required')
    published_file = output_of(published_path, published, 'rankings-top50.json.gz')
    summary_file = output_of(published_path, published, 'top-k-summary.json')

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
            != (view.view_id, view.snapshot_id, labels_sha)):
        raise ValueError('published Test run, audit and view must match')
    seeds = lock['fit']['model_seeds']
    configs = {name: pin(lock['fit']['config_refs'][name], name) for name in CONFIGS}
    if published['seeds'] != seeds or any(pins[configs[n]] not in validation['inputs'].values() for n in CONFIGS):
        raise ValueError('seeds or model configs differ from the published and Validation runs')
    earlier = set()
    if data['earlier_cohort'] is not None:
        earlier = set(_read_json(pin(data['earlier_cohort'], 'earlier_cohort'))['user_ids'])

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **code}.items()):
            raise ValueError('input or source checksum mismatch')

    verify()
    environment = _environment(source_root())
    started = datetime.now(timezone.utc).isoformat()
    print(f'Building profiles and candidates for {len(users)} users at the Test cutoff.', flush=True)
    profiles = build_profiles(view, users, configs['profiles_config'])
    candidate_sets = list(build_candidate_sets(view, users))
    candidates = {c.user_id: c for c in candidate_sets}
    entry_users, _, ages, user_index, item_index = first_accept_entries(view)
    counts = np.bincount(entry_users, minlength=len(user_index))
    newest = np.full(len(user_index), np.inf)
    np.minimum.at(newest, entry_users, ages)
    history = {u: int(counts[user_index[u]]) if u in user_index else 0 for u in users}
    age = {u: float(newest[user_index[u]]) if u in user_index else None for u in users}
    warm = set(item_index)

    pinned = {record_path(p, root): sha for p, sha in pins.items()}
    if resumed:
        stored = _read_json(checkpoint)
        if (stored['inputs'], stored['method']) != (pinned, method) or _digest(rankings_path) != stored['rankings']:
            raise ValueError('saved rankings belong to other inputs or method code')
        print('Reusing the saved rankings; nothing is trained.', flush=True)
    else:
        # fail before hours of training if today's code no longer builds the published candidate sets (no labels here)
        stored = _read_json(published_file)
        expected_sets = {row['user_id']: row['candidate_set_id'] for row in next(iter(stored.values()))}
        if {c.user_id: c.candidate_set_id for c in candidate_sets} != expected_sets:
            raise ValueError('candidate sets differ from the published Test run')
        published_als = {seed: {row['user_id']: [item['problem_id'] for item in row['items'][:K]]
                                for row in stored[f'als/seed-{seed}']} for seed in seeds}
        del stored
        content = train_content(view, profiles, configs['content_config'])  # cutoff-only user fallback
        new = {}

        def with_fallback(bundle):
            return replace(bundle, scorer=replace(bundle.scorer, fallback=content.scorer))

        def keep(run, bundle):
            print(f'{run}: scoring; Test labels not loaded.', flush=True)
            new[run] = [dict(user_id=r.user_id, candidate_set_id=r.candidate_set_id,
                             items=[vars(i) for i in r.items])
                        for r in rank_offline(bundle, view, candidate_sets, k=50)]

        for seed in seeds:
            print(f'als/seed-{seed}: training to check it against the published Test run.', flush=True)
            raw = train_als(view, configs['additional_cf_config'], seed)
            again = rank_offline(with_fallback(raw), view, candidate_sets, k=50)
            if _problem_lists([replace(r, items=r.items[:K]) for r in again]) != published_als[seed]:
                raise ValueError('ALS top 10 differs from the published Test run')
            hybrid = _als_hybrid(view, profiles, raw, configs['hybrid_config'])
            keep(f'als_hybrid/seed-{seed}', hybrid)
            keep(f'als_difficulty/seed-{seed}', _cf_difficulty('als_difficulty', hybrid))
        for seed in seeds:
            print(f'{TIMED}/seed-{seed}: training.', flush=True)
            keep(f'{TIMED}/seed-{seed}',
                 with_fallback(train_time_als(view, configs['additional_cf_config'], seed, HALF_LIFE)))
        verify()
        output.mkdir(parents=True)  # not earlier: an interrupted training leaves nothing behind
        _write(rankings_path, new)
        _write(checkpoint, dict(inputs=pinned, method=method, rankings=_digest(rankings_path)))
        new.clear()  # evaluation reads them back from disk, one run at a time

    print('All rankings written. Opening the audited Test labels.', flush=True)
    labels = _audit_labels(audit_dir / 'labels.json.gz', labels_sha, view, end, candidates)['solved']
    positives = {label.user_id: set(label.problem_ids) for label in labels}
    rows, levels, bands, read_names = {}, {}, {}, []
    for source in (rankings_path, published_file):  # one run at a time: all runs together do not fit in memory
        for run, run_rows in _runs(source):
            if source == published_file:
                if run.split('/')[0] not in READ_FAMILIES:
                    continue
                read_names.append(run)
            print(f'Evaluating {run}.', flush=True)
            ranked = _ranked(run_rows)
            report, levels[run] = _levels(ranked, labels, profiles, configs['profiles_config'])
            top = _problem_lists([replace(r, items=r.items[:K]) for r in ranked])
            rows[run] = [_row(u.user_id, u.ndcg, u.recall, u.hit, positives[u.user_id], warm, top[u.user_id])
                         for u in report.users if u.positives]
            bands[run] = {u.user_id: u.band_ratio for u in report.users if u.positives}
    _check_reproduced({'solved': _extended_means({run: levels[run] for run in read_names})},
                      _read_json(summary_file))

    bootstrap = lock['inference']['bootstrap']
    options = dict(samples=bootstrap['resamples'], seed=bootstrap['seed'])
    means = _family_means(rows)
    labelled = sorted(user for user, found in positives.items() if found)
    members_by_group = _groups(labelled, history, age, earlier)
    groups = {name: _summarise(means, members, CONTRASTS, **options) for name, members in members_by_group.items()}
    decisive = 'not_in_earlier_cohort' if earlier else 'all'

    def band_of(family, user):
        values = [by_user[user] for run, by_user in bands.items()
                  if run.startswith(f'{family}/') and by_user[user] is not None]
        return float(np.mean(values)) if values else None

    criteria = {}
    for arm in FUSIONS:
        pairs = [(band_of(arm, u), band_of('als', u)) for u in members_by_group[decisive]]
        gained = np.array([a - b for a, b in pairs if a is not None and b is not None])
        band = _bootstrap(gained, **options) if len(gained) else dict(mean=None, ci95=None)
        criteria[arm] = _fusion_criteria(groups, decisive, arm, band, data['min_ndcg_change'])
    criteria[TIMED] = _timed_criteria(groups, decisive, data['min_ndcg_gain'])
    summary = dict(stage='test', post_hoc=True, published_run_id=published_path.parent.name, half_life=HALF_LIFE,
                   seeds=seeds, groups=groups, extended=_extended_means(levels), criteria=criteria)
    verify()
    lines = _report(summary).split('\n')
    lines[0] = '# ALS + Difficulty và Time-aware ALS, Temporal Test (hậu kiểm)'
    lines[2] = (f"So với `{summary['published_run_id']}`, cùng candidates, nhãn và seeds. **Đánh giá hậu kiểm:** các "
                'nhánh được đề xuất sau khi Test đã mở cho các mô hình đã công bố. Không tuning theo kết quả này.')
    for name, body in (('summary.json', _json(summary) + '\n'), ('per_user.json', _json(dict(runs=rows)) + '\n'),
                       ('report.md', '\n'.join(lines))):
        (output / name).write_bytes(body.encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='als_fusion_test', status='complete', stage='test',
        post_hoc=True, resumed_from_saved_rankings=resumed, started_at=started,
        finished_at=datetime.now(timezone.utc).isoformat(), environment=environment, test_labels_loaded=True,
        future_labels_used_by_trainers=False, refit_cutoff=view.cutoff.isoformat(), window_end=end.isoformat(),
        label_payload_sha256=labels_sha, inputs=pinned,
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
