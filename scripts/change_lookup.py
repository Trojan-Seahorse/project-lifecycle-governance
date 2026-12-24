"""Locate an OpenSpec change directory (active or archived)."""

from pathlib import Path


def _safe_child(parent, entry):
    if not parent.is_dir() or parent.is_symlink():
        return False
    if not entry.exists():
        return False
    resolved_parent = parent.resolve(strict=True)
    resolved = entry.resolve(strict=True)
    if entry.is_symlink() or not resolved.is_relative_to(resolved_parent):
        return False
    return resolved.is_dir()


def find_change(root, name):
    root = Path(root)
    active = root / 'openspec' / 'changes' / name
    if _safe_child(active.parent, active):
        return active
    archive = root / 'openspec' / 'changes' / 'archive'
    if _safe_child(root / 'openspec' / 'changes', archive):
        for entry in sorted(archive.iterdir()):
            if (entry.name == name or entry.name.endswith('-' + name)) and _safe_child(archive, entry):
                return entry
    raise ValueError(f'Change not found: {name}')
