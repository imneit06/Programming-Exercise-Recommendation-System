"""Time-aware BPR on Temporal Validation, beside one published run of the same protocol. No Test labels.

The run config, profiles, content and BPR configs, seeds, candidates and labels are those of the pinned published
manifest; published Popularity, BPR, ItemKNN and Hybrid numbers are read from its per-user outputs, never recomputed.

stage control: the new trainer without decay; Gate 1 passes when its mean NDCG@10 reaches min_ratio of the
published BPR. stage treatment: refused unless that gate passed; trains every declared half life and ranks Recent
Popularity once per half life. All rankings are finished before the evaluator loads Validation labels.

The optional key `extended: true` ranks to 50 once, keeps the first 10 for everything above and adds Top 10/20/50
tables (with band ratio and difficulty gap). Exploratory; the Gate and GO criteria stay on the top 10.
"""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time

import numpy as np
import yaml

from pers.core.contracts import RecommendationRequest
from pers.core.paths import config_root, record_path, resolve_output, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files, source_root
from pers.data.datasets import _exact_keys, _json
from pers.evaluation.metrics import K, evaluate
from pers.evaluation.top20 import evaluate_top20, evaluate_top50
from pers.experiments.execution import execute_validation
from pers.models.content import train_content
from pers.models.time_bpr import first_accept_entries, train_recent_popularity, train_time_bpr
from pers.profiles import build_profiles
from pers.recommendation.candidates import build_candidate_sets
from pers.recommendation.service import rank_offline, recommend_many

METRICS = ('ndcg', 'recall', 'hit')
PUBLISHED = ('popularity', 'bpr', 'itemknn', 'hybrid')
COHORT_CONTEST = '2000/'  # the sampling contest of the cohorts
DECISIVE_ARM = 'decay_180'
EXTENDED_METRICS = ('macro_precision', 'macro_recall', 'macro_ndcg', 'macro_hit_rate', 'macro_mrr', 'macro_band_ratio',
                    'gap_mean')


def _verified(manifest_path, manifest, name):
    path = manifest_path.parent / name
    if _digest(path) != manifest['outputs'][name]:
        raise ValueError(f'{name} checksum mismatch')
    return json.loads(path.read_text(encoding='utf-8'))


def _problem_ids(rows):
    """{user: top-10 problem IDs} from a published rankings entry."""
    return {row['user_id']: [item['problem_id'] for item in row['items']] for row in rows}


def _gate_control(root, data, sources):
    """The passed control run's per-user rows, or ValueError before any feature is loaded."""
    if data['gate'] is None:
        raise ValueError('treatment needs a passed gate')
    path = resolve_path(root, data['gate'])
    manifest = json.loads(path.read_text(encoding='utf-8'))
    summary = _verified(path, manifest, 'summary.json')
    trainer = next(source for source in sources if source.name == 'time_bpr.py')
    if (summary['stage'] != 'control' or summary['gate']['passed'] is not True
            or manifest['published_sha256'] != data['published']['sha256']
            or manifest['source_checksums'][record_path(trainer, root)] != sources[trainer]):
        raise ValueError('gate is not a passed control run of this trainer and published run')
    return path, _verified(path, manifest, 'per_user.json')


def _row(user, ndcg, recall, hit, positives, warm, top):
    return dict(user_id=user, positives=len(positives), ndcg=ndcg, recall=recall, hit=hit,
                warm_positives=len(positives & warm), warm_hits=len(positives & warm & set(top)))


def _bootstrap(difference, samples, seed):
    draws = np.random.default_rng(seed).integers(0, len(difference), size=(samples, len(difference)))
    low, high = np.quantile(difference[draws].mean(axis=1), [0.025, 0.975])
    return dict(mean=float(difference.mean()), ci95=[float(low), float(high)])


def _family_means(runs):
    """{family: {user: {metric: mean over that family's seeds}}} from {run name: rows}."""
    stacked = {}
    for name, rows in runs.items():
        for row in rows:
            stacked.setdefault(name.split('/')[0], {}).setdefault(row['user_id'], []).append(row)
    out = {}
    for family, by_user in stacked.items():
        out[family] = {}
        for user, rows in by_user.items():
            values = {metric: float(np.mean([row[metric] for row in rows])) for metric in METRICS}
            warm = [row['warm_hits'] / row['warm_positives'] for row in rows if row['warm_positives']]
            values['warm_recall'] = float(np.mean(warm)) if warm else None
            out[family][user] = values
    return out


