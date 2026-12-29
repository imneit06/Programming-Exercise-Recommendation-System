"""ALS with Difficulty (and Topics), and time-aware ALS (h = 180), on Temporal Validation. No Test labels.

Exploratory. The fusion is the published one (transform, tau, band, weights), chosen with BPR as the CF component;
nothing is searched for ALS. ALS is retrained because published runs kept no ALS factors, and its top 10 has to equal
the published one. CF + Difficulty is rebuilt from the published BPR factors and has to reproduce its published
numbers. All rankings are finished before the evaluator loads Validation labels.

Criteria declared before the first run, against ALS, on users outside the earlier cohort when one is given:
- als_difficulty, als_hybrid: Challenge-Band Ratio@10 higher (paired CI above zero) and mean NDCG@10 not lower by more
  than min_ndcg_change relative. The band gain is expected by construction.
- time_als: mean NDCG@10 higher (paired CI above zero) by at least min_ndcg_gain relative, Recall and Hit not lower.
"""
import argparse
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import numpy as np
import yaml

from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _environment, _reference, source_files, source_root
from pers.data.datasets import _exact_keys, _json
from pers.evaluation.metrics import K
from pers.experiments.analysis.time_bpr_difficulty import _cf_difficulty, _problem_lists
from pers.experiments.analysis.time_bpr_test import _check_reproduced, _levels
from pers.experiments.analysis.time_bpr_validation import (EXTENDED_METRICS, METRICS, PUBLISHED, _bootstrap,
                                                           _extended_means, _family_means, _groups, _problem_ids,
                                                           _row, _summarise, _verified)
from pers.experiments.execution import execute_validation
from pers.experiments.selection.bpr import _reuse_bundle
from pers.models.als import train_als
from pers.models.bpr import _interaction_matrix
from pers.models.content import train_content
from pers.models.hybrid import train_hybrid
from pers.models.time_als import train_time_als
from pers.models.time_bpr import first_accept_entries
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import rank_offline

HALF_LIFE = 180
FUSIONS, TIMED, REFERENCE = ('als_difficulty', 'als_hybrid'), 'time_als', 'cf_difficulty'
COMPARE = [('als_difficulty', 'als'), ('als_hybrid', 'als'), ('als_difficulty', REFERENCE), ('als_hybrid', 'hybrid'),
           (TIMED, 'als')]


@dataclass(frozen=True)
class _AsFusionCf:
    """A raw ALS scorer under the source names the published fusion accepts."""
    als: object

    def score(self, user_id, candidate_ids):
        names = {'als': 'bpr', 'no_embedding': 'user_no_embedding'}
        return {pid: (value, names.get(source, source))
                for pid, (value, source) in self.als.score(user_id, candidate_ids).items()}


def _als_hybrid(as_of, profiles, raw, config_path):
    """The published Hybrid with the CF component taken from a raw ALS bundle."""
    return train_hybrid(as_of, profiles, replace(raw, family='bpr', scorer=_AsFusionCf(raw.scorer)), config_path,
                        model_id='als_hybrid')


def _fusion_criteria(groups, name, arm, band, min_change):
    group = groups[name]
    change = group['differences'][f'{arm}_minus_als']['mean'] / group['ndcg']['als']
    result = dict(group=name, ndcg_relative_change=change, ndcg_within_limit=bool(change >= min_change),
                  band_difference=band, band_higher=bool(band['ci95'] and band['ci95'][0] > 0))
    result['passed_on_this_dataset'] = result['ndcg_within_limit'] and result['band_higher']
    return result


def _timed_criteria(groups, name, min_gain):
    group = groups[name]
    difference = group['differences'][f'{TIMED}_minus_als']
    change = difference['mean'] / group['ndcg']['als']
    result = dict(group=name, ndcg_relative_change=change, ndcg_difference=difference,
                  ndcg_higher=bool(difference['ci95'][0] > 0 and change >= min_gain),
                  recall_and_hit_not_lower=all(group[m][TIMED] >= group[m]['als'] for m in ('recall', 'hit')))
    result['passed_on_this_dataset'] = result['ndcg_higher'] and result['recall_and_hit_not_lower']
    return result


