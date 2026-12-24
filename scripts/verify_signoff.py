"""Validate a human signoff record against current evidence digests."""

from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from change_lookup import find_change  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RISK_TRIGGERS = ('irreversible', 'release', 'security', 'external_cost', 'unknown')


def check(root, change, signers=None, identity=None):
    root = Path(root).resolve(strict=True)
    try:
        change_dir = find_change(root, change)
    except ValueError as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [str(exc)]}
    triggers = []
    acceptance_path = change_dir / 'acceptance.json'
    if acceptance_path.is_symlink() or (
        acceptance_path.exists() and not acceptance_path.resolve(strict=True).is_relative_to(change_dir)
    ):
        return {'result': 'FAIL', 'change': change, 'problems': ['acceptance.json symlink escapes change directory']}
    if acceptance_path.is_file():
        try:
            acceptance_data = json.loads(acceptance_path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            return {'result': 'FAIL', 'change': change, 'problems': [f'acceptance.json is unreadable: {exc}']}
        if not isinstance(acceptance_data, dict):
            return {'result': 'FAIL', 'change': change, 'problems': ['acceptance.json must be an object']}
        raw = acceptance_data.get('risk_triggers')
        if isinstance(raw, list):
            invalid = [item for item in raw if not isinstance(item, str) or item not in RISK_TRIGGERS]
            if invalid:
                return {
                    'result': 'FAIL',
                    'change': change,
                    'problems': ['risk_triggers must be a list of: ' + ', '.join(RISK_TRIGGERS)],
                }
            triggers = raw
    path = change_dir / 'signoff.json'
    if not path.is_file():
        if triggers:
            return {
                'result': 'NOT_RUN',
                'change': change,
                'risk_triggers': triggers,
                'problems': ['Risk trigger requires a signoff record'],
            }
        return {
            'result': 'SKIP',
            'change': change,
            'risk_triggers': [],
            'problems': ['No risk trigger; signoff not required'],
        }
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [f'signoff.json is unreadable: {exc}']}
    if not isinstance(data, dict):
        return {'result': 'FAIL', 'change': change, 'problems': ['signoff.json must be an object']}
    problems = []
    if data.get('schema_version') != 1:
        problems.append('schema_version must be 1')
    if data.get('change') != change:
        problems.append('change name differs')
    decision = data.get('decision')
    if decision not in ('accept', 'reject'):
        problems.append('decision must be accept or reject')
    elif decision == 'reject':
        problems.append('reject decision cannot be signed off as PASS')
    if not isinstance(data.get('reviewer'), str) or not data['reviewer'].strip():
        problems.append('reviewer is missing')
    acceptance = data.get('acceptance')
    acceptance_file = (change_dir / acceptance).resolve(strict=True) if isinstance(acceptance, str) else None
    if (
        not isinstance(acceptance, str)
        or acceptance_file is None
        or not acceptance_file.is_relative_to(change_dir.resolve(strict=True))
        or not acceptance_file.is_file()
    ):
        problems.append('acceptance record is missing')
    rollback = data.get('rollback')
    if not isinstance(rollback, str) or not rollback.strip():
        problems.append('rollback is missing')
    risks = data.get('residual_risks')
    if not isinstance(risks, list) or any(not isinstance(item, str) for item in risks):
        problems.append('residual_risks must be a list of strings')
    evidence = data.get('evidence')
    if not isinstance(evidence, dict):
        problems.append('evidence must be an object')
        evidence = {}
    if decision == 'accept' and not evidence:
        problems.append('accept decision must bind at least one evidence receipt')
    for relative, expected in evidence.items():
        candidate = Path(relative)
        if candidate.is_absolute() or '..' in candidate.parts or not relative.startswith('evidence/'):
            problems.append(f'evidence path is not under evidence/: {relative}')
            continue
        target = root / relative
        if target.is_symlink() or (target.exists() and not target.resolve(strict=True).is_relative_to(root)):
            problems.append(f'evidence path escapes project: {relative}')
            continue
        if not target.is_file():
            problems.append(f'evidence is missing: {relative}')
            continue
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            problems.append(f'evidence changed: {relative}')
            continue
        try:
            receipt = json.loads(target.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            problems.append(f'evidence is unreadable: {relative}')
            continue
        if receipt.get('result') != 'PASS':
            problems.append(f'evidence is not PASS: {relative}')
    signature = path.with_name(path.name + '.sig')
    if signature.is_file():
        if not signers or not identity:
            problems.append('signature present but --signers/--identity not provided')
        else:
            proc = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name('sign_receipt.py')),
                    'verify',
                    '--root',
                    str(root),
                    '--file',
                    str(path.relative_to(root)),
                    '--signers',
                    str(signers),
                    '--identity',
                    identity,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if proc.returncode != 0:
                problems.append('signature verification failed')
    return {'result': 'PASS' if not problems else 'FAIL', 'change': change, 'problems': problems}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--change', required=True)
    parser.add_argument('--signers')
    parser.add_argument('--identity')
    args = parser.parse_args()
    try:
        report = check(args.root, args.change, signers=args.signers, identity=args.identity)
    except (OSError, ValueError) as exc:
        print(json.dumps({'result': 'FAIL', 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False))
    if report['result'] in ('PASS', 'SKIP'):
        return 0
    return 2 if report['result'] == 'NOT_RUN' else 1


if __name__ == '__main__':
    raise SystemExit(main())
