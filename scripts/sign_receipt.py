"""Sign or verify an evidence file with ssh-keygen Ed25519 signatures."""

from pathlib import Path
import argparse
import json
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = 'lifecycle-evidence'


def ssh_keygen():
    tool = shutil.which('ssh-keygen')
    if tool is None:
        raise FileNotFoundError('ssh-keygen is unavailable')
    return tool


def resolve_inside(root, relative):
    root = Path(root).resolve(strict=True)
    target = (root / relative).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError(f'File escapes root: {relative}')
    return target


def sign(root, relative, key):
    tool = ssh_keygen()
    target = resolve_inside(root, relative)
    signature = target.with_name(target.name + '.sig')
    if signature.is_symlink():
        raise ValueError(f'Signature path is a symlink: {relative}.sig')
    if signature.exists():
        raise ValueError(f'Signature already exists; remove it before signing: {relative}.sig')
    proc = subprocess.run(
        [tool, '-Y', 'sign', '-f', str(key), '-n', NAMESPACE, str(target)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0 or not signature.is_file():
        return {'result': 'FAIL', 'file': relative, 'reason': (proc.stderr or proc.stdout).strip()[-400:]}
    return {'result': 'PASS', 'file': relative, 'signature': str(signature.relative_to(Path(root).resolve()))}


def verify(root, relative, signers, identity):
    tool = ssh_keygen()
    target = resolve_inside(root, relative)
    signature = target.with_name(target.name + '.sig')
    if signature.is_symlink() or (
        signature.exists() and not signature.resolve(strict=True).is_relative_to(Path(root).resolve(strict=True))
    ):
        return {'result': 'FAIL', 'file': relative, 'reason': 'Signature path is a symlink outside project'}
    if not signature.is_file():
        return {'result': 'NOT_RUN', 'file': relative, 'reason': 'Signature file is missing'}
    with target.open('rb') as handle:
        proc = subprocess.run(
            [tool, '-Y', 'verify', '-f', str(signers), '-I', identity, '-n', NAMESPACE, '-s', str(signature)],
            stdin=handle,
            capture_output=True,
            text=True,
            timeout=30,
        )
    if proc.returncode != 0:
        return {'result': 'FAIL', 'file': relative, 'reason': (proc.stderr or proc.stdout).strip()[-400:]}
    return {'result': 'PASS', 'file': relative}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['sign', 'verify'])
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--file', required=True)
    parser.add_argument('--key')
    parser.add_argument('--signers')
    parser.add_argument('--identity')
    args = parser.parse_args()
    try:
        if args.action == 'sign':
            if not args.key:
                raise ValueError('--key is required for sign')
            report = sign(args.root, args.file, args.key)
        else:
            if not args.signers or not args.identity:
                raise ValueError('--signers and --identity are required for verify')
            report = verify(args.root, args.file, args.signers, args.identity)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        blocked = isinstance(exc, FileNotFoundError) or 'ssh-keygen' in str(exc)
        report = {'result': 'BLOCKED' if blocked else 'FAIL', 'error': str(exc)}
        print(json.dumps(report, ensure_ascii=False))
        return 2 if blocked else 1
    print(json.dumps(report, ensure_ascii=False))
    if report['result'] == 'PASS':
        return 0
    return 2 if report['result'] == 'NOT_RUN' else 1


if __name__ == '__main__':
    raise SystemExit(main())
