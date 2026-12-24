"""Check workspace layout: root-level entries follow the scaffold conventions."""

from pathlib import Path
import argparse
import json

DEFAULT_ROOT_FILES = {
    'AGENTS.md',
    'START.md',
    'README.md',
    'PORTABLE.md',
    'Makefile',
    'justfile',
    'gates.json',
    'scaffold.json',
    'ruff.toml',
    '.gitignore',
    'deployment.json',
    'bundle-manifest.json',
}
DEFAULT_ROOT_DIRS = {'docs', 'research', 'openspec', 'scripts', 'tests', 'evidence'}
REQUIRED_IGNORES = ('evidence/', 'deployment.json', '.ruff_cache/', '__pycache__/')


def load_allowed(root):
    files = set(DEFAULT_ROOT_FILES)
    dirs = set(DEFAULT_ROOT_DIRS)
    path = root / 'scaffold.json'
    if path.is_symlink():
        raise ValueError('scaffold.json must be a regular file inside the project root')
    if path.is_file():
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('scaffold.json must be a JSON object')
        section = data.get('workspace')
        if section is not None and not isinstance(section, dict):
            raise ValueError('scaffold.json workspace must be an object')
        if isinstance(section, dict):
            for key, target in (('root_files', files), ('root_dirs', dirs)):
                value = section.get(key)
                if value is None:
                    continue
                if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
                    raise ValueError(f'scaffold.json workspace.{key} must be a list of non-empty strings')
                target.update(value)
    return files, dirs


def check(root):
    root = Path(root).resolve(strict=True)
    problems = []
    files, dirs = load_allowed(root)
    for entry in sorted(root.iterdir()):
        name = entry.name
        if name.startswith('.'):
            continue
        if entry.is_symlink() or not entry.resolve(strict=True).is_relative_to(root):
            problems.append(f'root entry escapes project: {name}')
            continue
        if entry.is_dir():
            if name not in dirs:
                problems.append(f'unexpected root directory: {name}')
        elif name not in files:
            problems.append(f'unexpected root file: {name}')
    gitignore = root / '.gitignore'
    if gitignore.is_symlink() or (gitignore.exists() and not gitignore.resolve(strict=True).is_relative_to(root)):
        raise ValueError('.gitignore must be a regular file inside the project root')
    if gitignore.is_file():
        text = gitignore.read_text(encoding='utf-8')
        for token in REQUIRED_IGNORES:
            if token not in text:
                problems.append(f'.gitignore missing ignore: {token}')
    return {'result': 'PASS' if not problems else 'FAIL', 'problems': problems}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        report = check(args.root)
    except (OSError, ValueError) as exc:
        print(json.dumps({'result': 'FAIL', 'problems': [str(exc)]}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
