"""Resolve config-relative roots consistently for flat and nested config groups."""
from pathlib import Path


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
