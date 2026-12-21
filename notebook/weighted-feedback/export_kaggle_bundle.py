"""Package only the inputs required by the seed-0 Validation runs of one dataset (cf1000 or cf5000)."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_STORED, ZipFile

import yaml


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DATASETS = {
    'cf1000': dict(
        protocol='configs/protocols/cf1000-historical-v2',
        frozen='data/frozen/cf1000-historical-v2',
        train='data/splits/cf1000/temporal/as-of-2025-02-01',
        labels='output/preparation/cf1000/p09-cf1000-february-validation-prepared-v1',
        random='data/benchmarks/random/cf1000-ac-pair-v1',
        review='artifacts/reviews/g2-approval-cf1000-historical-v2'),
    'cf5000': dict(
        protocol='configs/protocols/cf5000-historical-v2',
        frozen='data/frozen/cf5000-historical-v2',
        train='data/splits/cf5000/temporal/as-of-2024-12-01',
        labels='output/preparation/cf5000/cf5000-historical-v2-validation-acmsguru',
        random='data/benchmarks/random/cf5000-ac-pair-v1',
        review='artifacts/reviews/cf5000-g2-approval-v2'),
}


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(block)
    return sha.hexdigest()


def publication_files(directory, selected=None):
    manifest_path = ROOT / directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    names = manifest['outputs'] if selected is None else selected(manifest['outputs'])
    for name in names:
        candidate = ROOT / directory / name
        if not candidate.resolve().is_relative_to((ROOT / directory).resolve()):
            raise ValueError(f'Unsafe publication path: {name}')
        yield candidate
    yield manifest_path


def recipe_configs(recipe):
    """Config files pinned by the temporal recipe, which the random recipe also reads."""
    data = yaml.safe_load((ROOT / recipe / 'temporal-seed0.yaml').read_text(encoding='utf-8'))
    return [data[name]['path'] for name in ('profiles_config', 'content_config', 'bpr_config', 'additional_cf_config')]


def bundle_files(dataset, protocols):
    cfg = DATASETS[dataset]
    recipe = f'configs/experiments/{dataset}/weighted-feedback'
    paths = set((ROOT / 'src/pers').rglob('*.py'))
    paths.update(ROOT / name for name in (
        'README.md', 'AGENTS.md', 'pyproject.toml',
        'configs/path-relocations.json', 'configs/config-relocations.json',
        'configs/artifact-relocations.json',
        f'{recipe}/temporal-seed0.yaml', f'{recipe}/random-seed0.yaml',
        'notebook/weighted-feedback/requirements-kaggle.txt',
        *recipe_configs(recipe)))
    if 'temporal' in protocols:
        protocol, review = cfg['protocol'], cfg['review']
        paths.update(ROOT / name for name in (
            f'{protocol}/protocol.yaml', f'{protocol}/freeze-inputs.yaml',
            f'{protocol}/validation-run.yaml', f'{protocol}/study-policy.json',
            f'{review}/gate-review.json', f'{review}/g2-review.json'))
        for directory in (cfg['frozen'], cfg['train'], cfg['labels']):
            paths.update(publication_files(directory))
    if 'random' in protocols:
        paths.update(publication_files(cfg['random'], lambda names: [n for n in names if
            n in {'users.json', 'catalog.json', 'validation-labels.json'} or n.startswith('validation/')]))
    for path in paths:
        if not path.is_file() or not path.resolve().is_relative_to(ROOT):
            raise FileNotFoundError(f'Missing or unsafe input: {path}')
    if 'temporal' in protocols:
        frozen = json.loads((ROOT / cfg['frozen'] / 'manifest.json').read_bytes())
        prepared = ROOT / cfg['labels'] / 'manifest.json'
        if digest(prepared) != frozen['evaluation_inputs']['validation_manifest']['sha256']:
            raise ValueError('Prepared Validation manifest differs from its frozen checksum')
        outputs = json.loads(prepared.read_bytes())['outputs']
        for name in ('per_user.json', 'report.md', 'summary.json'):
            if digest(prepared.parent / name) != outputs[name]:
                raise ValueError(f'Prepared Validation text output differs from published checksum: {name}')
    return sorted(paths)


def git(*args):
    result = subprocess.run(['git', *args], cwd=ROOT, text=True, capture_output=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def encode_upload(archive_path, destination):
    """Text transport keeps Kaggle from automatically extracting nested .gz files."""
    with ZipFile(archive_path) as archive:
        manifest = json.loads(archive.read('bundle-manifest.json'))
        if set(archive.namelist()) != set(manifest['files']) | {'bundle-manifest.json'}:
            raise ValueError('Incomplete source bundle')
    with archive_path.open('rb') as source, destination.open('xb') as target:
        for block in iter(lambda: source.read(3 * 1024 * 1024), b''):
            target.write(base64.b64encode(block) + b'\n')
    print(f'Kaggle upload file: {destination.resolve()}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', choices=sorted(DATASETS), default='cf1000')
    parser.add_argument('--protocols', nargs='+', choices=['temporal', 'random'], default=['temporal', 'random'])
    parser.add_argument('--check', action='store_true', help='List size and check input paths only')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--encode-kaggle', action='store_true',
                        help='Convert an existing input ZIP to a single Kaggle transport file')
    args = parser.parse_args()
    output = args.output or HERE / f'weighted-feedback-{args.dataset}-seed0.zip'
    if args.encode_kaggle:
        encode_upload(output, output.parent / f'codeforces-{args.dataset}-validation-benchmark.bundle.txt')
        return
    files = bundle_files(args.dataset, args.protocols)
    size = sum(path.stat().st_size for path in files)
    print(f'{len(files)} files; {size / 1024**2:.1f} MiB (Validation only).')
    if args.check:
        return
    manifest = dict(scope=f'{args.dataset}-weighted-feedback-validation-seed0', protocols=sorted(args.protocols),
                    code_revision=git('rev-parse', 'HEAD'), working_tree_dirty=bool(git('status', '--short')),
                    files={})
    # Use stored ZIP: Parquet and the per-user JSON.gz files are already compressed.
    with ZipFile(output, 'x', compression=ZIP_STORED) as archive:
        for path in files:
            name = path.relative_to(ROOT).as_posix()
            manifest['files'][name] = digest(path)
            archive.write(path, name)
        archive.writestr('bundle-manifest.json', json.dumps(manifest, indent=2))
    print(f'Created {output.resolve()}')


if __name__ == '__main__':
    main()
