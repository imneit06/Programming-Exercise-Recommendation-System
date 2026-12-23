"""CLI for the supplementary chronological AC-pair benchmark."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from pers.core.paths import config_root, record_path, resolve_path
from pers.core.provenance import _digest, _environment, _reference, source_files
from pers.evaluation.metrics import _load_band
from pers.experiments.per_user_temporal.preparation import prepare_dataset
from pers.experiments.random_ac.preparation import CHRONOLOGICAL_POLICY as POLICY, STAGES, _manifest, write_json
from pers.experiments.random_ac.runner import _stage

BASELINES = ('popularity', 'content', 'bpr', 'itemknn', 'als')
INPUTS = ('audit', 'random_benchmark_manifest', 'history_manifest', 'catalog_manifest')
MODEL_CONFIGS = ('profiles_config', 'content_config', 'bpr_config', 'additional_cf_config')
LIMITATIONS = ('cross_user_temporal_leakage', 'future_item_leakage', 'future_metadata_leakage')


def _checked_config(config_path, *, for_run):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    config_sha = _digest(config_path)
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    keys = {'schema_version', 'dataset_root', 'output', 'seed', *INPUTS, *MODEL_CONFIGS}
    if not isinstance(config, dict) or set(config) != keys or config['schema_version'] != '0.1':
        raise ValueError('invalid chronological benchmark config')
    seed = config['seed']
    if type(seed) is not int or seed < 0:
        raise ValueError('chronological benchmark requires one nonnegative model seed')
    dataset = resolve_path(root, config['dataset_root'])
    output = resolve_path(root, config['output'])
    if not dataset.is_relative_to(root / 'data' / 'benchmarks') or not output.is_relative_to(root / 'output'):
        raise ValueError('chronological artifact paths must stay in data/benchmarks and output')

    # A model run consumes only the prepared dataset, its audit, and model configuration.
    names = ('audit', *MODEL_CONFIGS) if for_run else (*INPUTS, *MODEL_CONFIGS)
    refs = {name: _reference(root, config[name], name) for name in names}
    pins = {config_path: config_sha, **dict(refs.values())}
    sources = {path: _digest(path) for path in source_files()}

    def verify():
        if any(_digest(path) != digest for path, digest in (pins | sources).items()):
            raise ValueError('chronological benchmark input or source checksum mismatch')

    verify()
    return root, dataset, output, seed, {name: ref[0] for name, ref in refs.items()}, pins, sources, verify


def prepare(config_path):
    root, dataset, _, _, refs, pins, _, verify = _checked_config(config_path, for_run=False)
    return prepare_dataset(dataset, *(refs[name] for name in INPUTS),
                           pins[Path(config_path).resolve()], root, verify)


def run(config_path, *, stage=None):
    root, dataset, output, seed, refs, pins, sources, verify = _checked_config(config_path, for_run=True)
    selected = tuple(STAGES) if stage is None else (stage,)
    if any(name not in STAGES for name in selected):
        raise ValueError('unsupported chronological stage')
    if stage is not None:
        output = output.with_name(f'{output.name}-{stage}')
    if output.exists():
        raise ValueError('chronological run output already exists')
    dataset_manifest = dataset / 'manifest.json'
    pins[dataset_manifest] = _digest(dataset_manifest)
    _, meta = _manifest(dataset_manifest, policy=POLICY)
    if (meta['benchmark_config_sha256'] != pins[Path(config_path).resolve()]
            or meta['audit_sha256'] != pins[refs['audit']]):
        raise ValueError('prepared chronology config or audit binding mismatch')
    configs = {name: refs[name] for name in MODEL_CONFIGS}
    if _load_band(configs['profiles_config']) != _load_band(configs['content_config']):
        raise ValueError('chronological reference/content band mismatch')

    for name in ('users.json', 'catalog.json'):
        pins[dataset / name] = meta['outputs'][name]
    verify()
    started = datetime.now(timezone.utc).isoformat()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=output.name + '-', dir=output.parent) as scratch:
        staging = Path(scratch) / 'run'
        staging.mkdir()
        stages = {}
        for name in selected:
            target = staging / name
            target.mkdir()
            stages[name] = _stage(dataset_manifest, name, configs, [seed], target, verify, BASELINES,
                                  extended_k=50, benchmark_policy=POLICY)
            expected = meta['stages'][name]['audit']['coverage']
            if (stages[name]['labels']['positive_pairs'] != expected['labels_in_candidates']
                    or stages[name]['labels']['users_with_labels'] != expected['users_with_labels']
                    or any(stages[name]['candidates'][key] != value for key, value in expected['candidate_counts'].items())):
                raise ValueError(f'{name} scoring cohort or candidate counts differ from audit')
            for file, digest in meta['outputs'].items():
                if file.startswith(f'{name}/') or file == f'{name}-labels.json':
                    pins[dataset / file] = digest
            verify()
        write_json(staging / 'summary.json', {name: result['summary'] for name, result in stages.items()})
        links = '\n'.join(f'- [{name.title()}](./{name}/top-k-report.md)' for name in selected)
        (staging / 'report.md').write_text(
            '# Per-User Temporal AC-pair 70/15/15\n\n'
            'Benchmark bổ trợ trên catalog cố định của Random AC với full ranking ở K = 10, 20 và 50. '
            'Đọc NDCG và Band Ratio cùng nhau để đối chiếu đánh đổi ranking–challenge.\n\n'
            f'Model seed cố định của BPR-MF và ALS là `{seed}`. '
            'Mỗi stage fit mô hình trên AC catalog quan sát được.\n\n'
            'Model dùng chung có thể học từ tương tác xảy ra sau biên của user khác. '
            'Catalog, rating và tags cố định có thể đến từ sau biên sự kiện của user. '
            'Các giới hạn này chi phối diễn giải khi so sánh với Historical Temporal v2.\n\n'
            f'{links}\n', encoding='utf-8')
        verify()
        write_json(staging / 'manifest.json', dict(status='complete', artifact_kind='chronological_benchmark_run',
            protocol_kind=POLICY, run_id=output.name, started_at=started,
            finished_at=datetime.now(timezone.utc).isoformat(), models=BASELINES, model_seed=seed,
            executed_stages=list(selected), ks=[10, 20, 50], limitations=LIMITATIONS,
            original_temporal_test_labels_loaded=False, heldout_labels_used_by_trainers=False,
            environment=_environment(root), stages=stages,
            inputs={record_path(path, root): digest for path, digest in sorted(pins.items())},
            source_checksums={record_path(path, root): digest for path, digest in sources.items()},
            outputs={p.relative_to(staging).as_posix(): _digest(p) for p in staging.rglob('*') if p.is_file()}))
        staging.rename(output)
    return output / 'manifest.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'run'))
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--stage', choices=tuple(STAGES), help='Optional single stage for run')
    args = parser.parse_args()
    if args.action == 'prepare' and args.stage is not None:
        parser.error('--stage applies only to run')
    result = prepare(args.config) if args.action == 'prepare' else run(args.config, stage=args.stage)
    print(f'Complete: {result}', flush=True)


if __name__ == '__main__':
    main()