def _groups(users, history, age, earlier):
    groups = {'all': users}
    if earlier:
        groups['not_in_earlier_cohort'] = [u for u in users if u not in earlier]
    groups.update({
        'history_0': [u for u in users if history[u] == 0],
        'history_1_9': [u for u in users if 1 <= history[u] < 10],
        'history_10_39': [u for u in users if 10 <= history[u] < 40],
        'history_40_plus': [u for u in users if history[u] >= 40],
        'last_ac_30d': [u for u in users if age[u] is not None and age[u] <= 30],
        'last_ac_31_180d': [u for u in users if age[u] is not None and 30 < age[u] <= 180],
        'last_ac_over_180d': [u for u in users if age[u] is not None and age[u] > 180],
    })
    return groups


def _summarise(means, members, compare, *, samples, seed):
    result = dict(users=len(members))
    if not members:
        return result
    for metric in (*METRICS, 'warm_recall'):
        result[metric] = {}
        for family, rows in means.items():
            values = [rows[u][metric] for u in members if rows[u][metric] is not None]
            if values:
                result[metric][family] = float(np.mean(values))
    result['differences'] = {
        f'{first}_minus_{second}': _bootstrap(
            np.array([means[first][u]['ndcg'] - means[second][u]['ndcg'] for u in members]), samples, seed)
        for first, second in compare if first in means and second in means}
    return result


def _go(groups, earlier):
    """The pre-declared criteria on this dataset; the cross-dataset condition is read from both summaries."""
    name = 'not_in_earlier_cohort' if earlier else 'all'
    group = groups[name]
    control = group['differences'][f'{DECISIVE_ARM}_minus_control']
    bpr = group['differences'][f'{DECISIVE_ARM}_minus_bpr']
    go = dict(group=name,
              beats_control=control['ci95'][0] > 0,
              beats_bpr_by_5_percent=bpr['ci95'][0] > 0 and bpr['mean'] >= 0.05 * group['ndcg']['bpr'],
              recall_and_hit_not_lower=all(group[m][DECISIVE_ARM] >= group[m]['bpr'] for m in ('recall', 'hit')))
    go['all_on_this_dataset'] = all(value for key, value in go.items() if key != 'group')
    return go


def _overlap(first, second):
    """Mean share of the top-10 shared by two {user: problem ids} rankings."""
    return float(np.mean([len(set(first[u]) & set(second[u])) / K for u in first]))


def _gate(group, top, published_rankings, min_ratio):
    published = {name: _problem_ids(rows) for name, rows in published_rankings.items() if name.startswith('bpr/')}
    control, baseline = group['ndcg']['control'], group['ndcg']['bpr']
    pairs = [(a, b) for a in published for b in published if a < b]
    ratio = control / baseline if baseline else 0.0
    return dict(control_ndcg=control, published_bpr_ndcg=baseline, ratio=ratio, min_ratio=min_ratio,
        passed=bool(baseline) and ratio >= min_ratio,
        top10_overlap_control_vs_published=float(np.mean(
            [_overlap(a, b) for a in top.values() for b in published.values()])),
        top10_overlap_between_published_seeds=float(np.mean(
            [_overlap(published[a], published[b]) for a, b in pairs])) if pairs else 0.0)


def _extended_means(by_run):
    """{family: {K: {metric: mean over that family's seeds}}} from {run name: {K: report}}."""
    stacked = {}
    for run, levels in by_run.items():
        stacked.setdefault(run.split('/')[0], []).append(levels)
    return {family: {k: {m: float(np.mean([levels[k][m] for levels in runs]))
                         if all(levels[k][m] is not None for levels in runs) else None for m in EXTENDED_METRICS}
                     for k in runs[0]} for family, runs in stacked.items()}


