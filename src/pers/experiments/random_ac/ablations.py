"""Extend a completed Random AC Top 50 run using its saved BPR factors."""

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path

import yaml

from pers.core.paths import config_root, record_path, resolve_output, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.data.datasets import _exact_keys
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.evaluation.top20 import comparison_payload, evaluate_top20, evaluate_top50
from pers.experiments.common import _candidate_summary, _jsonable, _report_summary
from pers.experiments.random_ac.preparation import POLICY, load_labels, load_stage, write_json
from pers.experiments.random_ac.runner import _summary
from pers.experiments.selection.bpr import _reuse_bundle
from pers.experiments.temporal.runner import _load_experiments
from pers.models.bpr import _interaction_matrix
from pers.models.hybrid import ablation_weights, load_hybrid_config, train_hybrid
from pers.profiles import build_profiles
from pers.recommendation.service import rank_offline


def _published_reports(branch, k):
    reports = {}
    for family, data in branch.items():
        for row in data[f'per_seed_top{k}']:
            key = family, row['seed']
            if key in reports or row['k'] != k:
                raise ValueError('invalid published per-seed extended report')
            reports[key] = {name: value for name, value in row.items() if name not in ('run', 'seed')}
    return reports


def _validate_source(source, stage):
    if (source.get('status') != 'complete' or source.get('protocol_kind') != POLICY
            or source.get('executed_stages') != [stage]
            or source.get('random_test_labels_loaded') is not (stage == 'test')
            or source.get('original_temporal_test_labels_loaded') is not False
            or source.get('heldout_labels_used_by_trainers') is not False
            or source.get('exploratory_ks') != [10, 20, 50]):
        raise ValueError(f'a completed, guarded Random AC Top 50 {stage} source is required')


