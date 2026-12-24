"""Run declared stack gates from gates.json and write an evidence receipt."""

from pathlib import Path
import argparse
import hashlib
import json
import platform
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def validate(data):
    problems = []
    if not isinstance(data, dict):
        return ['gates.json must be an object']
    if data.get('schema_version') != 1:
        problems.append('schema_version must be 1')
    stack = data.get('stack')
    if stack is not None and (not isinstance(stack, str) or not stack.strip()):
        problems.append('stack must be a non-empty string')
    gates = data.get('gates')
    if not isinstance(gates, list) or not gates:
        problems.append('gates must be a non-empty list')
        gates = []
    seen = set()
    for index, gate in enumerate(gates):
        if not isinstance(gate, dict):
            problems.append(f'gate {index} is not an object')
            continue
        gate_id = gate.get('id')
        if not isinstance(gate_id, str) or not gate_id:
            problems.append(f'gate {index} has no id')
        elif gate_id in seen:
            problems.append(f'duplicate gate id: {gate_id}')
        else:
            seen.add(gate_id)
        command = gate.get('command')
        if not isinstance(command, list) or not command or any(not isinstance(item, str) for item in command):
            problems.append(f'gate {index} command must be a non-empty list of strings')
        required = gate.get('required', True)
        if not isinstance(required, bool):
            problems.append(f'gate {index} required must be a boolean')
    return problems


def check(root, write=True):
    root = Path(root).resolve(strict=True)
    path = root / 'gates.json'
    if path.is_symlink() or (path.exists() and not path.resolve(strict=True).is_relative_to(root)):
        return {'result': 'FAIL', 'problems': ['gates.json symlink escapes project']}
    if not path.is_file():
        return {'result': 'SKIP', 'problems': ['No gates.json; stack gates not declared']}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return {'result': 'FAIL', 'problems': [f'gates.json is unreadable: {exc}']}
    problems = validate(data)
    if problems:
        if write:
            receipt = root / 'evidence' / 'gates.json'
            if receipt.is_symlink():
                raise ValueError('evidence/gates.json must be a regular file inside the project root')
            if receipt.is_file():
                receipt.unlink()
        return {'result': 'FAIL', 'problems': problems}
    results = []
    failed_required = False
    for gate in data['gates']:
        required = gate.get('required', True)
        started = time.perf_counter()
        try:
            proc = subprocess.run(gate['command'], cwd=root, capture_output=True, text=True, timeout=900)
            exit_code = proc.returncode
            stderr_tail = (proc.stderr or '').strip()[-400:]
        except (OSError, subprocess.SubprocessError) as exc:
            exit_code = None
            stderr_tail = str(exc)[-400:]
        duration_ms = round((time.perf_counter() - started) * 1000, 3)
        status = 'PASS' if exit_code == 0 else 'FAIL'
        results.append(
            {
                'id': gate['id'],
                'required': required,
                'command': gate['command'],
                'exit_code': exit_code,
                'duration_ms': duration_ms,
                'status': status,
                'stderr_tail': stderr_tail,
            }
        )
        if status != 'PASS' and required:
            failed_required = True
    report = {
        'schema_version': 1,
        'kind': 'gates',
        'stack': data.get('stack'),
        'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'result': 'FAIL' if failed_required else 'PASS',
        'gates': results,
        'problems': [
            f"required gate failed: {row['id']}" for row in results if row['required'] and row['status'] != 'PASS'
        ],
        'sources': {'gates.json': hashlib.sha256(path.read_bytes()).hexdigest()},
        'environment': {
            'python': platform.python_version(),
            'platform': platform.platform(),
            'machine': platform.machine(),
        },
        'limits': [
            'Commands run on the current host only',
            'A stack is verified only where a PASS receipt was produced',
        ],
    }
    if write:
        receipt = root / 'evidence' / 'gates.json'
        if receipt.is_symlink():
            raise ValueError('evidence/gates.json must be a regular file inside the project root')
        evidence = receipt.parent
        if evidence.is_symlink() or (evidence.exists() and not evidence.resolve(strict=True).is_relative_to(root)):
            raise ValueError('evidence must be a directory inside the project root')
        evidence.mkdir(exist_ok=True)
        receipt.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--no-write', action='store_true')
    args = parser.parse_args()
    try:
        report = check(args.root, write=not args.no_write)
    except (OSError, ValueError) as exc:
        print(json.dumps({'result': 'FAIL', 'problems': [str(exc)]}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report['result'] in ('PASS', 'SKIP') else 1


if __name__ == '__main__':
    raise SystemExit(main())
