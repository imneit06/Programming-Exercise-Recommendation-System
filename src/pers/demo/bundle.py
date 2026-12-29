"""Prepared demo bundle: package the inputs a local demo needs, and verify them on load.

A bundle holds no label or assignment file, no raw submission and no handle text (only
sha256 of the casefolded handle). It never trains and never uses the network.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil

import duckdb
import numpy as np
import yaml

from pers.core.contracts import AsOfDataset
from pers.core.paths import config_root, record_path, resolve_path
from pers.core.provenance import _digest, _environment, _reference
from pers.evaluation.metrics import _load_band
from pers.experiments.random_ac.preparation import _manifest as _benchmark_manifest, _verified_file
from pers.models.hybrid import load_hybrid_config
from pers.profiles import build_profiles
from pers.recommendation.candidates import _read_view, load_as_of

CONTEXTS = ('temporal', 'random_ac')
MODELS = ('hybrid', 'bpr', 'time_bpr', 'als', 'time_als', 'content', 'popularity')
FACTORS = ('bpr', 'als')  # required in every context
TIME_FACTORS = ('time_bpr', 'time_als')  # optional per context; a context offers the models it has factors for
SEED = 0
SCHEMA_VERSION = '0.1'
ARTIFACT_KIND = 'prepared_demo_bundle'
CONFIG_FILES = {'profiles_config': 'profiles.yaml', 'content_config': 'content.yaml', 'hybrid_config': 'hybrid.yaml'}
CONFIG_NAMES = tuple(CONFIG_FILES)
GROUPS = (('a', 'lịch sử nhiều'), ('b', 'lịch sử ít'), ('c', 'chưa có user factor'))
CANDIDATE_RULES = {
    'temporal': 'Bài có Practice Availability tại mốc dữ liệu và chưa Accepted theo lịch sử đã biết tại mốc đó.',
    'random_ac': ('Catalog cố định của benchmark Random AC trừ mọi bài user đã Accepted trong toàn bộ lịch sử chưa che, '
                  'gồm cả phần bị giữ lại khi đánh giá. Đây là quy tắc ứng viên riêng của demo; mô hình train trên lịch sử đã che.'),
}
SAMPLE_RULE = ('Trên user có user factor BPR và năng lực khác None: A có accepted_problems >= P75, B có <= P25 '
               '(numpy.quantile, linear); C là user không có user factor BPR. Mỗi nhóm chọn user có '
               'sha256(bundle_id|context|group|user_id) nhỏ nhất, loại user đã được chọn cho nhóm trước; không dùng nhãn hay metric.')


class BundleError(ValueError):
    """The demo bundle or its packaging inputs are missing, inconsistent or tampered with."""


@dataclass(frozen=True)
class Sample:
    sample_id: str
    label: str
    group: str
    user_id: str


@dataclass(frozen=True)
class ContextBundle:
    context_id: str
    label: str
    description: str
    view_manifest: Path
    factors: Mapping[str, Path]
    profiles_config: Path
    content_config: Path
    hybrid_config: Path
    history: Path
    users: tuple[str, ...]
    catalog_ids: tuple[str, ...] | None
    samples: tuple[Sample, ...]


@dataclass(frozen=True)
class DemoBundle:
    bundle_id: str
    directory: Path
    manifest: Mapping
    contexts: Mapping[str, ContextBundle]
    handle_index: Mapping[str, str]


def handle_key(handle: str) -> str:
    return hashlib.sha256(handle.strip().casefold().encode()).hexdigest()


def _dump(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n',
                    encoding='utf-8', newline='\n')


def _exact(value, keys, name):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise BundleError(f'invalid {name} fields')
    return value


class _Sources:
    """Resolve pinned {path, sha256} references of the demo config, checking each checksum."""

    def __init__(self, root: Path):
        self.root = root
        self.recorded = {}

    def file(self, value, name: str) -> Path:
        try:
            path, digest = _reference(self.root, value, name)
        except ValueError as error:
            raise BundleError(str(error)) from error
        if not path.is_file():
            raise BundleError(f'{name}: file not found')
        if _digest(path) != digest:
            raise BundleError(f'{name}: checksum mismatch')
        self.recorded[name] = dict(path=record_path(path, self.root), sha256=digest)
        return path


def _read_json(path: Path, name: str):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise BundleError(f'{name}: unreadable JSON') from error


def _copy_view(manifest_path: Path, destination: Path) -> None:
    """Byte-for-byte copy of a published view directory (manifest plus the files it pins)."""
    outputs = _read_json(manifest_path, 'view manifest')['outputs']
    destination.mkdir(parents=True)
    for name in ('manifest.json', *outputs):
        shutil.copyfile(manifest_path.parent / name, destination / name)


def _user_list(value, name: str) -> tuple[str, ...]:
    if (not isinstance(value, list) or not value or any(not isinstance(u, str) or not u for u in value)
            or len(value) != len(set(value))):
        raise BundleError(f'{name}: unique nonempty list of non-empty user IDs required')
    return tuple(value)


def _write_history(events: Path, users, destination: Path) -> None:
    with duckdb.connect() as db:
        db.execute('SET threads=1')
        db.execute('CREATE TABLE history AS SELECT DISTINCT user_id, verdict, problem_id FROM read_parquet(?) '
                   "WHERE verdict IN ('OK', 'SKIPPED') AND user_id IN (SELECT unnest(?::VARCHAR[])) "
                   'ORDER BY user_id, verdict, problem_id', [str(events), list(users)])
        db.execute('COPY history TO ? (FORMAT PARQUET)', [str(destination)])


def _factor_users(path: Path, name: str, events: Path) -> set[str]:
    """Check one factor file and that it was trained on this scoring view; returns its users."""
    with np.load(path, allow_pickle=False) as data:
        if not {'user_factors', 'item_factors', 'users', 'items'} <= set(data.files):
            raise BundleError(f'{name}: factor file lacks required arrays')
        users, items = data['users'], data['items']
        user_factors, item_factors = data['user_factors'], data['item_factors']
    if not len(users) or not len(items):
        raise BundleError(f'{name}: empty factor users/items')
    if user_factors.shape[0] != len(users) or item_factors.shape[0] != len(items):
        raise BundleError(f'{name}: factor rows do not match users/items')
    if not np.isfinite(user_factors).all() or not np.isfinite(item_factors).all():
        raise BundleError(f'{name}: nonfinite factors')
    # Same selection as pers.models.bpr._interaction_matrix, whose sorted users/items index the factor rows.
    with duckdb.connect() as db:
        pairs = db.execute("SELECT DISTINCT user_id, problem_id FROM read_parquet(?) "
                           "WHERE train_activity_eligible AND verdict = 'OK'", [str(events)]).fetchall()
    if ([str(user) for user in users] != sorted({user for user, _ in pairs})
            or [str(item) for item in items] != sorted({item for _, item in pairs})):
        raise BundleError(f'{name}: factor users/items do not match the train-eligible Accepted pairs of the scoring view')
    return {str(user) for user in users}


def _bands(configs: Mapping[str, Path], name: str) -> dict:
    try:
        profile_band, content_band = _load_band(configs['profiles_config']), _load_band(configs['content_config'])
        band, parameters = load_hybrid_config(configs['hybrid_config'])
    except ValueError as error:
        raise BundleError(f'{name}: {error}') from error
    if (profile_band != content_band or parameters['variant'] != 'hybrid'
            or profile_band != (band['delta_low'], band['delta_high'])):
        raise BundleError(f'{name}: profiles, content and hybrid configs must share one challenge band')
    return dict(low=profile_band[0], high=profile_band[1])


def _samples(bundle_id, context, view, users, bpr_users, profiles_config):
    profiles = build_profiles(view, users, profiles_config)
    pool = {u: profiles[u].evidence_counts['accepted_problems'] for u in users
            if u in bpr_users and profiles[u].global_proficiency is not None}
    groups = {'c': [u for u in users if u not in bpr_users], 'a': [], 'b': []}
    if pool:
        high, low = (float(np.quantile(list(pool.values()), q)) for q in (0.75, 0.25))
        groups['a'] = [u for u, n in pool.items() if n >= high]
        groups['b'] = [u for u, n in pool.items() if n <= low]
    samples, counts, taken = [], {}, set()
    for letter, group in GROUPS:
        # Ties can make the A and B groups overlap; one user never represents two groups.
        eligible = [u for u in groups[letter] if u not in taken]
        counts[letter] = dict(eligible=len(eligible), selected=int(bool(eligible)))
        if eligible:
            chosen = min(eligible, key=lambda u: hashlib.sha256(f'{bundle_id}|{context}|{group}|{u}'.encode()).hexdigest())
            taken.add(chosen)
            samples.append(Sample(f'{context}-{letter}', f'User mẫu {letter.upper()}', group, chosen))
    return samples, counts


def _random_view(benchmark_path: Path):
    directory, manifest = _benchmark_manifest(benchmark_path)
    stage = _verified_file(directory, manifest, 'test/manifest.json')
    meta = _read_json(stage, 'test/manifest.json')
    if (meta.get('artifact_kind') != 'random_pair_feature_views' or meta.get('snapshot_id') != manifest['snapshot_id']
            or meta.get('cutoff') != manifest['history_before'] or meta.get('view_id') != manifest['dataset_id'] + '-test'):
        raise BundleError('random benchmark test view contract mismatch')
    view = AsOfDataset(meta['view_id'], meta['snapshot_id'], meta['cutoff'], meta['observed_through'], meta['policy_versions'],
                       {n: stage.parent / (n + '.parquet') for n in ('events', 'problems', 'contests')})
    _read_view(view, include_events=False)
    return view, stage, directory, manifest


def _context(bundle_id, name, spec, sources: _Sources, destination: Path):
    """Copy one context into destination; returns (manifest entry, cohort users)."""
    common = ('label', 'description', 'factors', *CONFIG_NAMES)
    own = ('scoring_view', 'cohort') if name == 'temporal' else ('benchmark', 'full_history_view')
    _exact(spec, (*common, *own), f'context {name}')
    ref = lambda key, value=None: sources.file(spec[key] if value is None else value, f'{name}.{key}')
    configs = {key: ref(key) for key in CONFIG_NAMES}
    timed = [f for f in TIME_FACTORS if isinstance(spec['factors'], dict) and f in spec['factors']]
    _exact(spec['factors'], (*FACTORS, *timed), f'{name}.factors')
    factors = {family: ref(f'factors.{family}', spec['factors'][family]) for family in (*FACTORS, *timed)}
    band = _bands(configs, name)
    try:
        if name == 'temporal':
            manifest_path = ref('scoring_view')
            view = load_as_of(manifest_path, include_events=False)
            cohort = _read_json(ref('cohort'), f'{name}.cohort')
            users = _user_list(cohort.get('user_ids') if isinstance(cohort, dict) else None, f'{name}.cohort user_ids')
            history_events, catalog = view.views['events'], None
        else:
            view, manifest_path, directory, benchmark = _random_view(ref('benchmark'))
            users = _user_list(_read_json(_verified_file(directory, benchmark, 'users.json'), 'users.json'), 'users.json')
            catalog_path = _verified_file(directory, benchmark, 'catalog.json')
            catalog = _read_json(catalog_path, 'catalog.json')
            full = load_as_of(ref('full_history_view'), include_events=False)
            if (full.cutoff, full.snapshot_id) != (view.cutoff, view.snapshot_id):
                raise BundleError(f'{name}: full history view does not match the benchmark cutoff/snapshot')
            pinned = benchmark.get('source_views', {}).get('history', {}).get('sha256')
            full_manifest = full.views['events'].parent / 'manifest.json'
            if pinned is not None and _digest(full_manifest) != pinned:
                raise BundleError(f'{name}.full_history_view: not the history view pinned by the benchmark')
            if pinned is None and full.view_id == view.view_id:
                raise BundleError(f'{name}.full_history_view: must differ from the masked test view')
            history_events = full.views['events']
    except (KeyError, TypeError, ValueError) as error:
        if isinstance(error, BundleError):
            raise
        raise BundleError(f'{name}: invalid source view: {error}') from error
    bpr_users = {family: _factor_users(path, f'{name}.factors.{family}', view.views['events'])
                 for family, path in factors.items()}['bpr']
    destination.mkdir(parents=True)
    _copy_view(manifest_path, destination / 'view')
    for family, path in factors.items():
        shutil.copyfile(path, destination / f'{family}-seed-{SEED}-factors.npz')
    for key, path in configs.items():
        shutil.copyfile(path, destination / CONFIG_FILES[key])
    _write_history(history_events, users, destination / 'history.parquet')
    _dump(destination / 'users.json', list(users))
    if catalog is not None:
        shutil.copyfile(catalog_path, destination / 'catalog.json')
    samples, counts = _samples(bundle_id, name, view, users, bpr_users, configs['profiles_config'])
    _dump(destination / 'samples.json', [vars(s) for s in samples])
    entry = dict(label=spec['label'], description=spec['description'], data_as_of=view.cutoff.isoformat(),
                 view_id=view.view_id, snapshot_id=view.snapshot_id, band=band, seed=SEED,
                 candidate_rule=CANDIDATE_RULES[name], sample_rule=SAMPLE_RULE, sample_counts=counts)
    return entry, users


def package_demo(config_path: Path) -> Path:
    """Build an immutable bundle under <output_root>/<bundle_id>/ and return its manifest path."""
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    _exact(data, ('schema_version', 'bundle_id', 'output_root', 'handle_aliases', 'contexts'), 'demo config')
    if data['schema_version'] != SCHEMA_VERSION:
        raise BundleError('unsupported demo config version')
    bundle_id = data['bundle_id']
    if not isinstance(bundle_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', bundle_id):
        raise BundleError('invalid bundle_id')
    _exact(data['contexts'], CONTEXTS, 'contexts')
    if not isinstance(data['output_root'], str):
        raise BundleError('output_root required')
    target = resolve_path(root, data['output_root']) / bundle_id
    if target.exists():
        raise BundleError(f'bundle directory already exists: {target}')
    sources = _Sources(root)
    sources.recorded['demo_config'] = dict(path=record_path(config_path, root), sha256=_digest(config_path))
    aliases = sources.file(data['handle_aliases'], 'handle_aliases')
    target.mkdir(parents=True)
    try:
        entries, cohorts = {}, {}
        for name in CONTEXTS:
            entries[name], cohorts[name] = _context(bundle_id, name, data['contexts'][name], sources, target / name)
        index, ambiguous = _handle_index(aliases, {u for users in cohorts.values() for u in users})
        _dump(target / 'handles.json', index)
        outputs = {p.relative_to(target).as_posix(): _digest(p) for p in sorted(target.rglob('*')) if p.is_file()}
        if any('label' in name.lower() or 'assignment' in name.lower() for name in outputs):
            raise BundleError('bundle must not contain label or assignment files')
        manifest = dict(schema_version=SCHEMA_VERSION, artifact_kind=ARTIFACT_KIND, status='complete', bundle_id=bundle_id,
                        created_at=datetime.now(timezone.utc).isoformat(), environment=_environment(root),
                        sources=sources.recorded, contexts=entries, ambiguous_handle_keys=ambiguous, outputs=outputs)
        _dump(target / 'manifest.json', manifest)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target / 'manifest.json'


def _handle_index(aliases: Path, cohort_users: set[str]):
    with duckdb.connect() as db:
        rows = db.execute('SELECT DISTINCT user_id, handle FROM read_parquet(?) WHERE handle IS NOT NULL', [str(aliases)]).fetchall()
    owners = {}
    for user_id, handle in rows:
        if user_id in cohort_users:
            owners.setdefault(handle_key(handle), set()).add(user_id)
    index = {key: next(iter(users)) for key, users in sorted(owners.items()) if len(users) == 1}
    return index, len(owners) - len(index)


def load_bundle(directory: Path) -> DemoBundle:
    """Verify the manifest, the exact file set and every checksum, then expose the bundle."""
    try:
        return _load(Path(directory))
    except (KeyError, TypeError, AttributeError) as error:
        raise BundleError(f'manifest.json: malformed ({type(error).__name__}: {error})') from error


def _load(directory: Path) -> DemoBundle:
    manifest = _read_json(directory / 'manifest.json', 'manifest.json')
    if (not isinstance(manifest, dict) or manifest.get('status') != 'complete'
            or manifest.get('artifact_kind') != ARTIFACT_KIND or manifest.get('schema_version') != SCHEMA_VERSION):
        raise BundleError('manifest.json: complete prepared_demo_bundle required')
    if not isinstance(manifest.get('bundle_id'), str) or not manifest['bundle_id']:
        raise BundleError('manifest.json: bundle_id missing')
    outputs, contexts_info = manifest.get('outputs'), manifest.get('contexts')
    if not isinstance(outputs, dict) or not isinstance(contexts_info, dict):
        raise BundleError('manifest.json: outputs and contexts mappings required')
    for name in sorted(outputs):
        if 'label' in name.lower() or 'assignment' in name.lower():
            raise BundleError(f'{name}: label or assignment files are not allowed in a bundle')
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()} - {'manifest.json'}
    for name in sorted(set(outputs) - actual):
        raise BundleError(f'{name}: listed in manifest but missing')
    for name in sorted(actual - set(outputs)):
        raise BundleError(f'{name}: file is not listed in manifest')
    for name, digest in outputs.items():
        if _digest(directory / name) != digest:
            raise BundleError(f'{name}: checksum mismatch')
    contexts = {}
    for name in CONTEXTS:
        info = contexts_info.get(name)
        keys = ('label', 'description', 'data_as_of', 'view_id', 'snapshot_id', 'band', 'seed', 'candidate_rule', 'sample_rule', 'sample_counts')
        if not isinstance(info, dict) or any(key not in info for key in keys):
            raise BundleError(f'manifest.json: context {name} incomplete')
        if not isinstance(info['label'], str) or not isinstance(info['description'], str):
            raise BundleError(f'manifest.json: context {name} label/description must be text')
        base = directory / name
        paths = dict(view_manifest=base / 'view/manifest.json', history=base / 'history.parquet',
                     **{key: base / file for key, file in CONFIG_FILES.items()})
        factors = {family: base / f'{family}-seed-{SEED}-factors.npz' for family in (*FACTORS, *TIME_FACTORS)}
        factors = {family: path for family, path in factors.items()
                   if family in FACTORS or path.relative_to(directory).as_posix() in outputs}
        catalog_path = directory / 'random_ac/catalog.json'
        required = [*paths.values(), *factors.values(), base / 'users.json', base / 'samples.json']
        required += [catalog_path] if name == 'random_ac' else []
        for path in required:
            if path.relative_to(directory).as_posix() not in outputs:
                raise BundleError(f'{path.relative_to(directory).as_posix()}: required file missing from bundle')
        users = _user_list(_read_json(base / 'users.json', f'{name}/users.json'), f'{name}/users.json')
        rows = _read_json(base / 'samples.json', f'{name}/samples.json')
        if not isinstance(rows, list):
            raise BundleError(f'{name}/samples.json: list required')
        try:
            samples = tuple(Sample(**row) for row in rows)
        except TypeError as error:
            raise BundleError(f'{name}/samples.json: invalid sample rows') from error
        for sample in samples:
            if not all(isinstance(v, str) for v in vars(sample).values()) or sample.user_id not in set(users):
                raise BundleError(f'{name}/samples.json: sample user must be a string listed in users.json')
        catalog = tuple(_read_json(catalog_path, 'random_ac/catalog.json')) if name == 'random_ac' else None
        contexts[name] = ContextBundle(name, info['label'], info['description'], factors=factors, users=users,
                                       catalog_ids=catalog, samples=samples, **paths)
    handles = _read_json(directory / 'handles.json', 'handles.json')
    if not isinstance(handles, dict):
        raise BundleError('handles.json: mapping required')
    return DemoBundle(manifest['bundle_id'], directory, manifest, contexts, handles)