def run(config_path):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    pins = {config_path: _digest(config_path)}

    def pin(path, expected):
        if _digest(path) != expected:
            raise ValueError(f'checksum mismatch: {path.name}')
        pins[path] = expected
        return path

    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    stage = config.get('stage', 'validation') if isinstance(config, dict) else None
    if stage not in ('validation', 'test'):
        raise ValueError('random ablation stage must be validation or test')
    keys = ('source_manifest', 'benchmark', 'output')
    if 'stage' in config:
        keys += ('stage',)
    if stage == 'test':
        keys += ('validation_ablations',)
    _exact_keys(config, keys, 'random ablation config')
    output = resolve_output(root, config['output'])
    if not output.is_relative_to(root/'output') or output.exists():
        raise ValueError('random ablation output must be new and inside output/')
    source_path = pin(*_reference(root, config['source_manifest'], 'source manifest'))
    benchmark_path = pin(*_reference(root, config['benchmark'], 'source benchmark'))
    source = json.loads(source_path.read_text(encoding='utf-8'))
    _validate_source(source, stage)
    if pins[benchmark_path] not in source['configs'].values():
        raise ValueError('benchmark does not match the published source')
    benchmark = yaml.safe_load(benchmark_path.read_text(encoding='utf-8'))
    dataset = pin(resolve_path(root, benchmark['dataset_root'])/'manifest.json', benchmark['dataset_sha256'])
    if pins[dataset] != source['dataset']['sha256']:
        raise ValueError('split differs from the published source')
    recipe = _load_experiments(pin(*_reference(root, benchmark['experiments_config'], 'model recipe')))
    refs = {key: pin(*_reference(root, recipe[key], key)) for key in ('profiles_config', 'hybrid_config')}
    if any(pins[path] not in source['configs'].values() for path in refs.values()) or source['seeds'] != recipe['seeds']:
        raise ValueError('profile, model parameters or seeds differ from the published source')
    profile_config = refs['profiles_config']
    band, hybrid = load_hybrid_config(refs['hybrid_config'])
    if hybrid['variant'] != 'hybrid' or _load_band(profile_config) != (band['delta_low'], band['delta_high']):
        raise ValueError('full Hybrid and shared challenge band required')
    weights = ablation_weights(hybrid['weights'])
    if stage == 'test':
        validation_path = pin(*_reference(root, config['validation_ablations'], 'Validation ablations'))
        validation = json.loads(validation_path.read_text(encoding='utf-8'))
        if (validation.get('status') != 'complete' or validation.get('artifact_kind') != 'random_validation_ablations'
                or validation.get('stage') != 'validation' or validation.get('test_labels_loaded') is not False
                or validation.get('dataset_sha256') != pins[dataset] or validation.get('seeds') != recipe['seeds']
                or validation.get('weights') != {variant: list(values) for variant, values in weights.items()}
                or any(pins[path] not in validation['inputs'].values() for path in refs.values())):
            raise ValueError('Test ablation settings differ from the published Validation ablations')
    original_stage = source['stages'][stage]
    models = list(original_stage['models'])
    records = {model['run']: model for model in models}
    code = {path: _digest(path) for path in source_files()}

    def artifact(name):
        return pin(source_path.parent/name, source['outputs'][name])

    def verify():
        for path, digest in {**pins, **code}.items():
            if _digest(path) != digest:
                raise ValueError(f'input changed during replay: {path.name}')

    started = datetime.now(timezone.utc)
    view, users, candidates = load_stage(dataset, stage)
    counts = {c.user_id: len(c.problem_ids) for c in candidates}
    if view.view_id != original_stage['view_id'] or _candidate_summary(counts) != original_stage['candidates']:
        raise ValueError(f'{stage} features differ from the published source')
    profiles = build_profiles(view, users, profile_config)
    _, user_map, item_map = _interaction_matrix(view)
    new_rankings = {}
    for seed in recipe['seeds']:
        name = f'bpr/seed-{seed}'
        raw = _reuse_bundle(artifact(f'{stage}/seed-{seed}-factors.npz'), view, user_map, item_map,
                            records[name]['artifacts'], None)
        base = train_hybrid(view, profiles, raw, refs['hybrid_config'])
        for variant, retained in weights.items():
            print(f'{stage.title()} scoring {variant}/seed-{seed} with saved factors.', flush=True)
            scorer = replace(base.scorer, variant=variant, weights=retained)
            bundle = replace(base, model_id=variant, family=variant, primary_source=variant, scorer=scorer)
            new_rankings[variant, seed] = rank_offline(bundle, view, candidates, k=50)

    candidate_ids = {c.user_id: c.candidate_set_id for c in candidates}
    published = json.loads(artifact(f'{stage}/rankings.json').read_text(encoding='utf-8'))
    if any({r['user_id']: r['candidate_set_id'] for r in published[f'bpr/seed-{seed}']} != candidate_ids
           for seed in recipe['seeds']):
        raise ValueError('candidate-set IDs differ from published BPR rankings')
    del published
    verify()
    labels = load_labels(dataset, stage, candidates)
    label_stats = original_stage['labels']
    if (sum(bool(row.problem_ids) for row in labels) != label_stats['users_with_labels']
            or sum(len(row.problem_ids) for row in labels) != label_stats['positive_pairs']):
        raise ValueError(f'{stage} label counts differ from the source')
    truth = 'random_ac_holdout'
    previous = json.loads(artifact(f'{stage}/top-k-summary.json').read_text(encoding='utf-8'))[truth]
    at20, at50 = _published_reports(previous, 20), _published_reports(previous, 50)
    expected = {(model['model'], model['seed']) for model in models}
    if set(at20) != expected or set(at50) != expected:
        raise ValueError('published metrics do not match original model and seed IDs')
    for (family, seed), rows in new_rankings.items():
        prefix = [replace(r, items=r.items[:K]) for r in rows]
        models.append(dict(run=f'{family}/seed-{seed}', model=family, seed=seed,
                           report=_report_summary(evaluate(prefix, labels, profiles, profile_config))))
        at20[family, seed] = evaluate_top20(rows, labels, profiles, profile_config)
        at50[family, seed] = evaluate_top50(rows, labels, profiles, profile_config)
    summary, report = comparison_payload(models, {family: {truth: row} for family, row in _summary(models).items()},
                                         {truth: at20}, top50_by_truth={truth: at50}, stage=stage)
    verify()
    output.mkdir(parents=True)
    write_json(output/'top-k-summary.json', summary)
    (output/'top-k-report.md').write_text(report, encoding='utf-8')
    with gzip.open(output/'ablation-rankings-top50.json.gz', 'xt', encoding='utf-8') as stream:
        json.dump({f'{family}/seed-{seed}': [dict(user_id=row.user_id, candidate_set_id=row.candidate_set_id,
                   items=[_jsonable(vars(i)) for i in row.items]) for row in rows]
                   for (family, seed), rows in new_rankings.items()}, stream, allow_nan=False, separators=(',', ':'))
    manifest = dict(status='complete', artifact_kind=f'random_{stage}_ablations', stage=stage,
                    test_labels_loaded=stage == 'test', original_temporal_test_labels_loaded=False,
                    heldout_labels_used_by_trainers=False, post_test_development=True, new_training_runs=0,
                    new_scoring_runs=len(new_rankings), seeds=recipe['seeds'], ks=[10, 20, 50], weights=weights,
                    dataset_sha256=pins[dataset], view_id=view.view_id, labels=label_stats,
                    started_at=started.isoformat(), finished_at=datetime.now(timezone.utc).isoformat(),
                    models=models, inputs={record_path(p, root): h for p, h in pins.items()},
                    source_checksums={record_path(p, root): h for p, h in code.items()}, environment=_environment(root),
                    outputs={p.name: _digest(p) for p in output.iterdir()})
    write_json(output/'manifest.json', manifest)
    return output/'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    print(f'Complete: {run(parser.parse_args().config)}', flush=True)


if __name__ == '__main__':
    main()
