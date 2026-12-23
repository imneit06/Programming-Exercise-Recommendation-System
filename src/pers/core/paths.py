"""Resolve config-relative roots consistently for flat and nested config groups."""
from functools import lru_cache
from pathlib import Path, PurePosixPath, PureWindowsPath
import json
import hashlib
import re


def _recorded(value: str):
    windows = PureWindowsPath(value)
    return windows if windows.drive or '\\' in value else PurePosixPath(value)


def relocation_config(root: Path) -> Path | None:
    """Optional checkout-owned data layout map, separate from immutable manifests."""
    root=Path(root).resolve()
    path=root/'configs/path-relocations.json'
    if not path.is_file():return None
    if not path.resolve().is_relative_to(root):raise ValueError('relocation config escapes workspace')
    return path


def _artifact_aliases(root: Path, registry_text: str | None):
    """Keep checkout artifact moves separate from the pinned data-layout registry."""
    if registry_text is None:
        return []
    data = json.loads(registry_text)
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'aliases'}
            or data['schema_version'] != '0.1' or not isinstance(data['aliases'], list)):
        raise ValueError('invalid artifact relocation config')
    def prefix(value, scope, minimum):
        if (not isinstance(value, str) or '\\' in value or PureWindowsPath(value).drive
                or any(p in ('', '.', '..') for p in value.split('/'))
                or len(PurePosixPath(value).parts) < minimum
                or PurePosixPath(value).parts[:len(scope)] != scope):
            raise ValueError('artifact relocation must stay within supported data/run/output scopes')
        return root.joinpath(*PurePosixPath(value).parts)
    aliases = []
    for row in data['aliases']:
        if not isinstance(row, dict) or set(row) != {'source', 'target'}:
            raise ValueError('invalid artifact relocation fields')
        raw_source = row['source'] if isinstance(row['source'], str) else ''
        raw_target = row['target'] if isinstance(row['target'], str) else ''
        if raw_source.startswith(('data/processed/', 'data/splits/')):
            scope = PurePosixPath(raw_target).parts[:2]
            if scope not in (('data', 'processed'), ('data', 'splits')):
                raise ValueError('data artifact target must be under data/processed or data/splits')
            source = prefix(raw_source, ('data',), 3)
            target = prefix(raw_target, scope, 4)
        elif raw_source.startswith('output/benchmarks/random/'):
            source = prefix(raw_source, ('output', 'benchmarks', 'random'), 5)
            dataset = source.relative_to(root).parts[3]
            stage = source.name.rsplit('-', 1)[-1]
            if stage not in ('validation', 'test'):
                stage = 'combined'
            if dataset not in ('cf1000', 'cf5000'):
                raise ValueError('unsupported random artifact dataset')
            target = prefix(raw_target, ('output', dataset, 'random-ac', stage), 5)
        elif raw_source.startswith('output/data-preparation/'):
            source = prefix(raw_source, ('output', 'data-preparation'), 3)
            scope = 'preparation' if raw_target.startswith('output/preparation/') else 'data-preparation'
            target = prefix(raw_target, ('output', scope), 4)
        else:
            source = (prefix(raw_source, ('output', 'validation'), 4) if raw_source.startswith('output/')
                      else prefix(raw_source, ('artifacts', 'runs'), 3))
            parts = PurePosixPath(raw_target).parts
            if len(parts) > 1 and parts[1] in ('cf1000', 'cf5000'):
                target = prefix(raw_target, ('output', parts[1], 'temporal', 'validation'), 6)
            else:
                target = prefix(raw_target, ('output', 'validation'), 4)
        if any(source.is_relative_to(s) or s.is_relative_to(source) for s, _ in aliases):
            raise ValueError('overlapping artifact relocation sources')
        aliases.append((source, target))
    return aliases


