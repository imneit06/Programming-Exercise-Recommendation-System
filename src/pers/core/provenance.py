"""Checksum and environment bookkeeping shared by data and experiment modules."""
import hashlib
from importlib import metadata
from pathlib import Path
import platform
import re
import subprocess

from pers.core.paths import resolve_path


def _digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def _reference(root: Path, value, name: str) -> tuple[Path, str]:
    if not isinstance(value, dict) or set(value) != {'path', 'sha256'}:
        raise ValueError(f'invalid {name} fields')
    if not isinstance(value['path'], str) or not value['path'].strip():
        raise ValueError(f'{name} path required')
    if not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256']):
        raise ValueError(f'{name} sha256 required')
    return resolve_path(root, value['path']), value['sha256']


def _git(args, root: Path) -> str | None:
    try:
        result = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def _environment(root: Path) -> dict:
    versions = {name: metadata.version(name) for name in ('numpy', 'scipy', 'duckdb', 'implicit')}
    status = _git(['status', '--porcelain'], root)
    return {'python': platform.python_version(), 'system': platform.system(), 'dependencies': versions,
            'code_revision': _git(['rev-parse', 'HEAD'], root),
            'working_tree_dirty': None if status is None else bool(status)}


def source_root() -> Path:
    """Repository/package source root, independent of a runner's nesting depth."""
    return Path(__file__).resolve().parents[3]


def source_files() -> tuple[Path, ...]:
    """Pin the whole pers package, independent of runner nesting depth."""
    return tuple(sorted((source_root() / 'src/pers').rglob('*.py')))


def require_matching_sources(recorded: dict, current: dict) -> None:
    """A moved or changed source is a mismatch requiring review before reuse."""
    if any(current.get(name) != digest for name, digest in recorded.items()):
        raise ValueError('reuse source code differs; review before pooling trials')
