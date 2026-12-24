"""Run the pinned Ruff gate over scripts/ and tests/ and write a source-bound receipt."""

from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import shutil
import subprocess

RUFF = 'ruff'
PINNED = '0.17.8'
TARGETS = ('scripts', 'tests')
ROOT = Path(__file__).resolve().parents[1]
LIMITS = [
    'Style and import hygiene only; not a proof of correctness, security or savings',
    'A different ruff version blocks the gate instead of passing',
    'Receipt binds source digests but is not a signature',
]


def sources_for(root):
    files = []
    for target in TARGETS:
        files.extend(p for p in sorted((root / target).rglob('*.py')) if '__pycache__' not in p.parts)
    config = root / 'ruff.toml'
    if config.is_symlink() or (
        config.exists() and not config.resolve(strict=True).is_relative_to(root.resolve(strict=True))
    ):
        raise ValueError('ruff.toml symlink escapes project')
    if config.is_file():
        files.append(config)
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def run_command(root, argv):
    proc = subprocess.run(argv, cwd=root, text=True, capture_output=True, timeout=120)
    return {'argv': argv, 'exit_code': proc.returncode, 'stdout': proc.stdout[-4000:], 'stderr': proc.stderr[-4000:]}


def run_gate(root):
    root = Path(root).resolve(strict=True)
    report = {
        'schema_version': 1,
        'kind': 'code-gate',
        'at': datetime.now(timezone.utc).isoformat(),
        'tool': RUFF,
        'version': PINNED,
        'sources': sources_for(root),
        'commands': [],
        'limits': list(LIMITS),
    }
    executable = shutil.which(RUFF)
    if executable is None:
        report.update({'result': 'NOT_RUN', 'reason': 'ruff is not installed'})
        return report
    version_cmd = run_command(root, [executable, '--version'])
    report['commands'].append(version_cmd)
    tokens = version_cmd['stdout'].split()
    observed = tokens[-1] if tokens else ''
    if version_cmd['exit_code'] != 0 or observed != PINNED:
        report.update({'result': 'BLOCKED', 'reason': f'ruff version is {observed or "unknown"}, expected {PINNED}'})
        return report
    lint_cmd = run_command(root, [executable, 'check', '--no-cache', *TARGETS])
    format_cmd = run_command(root, [executable, 'format', '--no-cache', '--check', *TARGETS])
    report['commands'].extend([lint_cmd, format_cmd])
    ok = lint_cmd['exit_code'] == 0 and format_cmd['exit_code'] == 0
    report['result'] = 'PASS' if ok else 'FAIL'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--no-write', action='store_true')
    args = parser.parse_args()
    try:
        report = run_gate(args.root)
        if not args.no_write:
            root = Path(args.root).resolve(strict=True)
            target = root / 'evidence/code-gate.json'
            evidence = target.parent
            if evidence.is_symlink() or (evidence.exists() and not evidence.resolve(strict=True).is_relative_to(root)):
                raise ValueError('evidence must be a directory inside the project root')
            if target.is_symlink():
                raise ValueError('evidence/code-gate.json must be a regular file inside the project root')
            evidence.mkdir(exist_ok=True)
            target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError) as exc:
        print(json.dumps({'result': 'FAIL', 'problems': [str(exc)]}, ensure_ascii=False))
        return 1
    print(
        json.dumps({k: report[k] for k in ('result', 'tool', 'version', 'reason') if k in report}, ensure_ascii=False)
    )
    if report['result'] == 'PASS':
        return 0
    return 2 if report['result'] in ('NOT_RUN', 'BLOCKED') else 1


if __name__ == '__main__':
    raise SystemExit(main())
