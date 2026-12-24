"""Post-hoc Temporal Test of time-aware BPR (h = 180) beside one published Test run.

The method was designed after the Test labels had been opened for the published models, so this is not a blind
evaluation. The half life is fixed here, the trainer must be the one of the Validation run, and nothing may be tuned
from the result. Model configs, seeds, candidates, labels and the bootstrap plan come from the locked G3 review.
The no-decay control isolates the effect of decay from the effect of using another BPR trainer. All rankings are on
disk before the audited labels are opened, and the published rankings have to reproduce their published numbers.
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

from pers.core.contracts import RankedItem, RankedList
from pers.core.paths import config_root, record_path, resolve_output, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files, source_root
from pers.data.datasets import _exact_keys, _json
from pers.evaluation.metrics import K, evaluate
from pers.evaluation.temporal_test_audit import _prepare
from pers.evaluation.top20 import evaluate_top20, evaluate_top50
from pers.experiments.analysis.time_bpr_validation import (DECISIVE_ARM, EXTENDED_METRICS, _extended_means,
                                                           _family_means, _go, _groups, _row, _summarise)
from pers.experiments.temporal.test_runner import _audit_labels, _write
from pers.models.content import train_content
from pers.models.time_bpr import first_accept_entries, train_recent_popularity, train_time_bpr
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import rank_offline

HALF_LIFE = 180
TRAINER = 'src/pers/models/time_bpr.py'
CONTRASTS = ('control', 'bpr', 'cf_difficulty', 'hybrid', 'itemknn', 'als')


def _read_json(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def _ranked(rows):
    return [RankedList(row['user_id'], row['candidate_set_id'],
                       tuple(RankedItem(**{**item, 'tags': tuple(item['tags'])}) for item in row['items']))
            for row in rows]


def _levels(rankings, labels, profiles, config_path):
    """(top-10 report, {K: {metric: value}}) for one run's top-50 rankings."""
    report = evaluate([replace(r, items=r.items[:K]) for r in rankings], labels, profiles, config_path)
    levels = {'10': {m: getattr(report, m) for m in EXTENDED_METRICS}}
    for k, score in (('20', evaluate_top20), ('50', evaluate_top50)):
        result = score(rankings, labels, profiles, config_path)
        levels[k] = {m: result[m] for m in EXTENDED_METRICS}
    return report, levels


def _check_reproduced(means, published):
    """The evaluator of this run must give the published numbers on the published rankings."""
    for truth, families in means.items():
        for family, levels in families.items():
            for k, values in levels.items():
                for metric, value in values.items():
                    expected = published[truth][family][f'top{k}'][metric]['mean']
                    if (value is None) != (expected is None) or (
                            value is not None and not np.isclose(value, expected, rtol=1e-9, atol=1e-9)):
                        raise ValueError(f'cannot reproduce published {family} {truth} {metric}@{k}')


