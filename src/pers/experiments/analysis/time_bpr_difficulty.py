"""Time-aware BPR (h = 180) fused with the Difficulty score, on Temporal Validation. No Test labels.

The fusion is the published CF + Difficulty one: same transform, tau and band, and the weights that dropping Topics
from the published Hybrid gives. Nothing is searched. Both time-aware arms share the factors of one training per seed,
and the time-aware top 10 has to equal the earlier decay run. CF + Difficulty is rebuilt from the published BPR
factors and has to reproduce its published numbers, which gives the paired comparison. All rankings are finished
before the evaluator loads Validation labels.

Declared criteria against time-aware BPR: Challenge-Band Ratio@10 higher (paired CI above zero) and mean NDCG@10 not
lower by more than min_ndcg_change relative. The band gain is expected by construction, since the Difficulty score
uses the band and the profiles of the metric; what is tested is its price in NDCG.
"""
import argparse
from dataclasses import replace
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
from pers.experiments.analysis.time_bpr_test import _check_reproduced, _levels
from pers.experiments.analysis.time_bpr_validation import (COHORT_CONTEST, EXTENDED_METRICS, PUBLISHED, _bootstrap,
                                                           _extended_means, _family_means, _groups, _problem_ids,
                                                           _report, _row, _summarise, _verified)
from pers.experiments.execution import execute_validation
from pers.experiments.selection.bpr import _reuse_bundle
from pers.models.bpr import _interaction_matrix
from pers.models.content import train_content
from pers.models.hybrid import ablation_weights, train_hybrid
from pers.models.time_bpr import first_accept_entries, train_time_bpr
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import rank_offline

HALF_LIFE = 180
BASE, FUSED, REFERENCE = 'decay_180', 'decay_180_difficulty', 'cf_difficulty'


def _problem_lists(ranked):
    """{user: top-10 problem IDs} of finished rankings."""
    return {r.user_id: [item.problem_id for item in r.items[:K]] for r in ranked}


def _cf_difficulty(model_id, hybrid):
    """The published ablation step: the Hybrid scorer with Topics dropped."""
    weights = ablation_weights(hybrid.scorer.weights)[REFERENCE]
    scorer = replace(hybrid.scorer, variant=REFERENCE, weights=weights)
    return replace(hybrid, model_id=model_id, family=REFERENCE, primary_source=REFERENCE, scorer=scorer)


def _criteria(groups, earlier, band, min_change):
    name = 'not_in_earlier_cohort' if earlier else 'all'
    group = groups[name]
    change = group['differences'][f'{FUSED}_minus_{BASE}']['mean'] / group['ndcg'][BASE]
    result = dict(group=name, ndcg_relative_change=change, ndcg_within_limit=bool(change >= min_change),
                  band_difference=band, band_higher=bool(band['ci95'] and band['ci95'][0] > 0))
    result['passed_on_this_dataset'] = result['ndcg_within_limit'] and result['band_higher']
    return result