def _config_aliases(root: Path):
    """Exact file aliases preserve the bytes pinned by old recipe references."""
    registry = root / 'configs/config-relocations.json'
    if not registry.is_file():
        return {}
    if not registry.resolve().is_relative_to(root):
        raise ValueError('config relocation registry escapes workspace')
    data = json.loads(registry.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'aliases'}
            or data['schema_version'] != '0.1' or not isinstance(data['aliases'], list)):
        raise ValueError('invalid config relocation registry')

    def config_file(value):
        if (not isinstance(value, str) or '\\' in value or PureWindowsPath(value).drive
                or any(part in ('', '.', '..') for part in value.split('/'))
                or len(PurePosixPath(value).parts) < 2
                or PurePosixPath(value).parts[0] != 'configs'
                or PurePosixPath(value).suffix not in ('.yaml', '.yml')):
            raise ValueError('config relocation requires safe repository-relative YAML files')
        return root.joinpath(*PurePosixPath(value).parts)

    aliases = {}
    for row in data['aliases']:
        if not isinstance(row, dict) or set(row) != {'source', 'target', 'sha256'}:
            raise ValueError('invalid config relocation fields')
        source, target = config_file(row['source']), config_file(row['target'])
        if source == target or source in aliases:
            raise ValueError('duplicate or self-referencing config relocation')
        if not isinstance(row['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', row['sha256']):
            raise ValueError('invalid config relocation checksum')
        aliases[source] = (target, row['sha256'])
    if any(target in aliases for target, _ in aliases.values()):
        raise ValueError('chained/cyclic config relocations are not supported')
    return aliases


@lru_cache(maxsize=16)
def _relocation_aliases(root: Path, artifact_text: str | None, data_text: str | None):
    """Reuse prefix validation only for an unchanged pair of registry contents."""
    aliases = _artifact_aliases(root, artifact_text)
    data = (json.loads(data_text) if data_text is not None
            else dict(schema_version='0.1', aliases=[]))
    if not isinstance(data,dict) or set(data)!={'schema_version','aliases'} or data['schema_version']!='0.1' or not isinstance(data['aliases'],list):
        raise ValueError('invalid path relocation config')
    def prefix(value):
        if (not isinstance(value,str) or '\\' in value or PureWindowsPath(value).drive
                or PurePosixPath(value).is_absolute() or any(p in ('','.','..') for p in value.split('/'))
                or len(PurePosixPath(value).parts)<2 or PurePosixPath(value).parts[0]!='data'):
            raise ValueError('relocation prefixes must be safe repository-relative data paths')
        return root.joinpath(*PurePosixPath(value).parts)
    for row in data['aliases']:
        if not isinstance(row,dict) or set(row)!={'source','target'}:raise ValueError('invalid relocation fields')
        source,target=prefix(row['source']),prefix(row['target'])
        if source==target:raise ValueError('relocation cannot point to itself')
        if any(source.is_relative_to(s) or s.is_relative_to(source) for s,_ in aliases):
            raise ValueError('overlapping relocation sources')
        aliases.append((source,target))
    if any(target.is_relative_to(source) or source.is_relative_to(target) for _,target in aliases for source,_ in aliases):
        raise ValueError('chained/cyclic relocations are not supported')
    return tuple(aliases)


def resolve_path(root: Path, value: str | Path) -> Path:
    """Resolve missing legacy data paths through explicit one-hop prefix aliases.

    Existing files and paths outside this checkout retain normal Path semantics.
    Callers still verify the pinned checksum of the returned file.
    """
    root=Path(root).resolve()
    path=Path(value)
    path=(path if path.is_absolute() else root/path).resolve()
    config_aliases = _config_aliases(root) if path.is_relative_to(root / 'configs') else {}
    if not path.exists() and path in config_aliases:
        target, digest = config_aliases[path]
        target = target.resolve()
        if not target.is_relative_to(root / 'configs'):
            raise ValueError('config relocation escapes configs')
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError('relocated config checksum mismatch')
        return target
    registry = relocation_config(root)
    artifact_registry = root/'configs/artifact-relocations.json'
    artifact_text = None
    if artifact_registry.is_file():
        if not artifact_registry.resolve().is_relative_to(root):
            raise ValueError('artifact relocation config escapes workspace')
        artifact_text = artifact_registry.read_text(encoding='utf-8')
    data_text = registry.read_text(encoding='utf-8') if registry is not None else None
    aliases = _relocation_aliases(root, artifact_text, data_text)
    if path.exists() or not path.is_relative_to(root):return path
    for source,target in aliases:
        if path.is_relative_to(source):
            scope = root/'output' if target.is_relative_to(root/'output') else root/'data'
            target=target.resolve()
            relocated=(target/path.relative_to(source)).resolve()
            if not target.is_relative_to(scope) or not relocated.is_relative_to(target):
                raise ValueError('relocated data path escapes its workspace target')
            return relocated
    return path


# Older pinned recipes keep their original output roots. Only publication paths
# use these defaults. Reads of completed runs use the exact relocation registry.
_TEMPORAL_OUTPUT_ROOTS = {
    'artifacts/runs': ('cf1000', 'runs'),
    'output/validation/baselines': ('cf5000', 'runs'),
    'output/validation/bpr-fixed': ('cf5000', 'runs'),
    'output/validation/analyses': ('cf1000', 'analyses'),
    'output/validation/cf1000/analyses': ('cf1000', 'analyses'),
    'output/validation/cf1000/main-models': ('cf1000', 'runs'),
    'output/validation/cf1000/dual-ground-truth': ('cf1000', 'runs'),
    'output/validation/dual-ground-truth': ('cf1000', 'runs'),
    'output/validation/cf5000': ('cf5000', 'analyses'),
    'output/validation/bpr-selection': ('cf1000', 'selection'),
    'output/validation/hybrid-selection': ('cf1000', 'selection'),
    'output/validation/proficiency-band': ('cf1000', 'analyses'),
}


def resolve_output(root: Path, run_path: str | Path, *, random_stage: str | None = None) -> Path:
    """Resolve a complete run path, preserving duplicate-run checks after moves."""
    root = Path(root).resolve()
    path = resolve_path(root, run_path)
    if path.exists() or not path.is_relative_to(root):
        return path
    parent = path.parent.relative_to(root).as_posix()
    if parent in _TEMPORAL_OUTPUT_ROOTS:
        dataset, group = _TEMPORAL_OUTPUT_ROOTS[parent]
        path = root/'output'/dataset/'temporal'/'validation'/group/path.name
    elif parent in ('output/data-preparation', 'output/data-preparation/cf5000'):
        path = root/'output/preparation/cf5000'/path.name
    elif random_stage is not None and parent in (
            'output/benchmarks/random/cf1000', 'output/benchmarks/random/cf5000',
            'output/cf1000/random-ac', 'output/cf5000/random-ac'):
        if random_stage not in ('validation', 'test', 'combined'):
            raise ValueError('unsupported random output stage')
        dataset = path.parent.parent.name if path.parent.name == 'random-ac' else path.parent.name
        path = root/'output'/dataset/'random-ac'/random_stage/path.name
    return path.resolve()


def record_path(path: Path, root: Path) -> str:
    """Path text for a new publication: POSIX repository-relative when inside root."""
    path, root = resolve_path(root,path), Path(root).resolve()
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix() or '.'
    return str(path)


def rebase_recorded(recorded: str, recorded_root: str, current_root: Path) -> Path:
    """Map a path recorded in a publication onto this checkout.

    New publications record repository-relative paths, resolved against
    ``current_root``. Older published manifests keep their original absolute
    paths byte-for-byte; only a path inside the recorded repository root is
    re-anchored by its root-relative part. Anything else resolves unchanged so
    the caller's comparison still fails. Checksums remain the caller's job.
    """
    path, root = _recorded(recorded), _recorded(recorded_root)
    if not path.is_absolute():
        return resolve_path(current_root,Path(current_root).joinpath(*path.parts))
    if type(path) is type(root) and path.is_relative_to(root):
        parts = path.relative_to(root).parts
        if '..' not in parts:
            return resolve_path(current_root,Path(current_root).joinpath(*parts))
    native=Path(recorded)
    # An unmatched foreign absolute path must not become root-relative on another OS.
    return resolve_path(current_root,native) if native.is_absolute() else native.resolve()


def config_root(path: Path, *, fallback_levels: int = 0) -> Path:
    path = Path(path).resolve()
    for parent in path.parents:
        if parent.name == 'configs':
            return parent.parent
    # Review packets store runnable draft YAML outside configs/. Require both
    # project markers; standalone fixtures keep the older fallback below.
    for parent in path.parents:
        if (parent/'AGENTS.md').is_file() and (parent/'pyproject.toml').is_file():
            return parent
    # Keep standalone fixture configs, including the collector's older fallback.
    return path.parents[fallback_levels]


def is_archived_config(path: Path) -> bool:
    path = Path(path).resolve()
    path = resolve_path(config_root(path), path)
    for parent in path.parents:
        if parent.name == 'configs':
            return path.relative_to(parent).parts[0] == 'archive'
    return False