def _report(summary):
    lines = ['# Time-aware BPR h=180, Temporal Test (hậu kiểm)', '',
             f"So với `{summary['published_run']}`, cùng candidates, nhãn và seeds. **Đánh giá hậu kiểm:** phương "
             'pháp được đề xuất sau khi Test đã mở cho các mô hình đã công bố. Không tuning theo kết quả này.', '',
             '## Tiêu chí GO đã chốt trên Validation, áp lại trên Test (h=180)', '']
    lines += [f'- {key}: {value}' for key, value in summary['go'].items()]
    for name, group in summary['groups'].items():
        lines += ['', f"## {name} ({group['users']} user có nhãn)", '']
        if not group['users']:
            continue
        lines += ['| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |',
                  '| --- | ---: | ---: | ---: | ---: |']
        for family in group['ndcg']:
            values = [group[metric].get(family) for metric in ('ndcg', 'recall', 'hit', 'warm_recall')]
            lines.append(f'| {family} | ' + ' | '.join('—' if v is None else f'{v:.5f}' for v in values) + ' |')
        lines += ['', '| Chênh lệch NDCG@10 | Trung bình | CI 95% |', '| --- | ---: | --- |']
        lines += [f"| {key} | {value['mean']:+.5f} | [{value['ci95'][0]:+.5f}; {value['ci95'][1]:+.5f}] |"
                  for key, value in group['differences'].items()]
    for truth, families in summary['extended'].items():
        lines += ['', f'## Top 10, 20, 50 ({truth})', '',
                  '| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |',
                  '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for family, levels in families.items():
            for k, values in levels.items():
                cells = ['—' if values[m] is None else f'{values[m]:.5f}' for m in EXTENDED_METRICS]
                lines.append(f'| {family} | {k} | ' + ' | '.join(cells) + ' |')
    lines += ['', f"Tỷ lệ nhãn Solved là bài cold: {summary['cold_positive_share']:.3f}."]
    return '\n'.join(lines)


def run_study(config_path) -> Path:
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'audit_config', 'audit_manifest', 'published_test',
                       'validation_run', 'earlier_cohort'), 'time-aware BPR Test config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid time-aware BPR Test config')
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

    code = {source: _digest(source) for source in source_files()}
    validation = _read_json(pin(data['validation_run'], 'validation run'))
    if (validation['artifact_kind'] != 'time_bpr_validation' or validation['status'] != 'complete'
            or validation['source_checksums'].get(TRAINER) != _digest(resolve_path(source_root(), TRAINER))):
        raise ValueError('the trainer differs from the Validation run of this method')

    published_path = pin(data['published_test'], 'published Test run')
    published = _read_json(published_path)
    if published['artifact_kind'] != 'temporal_test_evaluation' or published['status'] != 'complete':
        raise ValueError('a complete published Test run is required')
    outputs = {}
    for name in ('rankings-top50.json.gz', 'per-user-top10.json.gz', 'top-k-summary.json'):
        outputs[name] = published_path.parent / name
        if _digest(outputs[name]) != published['outputs'][name]:
            raise ValueError(f'published {name} checksum mismatch')
        pins[outputs[name]] = published['outputs'][name]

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
    configs = {name: pin(ref, name) for name, ref in lock['fit']['config_refs'].items()}
    if published['seeds'] != seeds or _digest(configs['bpr_config']) not in validation['inputs'].values():
        raise ValueError('seeds or BPR config differ from the published and Validation runs')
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
    # fail before hours of training if today's code no longer builds the published candidate sets (no labels here)
    expected_sets = {row['user_id']: row['candidate_set_id']
                     for row in next(iter(_read_json(outputs['rankings-top50.json.gz']).values()))}
    if {c.user_id: c.candidate_set_id for c in candidate_sets} != expected_sets:
        raise ValueError('candidate sets differ from the published Test run')
    content = train_content(view, profiles, configs['content_config'])  # cutoff-only user fallback
    entry_users, _, ages, user_index, item_index = first_accept_entries(view)
    counts = np.bincount(entry_users, minlength=len(user_index))
    newest = np.full(len(user_index), np.inf)
    np.minimum.at(newest, entry_users, ages)
    history = {u: int(counts[user_index[u]]) if u in user_index else 0 for u in users}
    age = {u: float(newest[user_index[u]]) if u in user_index else None for u in users}
    warm = set(item_index)

    rankings, trained = {}, {}
    for family, half_life in ((DECISIVE_ARM, HALF_LIFE), ('control', None)):
        for seed in seeds:
            run = f'{family}/seed-{seed}'
            print(f'{run}: training; Test labels not loaded.', flush=True)
            bundle = train_time_bpr(view, configs['bpr_config'], seed, half_life, fallback=content.scorer)
            trained[run] = {key: bundle.artifacts[key] for key in ('samples', 'updates', 'effective_sample_size')}
            print(f'{run}: scoring.', flush=True)
            rankings[run] = rank_offline(bundle, view, candidate_sets, k=50)
    rankings[f'recent_{HALF_LIFE}'] = rank_offline(
        train_recent_popularity(view, HALF_LIFE), view, candidate_sets, k=50)
    output.mkdir(parents=True)  # not earlier: an interrupted training leaves nothing behind
    _write(output / 'rankings-top50.json.gz', {run: [
        dict(user_id=r.user_id, candidate_set_id=r.candidate_set_id, items=[vars(i) for i in r.items])
        for r in ranked] for run, ranked in rankings.items()})
    verify()

    print('All rankings written. Opening the audited Test labels.', flush=True)
    candidates = {c.user_id: c for c in candidate_sets}
    labels = _audit_labels(audit_dir / 'labels.json.gz', labels_sha, view, end, candidates)
    published_rankings = _read_json(outputs['rankings-top50.json.gz'])
    published_names = list(published_rankings)
    everything = dict(rankings)
    for run in published_names:  # pop: the parsed JSON and the objects are both large
        everything[run] = _ranked(published_rankings.pop(run))
    positives = {label.user_id: set(label.problem_ids) for label in labels['solved']}
    for user_rows in _read_json(outputs['per-user-top10.json.gz'])['solved'].values():
        if any(row['candidates'] != len(candidates[row['user_id']].problem_ids)
               or row['positives'] != len(positives[row['user_id']]) for row in user_rows):
            raise ValueError('labels or candidates differ from the published run')

    rows, extended, reproduced = {}, {}, {}
    for truth, branch in labels.items():
        print(f'Evaluating {truth}.', flush=True)
        by_run = {}
        for run, ranked in everything.items():
            report, by_run[run] = _levels(ranked, branch, profiles, configs['profiles_config'])
            if truth == 'solved':
                top = {r.user_id: [item.problem_id for item in r.items[:K]] for r in ranked}
                rows[run] = [_row(u.user_id, u.ndcg, u.recall, u.hit, positives[u.user_id], warm, top[u.user_id])
                             for u in report.users if u.positives]
        extended[truth] = _extended_means(by_run)
        reproduced[truth] = _extended_means({run: by_run[run] for run in published_names})
    _check_reproduced(reproduced, _read_json(outputs['top-k-summary.json']))

    compare = ([(DECISIVE_ARM, other) for other in CONTRASTS]
               + [(f'recent_{HALF_LIFE}', 'popularity'), ('control', 'bpr')])
    bootstrap = lock['inference']['bootstrap']
    means = _family_means(rows)
    labelled = sorted(user for user, found in positives.items() if found)
    groups = {name: _summarise(means, members, compare, samples=bootstrap['resamples'], seed=bootstrap['seed'])
              for name, members in _groups(labelled, history, age, earlier).items()}
    summary = dict(stage='test', post_hoc=True, published_run=published_path.parent.name, half_life=HALF_LIFE,
                   seeds=seeds, groups=groups, go=_go(groups, earlier), extended=extended, trained=trained,
                   cold_positive_share=sum(len(found - warm) for found in positives.values())
                   / max(1, sum(map(len, positives.values()))))
    verify()
    _write(output / 'summary.json', summary)
    _write(output / 'per_user.json', rows)
    (output / 'report.md').write_bytes((_report(summary) + '\n').encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='time_bpr_test', status='complete', stage='test',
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