def run_study(config_path) -> Path:
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'published', 'decay_run', 'cf_difficulty_reference',
                       'earlier_cohort', 'min_ndcg_change', 'bootstrap_samples', 'seed'), 'time-aware fusion config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid time-aware fusion config')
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
    decay_path = pin(data['decay_run'], 'decay run')
    decay = json.loads(decay_path.read_text(encoding='utf-8'))
    if (published['stage'] != 'validation' or published['test_labels_loaded'] is not False
            or decay['artifact_kind'] != 'time_bpr_validation' or decay['test_labels_loaded'] is not False
            or decay['published_sha256'] != data['published']['sha256']):
        raise ValueError('published run and decay run must be the same Test-free Validation protocol')
    configs = {name: pin(published['configs'][name], name)
               for name in ('run_config', 'profiles_config', 'content_config', 'bpr_config', 'hybrid_config')}
    reference_summary = json.loads(pin(data['cf_difficulty_reference'], 'reference').read_text(encoding='utf-8'))
    earlier = set()
    if data['earlier_cohort'] is not None:
        cohort = pin(data['earlier_cohort'], 'earlier_cohort')
        earlier = set(json.loads(cohort.read_text(encoding='utf-8'))['user_ids'])

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
            raise ValueError('input or source checksum mismatch')

    verify()
    decay_top = _verified(decay_path, decay, 'rankings.json')
    published_rows = {name: rows for name, rows in _verified(published_path, published, 'per_user.json').items()
                      if name.split('/')[0] in PUBLISHED}
    published_rankings = _verified(published_path, published, 'rankings.json')
    records = {row['run']: row['artifacts'] for row in published['models']}
    environment = _environment(source_root())
    seeds, started = published['seeds'], datetime.now(timezone.utc).isoformat()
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

        for seed in seeds:
            print(f'{BASE}/seed-{seed}: training.', flush=True)
            raw = train_time_bpr(as_of, configs['bpr_config'], seed, HALF_LIFE)
            run = f'{BASE}/seed-{seed}'
            ranked = rank(run, replace(raw, scorer=replace(raw.scorer, fallback=content.scorer)))
            if _problem_lists(state['full'][run]) != decay_top[run]:
                raise ValueError('time-aware top 10 differs from the decay run')
            yield from ranked
            yield from rank(f'{FUSED}/seed-{seed}', _cf_difficulty(
                FUSED, train_hybrid(as_of, profiles, raw, configs['hybrid_config'])))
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
        state['cold_share'] = (sum(len(found - warm) for found in positives.values())
                               / max(1, sum(map(len, positives.values()))))
        return rows, top, levels, bands, reference, sorted(expected)

    rows, top, levels, bands, reference, labelled = execute_validation(configs['run_config'], train_and_score, evaluator)
    extended = _extended_means(levels)
    _check_reproduced({'solved': {REFERENCE: extended[REFERENCE]}}, reference_summary)

    means = _family_means({**rows, **reference})
    compare = [(FUSED, BASE), (FUSED, REFERENCE), (FUSED, 'bpr'), (BASE, REFERENCE)]
    options = dict(samples=data['bootstrap_samples'], seed=data['seed'])
    members_by_group = _groups(labelled, state['history'], state['age'], earlier)
    groups = {name: _summarise(means, members, compare, **options) for name, members in members_by_group.items()}

    def band_of(family, user):
        values = [by_user[user] for run, by_user in bands.items()
                  if run.startswith(f'{family}/') and by_user[user] is not None]
        return float(np.mean(values)) if values else None

    decisive = members_by_group['not_in_earlier_cohort' if earlier else 'all']
    pairs = [(band_of(FUSED, u), band_of(BASE, u)) for u in decisive]
    gained = np.array([a - b for a, b in pairs if a is not None and b is not None])
    band = _bootstrap(gained, **options) if len(gained) else dict(mean=None, ci95=None)
    summary = dict(stage='difficulty fusion', published_run_id=published['run_id'], half_lives=[HALF_LIFE],
        seeds=seeds, groups=groups, gate=None, go=None, cold_positive_share=state['cold_share'],
        cohort_contest_share={run: float(np.mean([sum(p.startswith(COHORT_CONTEST) for p in items) / K
                                                  for items in by_user.values()])) for run, by_user in top.items()},
        extended=extended, criteria=_criteria(groups, earlier, band, data['min_ndcg_change']),
        test_labels_loaded=False)
    verify()
    lines = ['', '## Tiêu chí đã chốt (so với decay_180)', '']
    lines += [f'- {key}: {value}' for key, value in summary['criteria'].items()]
    lines += ['', 'Band ratio tăng là hệ quả được dự đoán trước (điểm Difficulty dùng cùng band và profile với '
              'metric). Band ratio trong bảng Top K tính trên mọi user có gap hợp lệ.', '']
    output.mkdir(parents=True)
    for name, body in (('summary.json', _json(summary) + '\n'), ('per_user.json', _json(dict(runs=rows)) + '\n'),
                       ('rankings.json', _json(top) + '\n'),
                       ('report.md', _report(summary) + '\n' + '\n'.join(lines))):
        (output / name).write_bytes(body.encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='time_bpr_difficulty_validation', status='complete',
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