def _report(summary):
    lines = ['# ALS + Difficulty và Time-aware ALS, Temporal Validation', '',
             f"Thăm dò. Cùng protocol và seeds với `{summary['published_run_id']}`. Không mở Test. Trọng số fusion "
             'được chọn trên nền BPR và không tìm lại cho ALS. Số của mỗi user là trung bình các seed.',
             '', 'time_als giảm confidence của AC cũ nên tổng confidence thấp hơn ALS; chênh lệch gồm cả tác dụng thời '
             'gian lẫn việc giảm confidence.']
    for name, group in summary['groups'].items():
        lines += ['', f"## {name} ({group['users']} user có nhãn)", '']
        if not group['users']:
            continue
        lines += ['| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 |', '| --- | ---: | ---: | ---: |']
        for family in group['ndcg']:
            lines.append(f'| {family} | ' + ' | '.join(f'{group[m][family]:.5f}' for m in METRICS) + ' |')
        lines += ['', '| Chênh lệch NDCG@10 | Trung bình | CI 95% |', '| --- | ---: | --- |']
        lines += [f"| {key} | {value['mean']:+.5f} | [{value['ci95'][0]:+.5f}; {value['ci95'][1]:+.5f}] |"
                  for key, value in group['differences'].items()]
    lines += ['', '## Top 10, 20, 50 (mọi user có nhãn)', '',
              '| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for family, levels in summary['extended'].items():
        for k, values in levels.items():
            cells = ['—' if values[m] is None else f'{values[m]:.5f}' for m in EXTENDED_METRICS]
            lines.append(f'| {family} | {k} | ' + ' | '.join(cells) + ' |')
    lines += ['', '## Tiêu chí đã chốt (so với als)']
    for arm, criteria in summary['criteria'].items():
        lines += ['', f'### {arm}', ''] + [f'- {key}: {value}' for key, value in criteria.items()]
    return '\n'.join(lines) + '\n'


def run_study(config_path) -> Path:
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'published', 'cf_difficulty_reference',
                       'earlier_cohort', 'min_ndcg_change', 'min_ndcg_gain', 'bootstrap_samples', 'seed'),
                'ALS fusion config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid ALS fusion config')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('output escapes workspace or already exists')
    sources = {source: _digest(source) for source in source_files()}
    pins = {path: _digest(path)}

    def pin(ref, name):
        target, digest = _reference(root, ref, name)
        if _digest(target) != digest:
            raise ValueError(f'{name} checksum mismatch')
        pins[target] = digest
        return target

    published_path = pin(data['published'], 'published')
    published = json.loads(published_path.read_text(encoding='utf-8'))
    if published['stage'] != 'validation' or published['test_labels_loaded'] is not False:
        raise ValueError('published run is not a Test-free Validation run')
    configs = {name: pin(published['configs'][name], name) for name in
               ('run_config', 'profiles_config', 'content_config', 'bpr_config', 'hybrid_config',
                'additional_cf_config')}
    reference_summary = json.loads(pin(data['cf_difficulty_reference'], 'reference').read_text(encoding='utf-8'))
    earlier = set()
    if data['earlier_cohort'] is not None:
        cohort = pin(data['earlier_cohort'], 'earlier_cohort')
        earlier = set(json.loads(cohort.read_text(encoding='utf-8'))['user_ids'])

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
            raise ValueError('input or source checksum mismatch')

    verify()
    published_rows = {name: rows for name, rows in _verified(published_path, published, 'per_user.json').items()
                      if name.split('/')[0] in PUBLISHED}
    published_rankings = _verified(published_path, published, 'rankings.json')
    seeds = published['seeds']
    if any(f'als/seed-{seed}' not in published_rankings for seed in seeds):
        raise ValueError('published run has no ALS rankings for every seed')
    records = {row['run']: row['artifacts'] for row in published['models']}
    environment = _environment(source_root())
    started = datetime.now(timezone.utc).isoformat()
    state = {'full': {}}

    def train_and_score(features):
        as_of = features.as_of
        if (features.context_id, as_of.view_id) != (published['features']['context_id'],
                                                    published['features']['view_id']):
            raise ValueError('features differ from the published run')
        print(f'Building profiles and candidates for {len(features.user_ids)} users.', flush=True)
        profiles = build_profiles(as_of, features.user_ids, configs['profiles_config'])
        candidate_sets = list(build_candidate_sets(as_of, features.user_ids))
        content = train_content(as_of, profiles, configs['content_config'])  # cutoff-only user fallback
        entry_users, _, ages, user_index, item_index = first_accept_entries(as_of)
        counts = np.bincount(entry_users, minlength=len(user_index))
        newest = np.full(len(user_index), np.inf)
        np.minimum.at(newest, entry_users, ages)
        state.update(profiles=profiles, warm=set(item_index),
                     candidates={c.user_id: len(c.problem_ids) for c in candidate_sets},
                     history={u: int(counts[user_index[u]]) if u in user_index else 0 for u in features.user_ids},
                     age={u: float(newest[user_index[u]]) if u in user_index else None for u in features.user_ids})
        _, users_map, items_map = _interaction_matrix(as_of)

        def rank(run, bundle):
            print(f'{run}: scoring; Validation labels not loaded.', flush=True)
            state['full'][run] = rank_offline(bundle, as_of, candidate_sets, k=50)
            return [(run, replace(r, items=r.items[:K])) for r in state['full'][run]]

        def with_fallback(bundle):
            return replace(bundle, scorer=replace(bundle.scorer, fallback=content.scorer))

        for seed in seeds:
            run = f'als/seed-{seed}'
            print(f'{run}: training.', flush=True)
            raw = train_als(as_of, configs['additional_cf_config'], seed)
            ranked = rank(run, with_fallback(raw))
            if _problem_lists(state['full'][run]) != _problem_ids(published_rankings[run]):
                raise ValueError('ALS top 10 differs from the published run')
            yield from ranked
            hybrid = _als_hybrid(as_of, profiles, raw, configs['hybrid_config'])
            yield from rank(f'als_hybrid/seed-{seed}', hybrid)
            yield from rank(f'als_difficulty/seed-{seed}', _cf_difficulty('als_difficulty', hybrid))
        for seed in seeds:
            run = f'{TIMED}/seed-{seed}'
            print(f'{run}: training.', flush=True)
            yield from rank(run, with_fallback(train_time_als(as_of, configs['additional_cf_config'], seed, HALF_LIFE)))
        for seed in seeds:
            factors = published_path.parent / f'seed-{seed}-factors.npz'
            pins[factors] = published['outputs'][factors.name]
            bpr = _reuse_bundle(factors, as_of, users_map, items_map, records[f'bpr/seed-{seed}'], None)
            yield from rank(f'{REFERENCE}/seed-{seed}', _cf_difficulty(
                REFERENCE, train_hybrid(as_of, profiles, bpr, configs['hybrid_config'])))
        verify()

    def evaluator(rankings, labels):
        verify()
        positives = {label.user_id: set(label.problem_ids) for label in labels.labels}
        warm = state['warm']
        rows, top, levels, bands = {}, {}, {}, {}
        for run, ranked in state['full'].items():
            report, levels[run] = _levels(ranked, labels.labels, state['profiles'], configs['profiles_config'])
            top[run] = _problem_lists(ranked)
            rows[run] = [_row(u.user_id, u.ndcg, u.recall, u.hit, positives[u.user_id], warm, top[run][u.user_id])
                         for u in report.users if u.positives]
            bands[run] = {u.user_id: u.band_ratio for u in report.users if u.positives}
        expected = {user: len(found) for user, found in positives.items() if found}
        reference = {}
        for name, published_run in published_rows.items():
            kept = [row for row in published_run if row['positives']]
            if ({row['user_id']: row['positives'] for row in kept} != expected
                    or any(row['candidates'] != state['candidates'][row['user_id']] for row in kept)):
                raise ValueError('labels or candidates differ from the published run')
            ranked = _problem_ids(published_rankings[name])
            reference[name] = [_row(row['user_id'], row['ndcg'], row['recall'], row['hit'],
                                    positives[row['user_id']], warm, ranked[row['user_id']]) for row in kept]
        return rows, top, levels, bands, reference, sorted(expected)

    rows, top, levels, bands, reference, labelled = execute_validation(configs['run_config'], train_and_score, evaluator)
    extended = _extended_means(levels)
    _check_reproduced({'solved': {REFERENCE: extended[REFERENCE]}}, reference_summary)

    means = _family_means({**rows, **reference})
    options = dict(samples=data['bootstrap_samples'], seed=data['seed'])
    members_by_group = _groups(labelled, state['history'], state['age'], earlier)
    groups = {name: _summarise(means, members, COMPARE, **options) for name, members in members_by_group.items()}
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
    summary = dict(stage='ALS fusion and time-aware ALS', published_run_id=published['run_id'], half_life=HALF_LIFE,
                   seeds=seeds, groups=groups, extended=extended, criteria=criteria, test_labels_loaded=False)
    verify()
    output.mkdir(parents=True)
    for name, body in (('summary.json', _json(summary) + '\n'), ('per_user.json', _json(dict(runs=rows)) + '\n'),
                       ('rankings.json', _json(top) + '\n'), ('report.md', _report(summary))):
        (output / name).write_bytes(body.encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='als_fusion_validation', status='complete',
        started_at=started, finished_at=datetime.now(timezone.utc).isoformat(), environment=environment,
        published_sha256=data['published']['sha256'],
        inputs={record_path(p, root): sha for p, sha in pins.items()},
        source_checksums={record_path(p, root): sha for p, sha in sources.items()},
        outputs={name: _digest(output / name) for name in
                 ('summary.json', 'per_user.json', 'rankings.json', 'report.md')},
        test_labels_loaded=False)
    (output / 'manifest.json').write_bytes((_json(record) + '\n').encode('utf-8'))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    output = run_study(parser.parse_args().config)
    print((output / 'report.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
