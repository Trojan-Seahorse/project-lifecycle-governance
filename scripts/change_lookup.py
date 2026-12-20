"""Locate an OpenSpec change directory (active or archived)."""

from pathlib import Path


def find_change(root, name):
    root = Path(root)
    active = root / 'openspec' / 'changes' / name
    if active.is_dir():
        return active
    archive = root / 'openspec' / 'changes' / 'archive'
    if archive.is_dir():
        for entry in sorted(archive.iterdir()):
            if entry.is_dir() and entry.name.endswith('-' + name):
                return entry
    raise ValueError(f'Change not found: {name}')
