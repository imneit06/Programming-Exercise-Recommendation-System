"""Resolve config-relative roots consistently for flat and nested config groups."""
from pathlib import Path, PurePosixPath, PureWindowsPath


def _recorded(value: str):
    windows = PureWindowsPath(value)
    return windows if windows.drive or '\\' in value else PurePosixPath(value)


def record_path(path: Path, root: Path) -> str:
    """Path text for a new publication: POSIX repository-relative when inside root."""
    path, root = Path(path).resolve(), Path(root).resolve()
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
        return Path(current_root).joinpath(*path.parts).resolve()
    if type(path) is type(root) and path.is_relative_to(root):
        parts = path.relative_to(root).parts
        if '..' not in parts:
            return Path(current_root).joinpath(*parts).resolve()
    return Path(recorded).resolve()


def config_root(path: Path, *, fallback_levels: int = 0) -> Path:
    path = Path(path).resolve()
    for parent in path.parents:
        if parent.name == 'configs':
            return parent.parent
    # Keep standalone fixture configs, including the collector's older fallback.
    return path.parents[fallback_levels]


def is_archived_config(path: Path) -> bool:
    path = Path(path).resolve()
    for parent in path.parents:
        if parent.name == 'configs':
            return path.relative_to(parent).parts[0] == 'archive'
    return False
