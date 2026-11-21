"""Resolve config-relative roots consistently for flat and nested config groups."""
from pathlib import Path, PurePosixPath, PureWindowsPath
import json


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


def _artifact_aliases(root: Path):
    """Keep result moves separate from the immutable, pinned data-layout registry."""
    registry = root/'configs/artifact-relocations.json'
    if not registry.is_file():
        return []
    if not registry.resolve().is_relative_to(root):
        raise ValueError('artifact relocation config escapes workspace')
    data = json.loads(registry.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'aliases'}
            or data['schema_version'] != '0.1' or not isinstance(data['aliases'], list)):
        raise ValueError('invalid artifact relocation config')
    def prefix(value, scope, minimum):
        if (not isinstance(value, str) or '\\' in value or PureWindowsPath(value).drive
                or any(p in ('', '.', '..') for p in value.split('/'))
                or len(PurePosixPath(value).parts) < minimum
                or PurePosixPath(value).parts[:2] != scope):
            raise ValueError('artifact relocation must stay within supported run/output scopes')
        return root.joinpath(*PurePosixPath(value).parts)
    aliases = []
    for row in data['aliases']:
        if not isinstance(row, dict) or set(row) != {'source', 'target'}:
            raise ValueError('invalid artifact relocation fields')
        preparation = isinstance(row['source'], str) and row['source'].startswith('output/data-preparation/')
        output_scope = ('output', 'data-preparation' if preparation else 'validation')
        output_source = isinstance(row['source'], str) and row['source'].startswith('output/')
        source = prefix(row['source'], output_scope if output_source else ('artifacts', 'runs'),
                        3 if preparation or not output_source else 4)
        target = prefix(row['target'], output_scope, 4)
        if any(source.is_relative_to(s) or s.is_relative_to(source) for s, _ in aliases):
            raise ValueError('overlapping artifact relocation sources')
        aliases.append((source, target))
    return aliases


def resolve_path(root: Path, value: str | Path) -> Path:
    """Resolve missing legacy data paths through explicit one-hop prefix aliases.

    Existing files and paths outside this checkout retain normal Path semantics.
    Callers still verify the pinned checksum of the returned file.
    """
    root=Path(root).resolve()
    path=Path(value)
    path=(path if path.is_absolute() else root/path).resolve()
    registry=relocation_config(root)
    aliases = _artifact_aliases(root)
    data = (json.loads(registry.read_text(encoding='utf-8')) if registry is not None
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
    if path.exists() or not path.is_relative_to(root):return path
    for source,target in aliases:
        if path.is_relative_to(source):
            target=target.resolve()
            relocated=(target/path.relative_to(source)).resolve()
            if not target.is_relative_to(root) or not relocated.is_relative_to(target):
                raise ValueError('relocated data path escapes its workspace target')
            return relocated
    return path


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
    for parent in path.parents:
        if parent.name == 'configs':
            return path.relative_to(parent).parts[0] == 'archive'
    return False
