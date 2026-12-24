"""Capture live CLI checks, then derive deployment state from current receipts."""

from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import shutil
import subprocess

from evidence_state import build_manifest


def capture(root):
    root = Path(root).resolve(strict=True)
    target = root / 'deployment.json'
    if target.is_symlink() or (target.exists() and not target.resolve(strict=True).is_relative_to(root)):
        raise ValueError('deployment.json must be a regular file inside the project root')
    evidence = root / 'evidence'
    if evidence.is_symlink() or (evidence.exists() and not evidence.resolve(strict=True).is_relative_to(root)):
        raise ValueError('evidence must be a directory inside the project root')
    previous = json.loads(target.read_text(encoding='utf-8')) if target.is_file() else {}
    if not isinstance(previous, dict):
        raise ValueError('Deployment manifest must be an object')
    commands = [
        ['openspec', '--version'],
        ['openspec', 'doctor', '--json'],
        ['openspec', 'list', '--json'],
        ['openspec', 'validate', '--all', '--strict', '--no-interactive', '--json'],
        ['openspec', 'validate', '--archived', '--strict', '--no-interactive', '--json'],
    ]
    records = []
    for command in commands:
        try:
            proc = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=30)
            records.append(
                {'command': command, 'exit_code': proc.returncode, 'stdout': proc.stdout, 'stderr': proc.stderr}
            )
        except (OSError, subprocess.SubprocessError) as exc:
            records.append({'command': command, 'exit_code': None, 'error': type(exc).__name__})
    sources = {}
    paths = [root / 'scripts/capture_deployment.py', root / 'scripts/evidence_state.py', root / 'openspec/config.yaml']
    paths += [p for p in (root / 'openspec').rglob('*') if p.is_file()]
    for path in paths:
        resolved = path.resolve(strict=True) if path.exists() else path
        if path.is_file() and resolved.is_relative_to(root):
            sources[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    passed = all(row['exit_code'] == 0 for row in records) and records[0].get('stdout', '').strip() == '2.4.1'
    receipt = {
        'schema_version': 2,
        'at': datetime.now(timezone.utc).isoformat(),
        'result': 'PASS' if passed else 'FAIL',
        'workspace': str(root),
        'sources': sources,
        'records': records,
        'limits': ['CLI and specification checks only; not model adherence or effectiveness'],
    }
    evidence.mkdir(exist_ok=True)
    (evidence / 'new-process-check.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    manifest = build_manifest(root, previous)
    openspec = manifest.setdefault('components', {}).setdefault('openspec', {})
    openspec['observed_version'] = records[0].get('stdout', '').strip() or None
    openspec['cli'] = shutil.which('openspec')
    openspec['status'] = 'ACTIVE' if manifest['verification']['new_process'] == 'PASS' else 'FAIL'
    manifest['scope'] = 'This selected workspace only; no rollout to other projects or Windows'
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return manifest, passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        manifest, passed = capture(args.root)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'result': 'FAIL', 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(
        json.dumps(
            {'workspace': manifest['workspace'], 'verification': manifest['verification']}, ensure_ascii=False, indent=2
        )
    )
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
