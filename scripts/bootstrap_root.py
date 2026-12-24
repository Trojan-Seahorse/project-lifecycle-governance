"""Verify a portable bundle manifest and extract it into a new root; report tool availability."""

from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'lifecycle-governance/'
TOOLS = (
    ('python3', ['python3', '--version'], None),
    ('node', ['node', '--version'], None),
    ('openspec', ['openspec', '--version'], '2.4.1'),
    ('ruff', ['ruff', '--version'], '0.17.8'),
    ('just', ['just', '--version'], None),
)


def check_tools():
    report = {}
    warnings = []
    for name, command, expected in TOOLS:
        executable = shutil.which(command[0])
        if executable is None:
            report[name] = 'missing'
            continue
        try:
            proc = subprocess.run([executable, *command[1:]], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            report[name] = 'error'
            continue
        text = (proc.stdout or proc.stderr or '').strip().splitlines()
        version = text[0] if text else 'unknown'
        report[name] = version
        if expected and expected not in version:
            warnings.append(f'{name} version differs from expected {expected}: {version}')
    return report, warnings


def bootstrap(bundle, dest):
    bundle = Path(bundle).resolve(strict=True)
    dest = Path(dest).resolve()
    if dest.exists() and any(dest.iterdir()):
        return {'result': 'FAIL', 'problems': [f'destination is not empty: {dest}']}
    with tarfile.open(bundle, 'r:gz') as tar:
        members = {member.name: member for member in tar.getmembers() if member.isfile()}
        manifest_name = PREFIX + 'bundle-manifest.json'
        if manifest_name not in members:
            return {'result': 'FAIL', 'problems': ['bundle-manifest.json is missing']}
        try:
            manifest = json.loads(tar.extractfile(members[manifest_name]).read().decode('utf-8'))
        except (UnicodeDecodeError, ValueError) as exc:
            return {'result': 'FAIL', 'problems': [f'bundle manifest is unreadable: {exc}']}
        if not isinstance(manifest, dict):
            return {'result': 'FAIL', 'problems': ['bundle manifest must be an object']}
        files = manifest.get('files')
        if not isinstance(files, list) or not files:
            return {'result': 'FAIL', 'problems': ['bundle manifest has no files']}
        seen_paths = set()
        for entry in files:
            if not isinstance(entry, dict):
                return {'result': 'FAIL', 'problems': ['bundle manifest entry must be an object']}
            relative = entry.get('path')
            if not isinstance(relative, str) or not relative:
                return {'result': 'FAIL', 'problems': [f'unsafe path: {relative}']}
            parsed = Path(relative)
            if (
                parsed.is_absolute()
                or '..' in parsed.parts
                or parsed.as_posix() != relative
                or relative.endswith('/')
                or relative in ('.', '..')
            ):
                return {'result': 'FAIL', 'problems': [f'unsafe path: {relative}']}
            if relative in seen_paths:
                return {'result': 'FAIL', 'problems': [f'duplicate path in manifest: {relative}']}
            seen_paths.add(relative)
            name = PREFIX + relative
            if name not in members:
                return {'result': 'FAIL', 'problems': [f'missing in bundle: {relative}']}
            content = tar.extractfile(members[name]).read()
            if hashlib.sha256(content).hexdigest() != entry.get('sha256'):
                return {'result': 'FAIL', 'problems': [f'sha mismatch: {relative}']}
        dest.mkdir(parents=True, exist_ok=True)
        resolved_dest = dest.resolve(strict=True)
        for entry in files:
            target = dest / entry['path']
            relative_parent = target.parent.relative_to(dest)
            cursor = resolved_dest
            for part in relative_parent.parts:
                cursor = cursor / part
                if cursor.is_symlink() or (
                    cursor.exists() and not cursor.resolve(strict=True).is_relative_to(resolved_dest)
                ):
                    return {'result': 'FAIL', 'problems': [f'unsafe destination path: {entry["path"]}']}
            if target.is_symlink() or (
                target.exists() and not target.resolve(strict=True).is_relative_to(resolved_dest)
            ):
                return {'result': 'FAIL', 'problems': [f'unsafe destination path: {entry["path"]}']}
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(members[PREFIX + entry['path']]).read())
        (dest / 'bundle-manifest.json').write_bytes(tar.extractfile(members[manifest_name]).read())
    tools, warnings = check_tools()
    return {
        'result': 'PASS',
        'dest': str(dest),
        'files': len(files),
        'tools': tools,
        'warnings': warnings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--dest', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = bootstrap(args.bundle, args.dest)
    except (OSError, ValueError, tarfile.TarError) as exc:
        print(json.dumps({'result': 'FAIL', 'problems': [str(exc)]}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