def _report(summary):
    lines = [f"# Time-aware BPR, Temporal Validation: {summary['stage']}", '',
             f"Cùng protocol và seeds với `{summary['published_run_id']}`. Không mở Test. Số của mỗi user là trung "
             'bình các seed; chỉ tính user có nhãn.']
    gate = summary['gate']
    if gate:
        lines += ['', f"**Cổng 1: {'ĐẠT' if gate['passed'] else 'KHÔNG ĐẠT'}** — NDCG@10 không decay "
                  f"{gate['control_ndcg']:.5f} / BPR đã công bố {gate['published_bpr_ndcg']:.5f} = "
                  f"{gate['ratio']:.3f} (ngưỡng {gate['min_ratio']}). Trùng top-10 với BPR đã công bố "
                  f"{gate['top10_overlap_control_vs_published']:.3f}; giữa các seed của BPR đã công bố "
                  f"{gate['top10_overlap_between_published_seeds']:.3f}."]
    if summary['go']:
        lines += ['', '## Tiêu chí GO trên bộ này (h=180)', '']
        lines += [f'- {key}: {value}' for key, value in summary['go'].items()]
    for name, group in summary['groups'].items():
        lines += ['', f"## {name} ({group['users']} user có nhãn)", '']
        if not group['users']:
            continue
        lines += ['| Phương pháp | NDCG@10 | Recall@10 | HitRate@10 | Recall bài warm |',
                  '| --- | ---: | ---: | ---: | ---: |']
        for family in group['ndcg']:
            values = [group[metric].get(family) for metric in (*METRICS, 'warm_recall')]
            lines.append(f'| {family} | ' + ' | '.join('—' if v is None else f'{v:.5f}' for v in values) + ' |')
        if group['differences']:
            lines += ['', '| Chênh lệch NDCG@10 | Trung bình | CI 95% |', '| --- | ---: | --- |']
            lines += [f"| {key} | {value['mean']:+.5f} | [{value['ci95'][0]:+.5f}; {value['ci95'][1]:+.5f}] |"
                      for key, value in group['differences'].items()]
    lines += ['', f"Tỷ lệ nhãn là bài cold (không có tương tác train): {summary['cold_positive_share']:.3f}.", '',
              '| Run | Tỷ lệ top-10 thuộc contest 2000 (contest lấy cohort) |', '| --- | ---: |']
    lines += [f'| {run} | {share:.4f} |' for run, share in summary['cohort_contest_share'].items()]
    if summary['extended']:
        lines += ['', '## Top 10, 20, 50 (thăm dò, mọi user có nhãn)', '',
                  '| Phương pháp | K | Precision | Recall | NDCG | HitRate | MRR | Band ratio | Mean gap |',
                  '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for family, levels in summary['extended'].items():
            for k, values in levels.items():
                cells = ['—' if values[m] is None else f'{values[m]:.5f}' for m in EXTENDED_METRICS]
                lines.append(f'| {family} | {k} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def run_study(config_path) -> Path:
    """Run one stage; return the new run folder."""
    path = Path(config_path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    extended = data.pop('extended', False) if isinstance(data, dict) else False
    if type(extended) is not bool:
        raise ValueError('extended must be boolean')
    _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'published', 'earlier_cohort', 'stage',
                       'half_lives', 'gate', 'min_ratio', 'bootstrap_samples', 'seed'), 'time-aware BPR config')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['run_id'])):
        raise ValueError('invalid time-aware BPR config')
    stage, half_lives = data['stage'], data['half_lives']
    if stage not in ('control', 'treatment') or (stage == 'treatment') != bool(half_lives):
        raise ValueError('control takes no half life; treatment needs at least one')
    root = config_root(path)
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('output escapes workspace or already exists')
    sources = {source: _digest(source) for source in source_files()}
    gate_path, control = _gate_control(root, data, sources) if stage == 'treatment' else (None, None)

    published_path, published_sha = _reference(root, data['published'], 'published')
    pins = {path: _digest(path), published_path: published_sha}
    published = json.loads(published_path.read_text(encoding='utf-8'))
    if published['stage'] != 'validation' or published['test_labels_loaded'] is not False:
        raise ValueError('published run is not a Test-free Validation run')
    configs = {}
    for name in ('run_config', 'profiles_config', 'content_config', 'bpr_config'):
        configs[name], sha = _reference(root, published['configs'][name], name)
        pins[configs[name]] = sha
    earlier = set()
    if data['earlier_cohort'] is not None:
        cohort_path, sha = _reference(root, data['earlier_cohort'], 'earlier_cohort')
        pins[cohort_path] = sha
        earlier = set(json.loads(cohort_path.read_text(encoding='utf-8'))['user_ids'])

    def verify():
        if any(_digest(p) != sha for p, sha in {**pins, **sources}.items()):
            raise ValueError('input or source checksum mismatch')

    verify()
    published_rows = {name: rows for name, rows in _verified(published_path, published, 'per_user.json').items()
                      if name.split('/')[0] in PUBLISHED}
    published_rankings = _verified(published_path, published, 'rankings.json')
    environment = _environment(source_root())
    seeds, started = published['seeds'], datetime.now(timezone.utc).isoformat()
    state = {'trained': {}, 'extended': {}}

    def train_and_score(features):
        as_of = features.as_of
        if (features.context_id, as_of.view_id) != (published['features']['context_id'],
                                                    published['features']['view_id']):
            raise ValueError('features differ from the published run')
        print(f'Building profiles and candidates for {len(features.user_ids)} users.', flush=True)
        profiles = build_profiles(as_of, features.user_ids, configs['profiles_config'])
        candidate_sets = list(build_candidate_sets(as_of, features.user_ids))
        content = train_content(as_of, profiles, configs['content_config'])  # cutoff-only user fallback
        users, _, ages, user_index, item_index = first_accept_entries(as_of)
        counts = np.bincount(users, minlength=len(user_index))
        newest = np.full(len(user_index), np.inf)
        np.minimum.at(newest, users, ages)
        state.update(profiles=profiles, warm=set(item_index),
                     candidates={c.user_id: len(c.problem_ids) for c in candidate_sets},
                     history={u: int(counts[user_index[u]]) if u in user_index else 0 for u in features.user_ids},
                     age={u: float(newest[user_index[u]]) if u in user_index else None for u in features.user_ids})

        def rank(run, bundle):
            if extended:
                state['extended'][run] = rank_offline(bundle, as_of, candidate_sets, k=50)
                return [(run, replace(ranked, items=ranked.items[:K])) for ranked in state['extended'][run]]
            requests = [RecommendationRequest(user, K, {}, bundle.model_id) for user in features.user_ids]
            return [(run, result.ranked) for result in recommend_many(requests, bundle, as_of, candidate_sets)]

        arms = [('control', None)] if stage == 'control' else [(f'decay_{h}', h) for h in half_lives]
        for family, half_life in arms:
            for seed in seeds:
                run = f'{family}/seed-{seed}'
                print(f'{run}: training; Validation labels not loaded.', flush=True)
                began = time.perf_counter()
                bundle = train_time_bpr(as_of, configs['bpr_config'], seed, half_life, fallback=content.scorer)
                seconds = time.perf_counter() - began
                state['trained'][run] = {**{key: bundle.artifacts[key] for key in (
                    'samples', 'updates', 'effective_sample_size', 'matrix_nnz')}, 'train_seconds': seconds}
                print(f'{run}: trained in {seconds:.0f}s; scoring.', flush=True)
                yield from rank(run, bundle)
        for half_life in half_lives:
            yield from rank(f'recent_{half_life}', train_recent_popularity(as_of, half_life))
        verify()

    def evaluator(rankings, labels):
        verify()
        positives = {label.user_id: set(label.problem_ids) for label in labels.labels}
        warm = state['warm']
        grouped = {}
        for run, ranked in rankings:
            grouped.setdefault(run, []).append(ranked)
        rows, top, state['levels'] = {}, {}, {}
        for run, ranked in grouped.items():
            report = evaluate(ranked, labels.labels, state['profiles'], configs['profiles_config'])
            top[run] = {r.user_id: [item.problem_id for item in r.items] for r in ranked}
            rows[run] = [_row(u.user_id, u.ndcg, u.recall, u.hit, positives[u.user_id], warm, top[run][u.user_id])
                         for u in report.users if u.positives]
            if extended:
                levels = {'10': {m: getattr(report, m) for m in EXTENDED_METRICS}}
                for k, score in (('20', evaluate_top20), ('50', evaluate_top50)):
                    result = score(state['extended'][run], labels.labels, state['profiles'],
                                   configs['profiles_config'])
                    levels[k] = {m: result[m] for m in EXTENDED_METRICS}
                state['levels'][run] = levels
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
        return rows, top, reference, sorted(expected)

    rows, top, reference, labelled = execute_validation(configs['run_config'], train_and_score, evaluator)
    means = _family_means({**rows, **reference, **(control['runs'] if control else {})})
    compare = ([('control', 'bpr')] if stage == 'control' else
               [(f'decay_{h}', other) for h in half_lives for other in ('control', 'bpr', 'itemknn', 'hybrid')]
               + [(f'recent_{h}', 'popularity') for h in half_lives])
    options = dict(samples=data['bootstrap_samples'], seed=data['seed'])
    groups = {name: _summarise(means, members, compare, **options)
              for name, members in _groups(labelled, state['history'], state['age'], earlier).items()}
    summary = dict(stage=stage, published_run_id=published['run_id'], half_lives=half_lives, seeds=seeds,
        groups=groups,
        gate=_gate(groups['all'], top, published_rankings, data['min_ratio']) if stage == 'control' else None,
        go=_go(groups, earlier) if DECISIVE_ARM in means else None, cold_positive_share=state['cold_share'],
        cohort_contest_share={run: float(np.mean([sum(p.startswith(COHORT_CONTEST) for p in items) / K
                                                  for items in by_user.values()])) for run, by_user in top.items()},
        trained=state['trained'], test_labels_loaded=False,
        extended=_extended_means(state['levels']) if extended else None)
    verify()
    output.mkdir(parents=True)
    users = {u: dict(history=state['history'][u], days_since_last_first_ac=state['age'][u]) for u in labelled}
    for name, body in (('summary.json', _json(summary) + '\n'),
                       ('per_user.json', _json(dict(users=users, runs=rows)) + '\n'),
                       ('rankings.json', _json(top) + '\n'), ('report.md', _report(summary) + '\n')):
        (output / name).write_bytes(body.encode('utf-8'))
    record = dict(run_id=data['run_id'], artifact_kind='time_bpr_validation', status='complete', started_at=started,
        finished_at=datetime.now(timezone.utc).isoformat(), environment=environment,
        published_sha256=published_sha, gate=None if gate_path is None else record_path(gate_path, root),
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
