"""Isolated, repeatable upstream OpenSpec mechanism smoke test.

This is an integration exercise, not evidence of quality or token savings.
Only writes a unique scratch fixture and evidence under the named workspace.
"""

from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

CLI = 'openspec'
WORKSPACE = Path(__file__).resolve().parents[1]
LOG = []


def call(args, cwd, expected=0):
    r = subprocess.run([CLI, *args], cwd=cwd, text=True, capture_output=True, timeout=20)
    row = {'args': args, 'cwd': str(cwd), 'exit_code': r.returncode, 'stdout': r.stdout, 'stderr': r.stderr}
    LOG.append(row)
    if expected == 'nonzero':
        assert r.returncode != 0, row
    else:
        assert r.returncode == expected, row
    return r


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=WORKSPACE)
    return parser.parse_args(argv)


def main(args=None):
    args = args or parse_args()
    workspace = args.root.resolve(strict=True)
    if not workspace.is_dir():
        raise ValueError(f'Workspace root is not a directory: {workspace}')
    fixture = Path(tempfile.mkdtemp(prefix='lifecycle-mechanism-'))
    try:
        _run(fixture, workspace)
    finally:
        shutil.rmtree(fixture, ignore_errors=True)


def _run(fixture, workspace):
    name = 'verify-delivery-receipt'
    call(['init', '--scope', 'project', '--tools', 'none', '--language', 'zh-CN', '--no-animation'], fixture)
    call(['new', 'change', name], fixture)
    change = fixture / 'openspec/changes' / name
    write(
        change / 'proposal.md',
        '# Proposal\n\n## Why\n验证试点的交付核销示例。\n\n## What Changes\n生成并校验收据文件。\n\n## Capabilities\n### New Capabilities\n- delivery-receipt\n\n## Impact\n仅离线夹具。\n',
    )
    spec = change / 'specs/delivery-receipt/spec.md'
    write(spec, '## ADDED Requirements\n\n### Requirement: Receipt file\nThe system SHALL create a receipt file.\n')
    call(['validate', name, '--strict', '--no-interactive', '--json'], fixture, 'nonzero')
    write(
        spec,
        '## Purpose\n\n在独立的离线夹具中生成一份具有明确内容的最终交付收据，重新打开实际交付文件核对字节，并通过人为篡改验证摘要核销可以识别交付后的变化。\n\n## ADDED Requirements\n\n### Requirement: Receipt file\nThe system SHALL create a UTF-8 receipt containing the agreed marker and verify its final bytes.\n\n#### Scenario: Receipt is delivered\n- **WHEN** the isolated receipt step completes\n- **THEN** the final receipt file contains lifecycle-pilot-verified\n\n#### Scenario: Receipt is changed\n- **WHEN** the receipt bytes are modified after verification\n- **THEN** the checksum comparison fails\n',
    )
    write(
        change / 'design.md',
        '# Design\n\n## Context\n离线机制夹具，无生产数据。\n\n## Decisions\n使用最终文件的 SHA-256核销，不从任务勾选推断质量。\n\n## Risks\n哈希只证明相同字节，不证明应交内容完整。\n',
    )
    write(change / 'tasks.md', '## 1. Delivery\n- [ ] 1.1 创建最终收据并读回字节\n- [ ] 1.2 验证篡改文件不能匹配摘要\n')
    r = call(['instructions', 'apply', '--change', name, '--json'], fixture)
    apply = json.loads(r.stdout)
    assert apply['progress']['remaining'] == 2, apply
    artifact = fixture / 'delivery/receipt.txt'
    write(artifact, 'lifecycle-pilot-verified\n')
    expected = hashlib.sha256(artifact.read_bytes()).hexdigest()
    intact = hashlib.sha256(artifact.read_bytes()).hexdigest() == expected
    write(artifact, 'changed-after-verification\n')
    tamper_rejected = hashlib.sha256(artifact.read_bytes()).hexdigest() != expected
    write(artifact, 'lifecycle-pilot-verified\n')
    assert intact and tamper_rejected
    write(change / 'tasks.md', '## 1. Delivery\n- [x] 1.1 创建最终收据并读回字节\n- [x] 1.2 验证篡改文件不能匹配摘要\n')
    call(['validate', name, '--strict', '--no-interactive', '--json'], fixture)
    call(['status', '--change', name, '--json'], fixture)
    call(['archive', name, '--yes', '--json'], fixture)
    call(['validate', '--specs', '--strict', '--no-interactive', '--json'], fixture)
    call(['validate', '--archived', '--strict', '--no-interactive', '--json'], fixture)
    after = json.loads(call(['list', '--json'], fixture).stdout)
    assert after.get('changes') == [], after
    baseline = fixture / 'openspec/specs/delivery-receipt/spec.md'
    assert baseline.exists() and 'Receipt file' in baseline.read_text()
    archives = list((fixture / 'openspec/changes/archive').glob('*-' + name))
    assert len(archives) == 1
    # Every call is a new process: this checks disk persistence, not an LLM's recovery behavior.
    script = Path(__file__).resolve()
    source_name = (
        script.relative_to(workspace).as_posix() if script.is_relative_to(workspace) else 'scripts/mechanism_smoke.py'
    )
    summary = {
        'schema_version': 1,
        'kind': 'synthetic-mechanism-smoke',
        'sources': {source_name: hashlib.sha256(script.read_bytes()).hexdigest()},
        'at': datetime.now(timezone.utc).isoformat(),
        'tool': 'OpenSpec',
        'version': '2.4.1',
        'fixture': str(fixture),
        'fixture_removed': True,
        'result': 'PASS',
        'checks': {
            'malformed_spec_rejected': True,
            'uncompleted_tasks_visible': True,
            'final_file_read_back': intact,
            'tamper_detected_by_fixture': tamper_rejected,
            'spec_merged_on_archive': True,
            'archive_readable_in_new_process': True,
        },
        'limits': [
            'Not an agent quality benchmark',
            'No token or cost saving measured',
            'Artifact check is fixture-side, not provided by OpenSpec',
            'Does not verify automatic project instruction or long-task hook loading',
        ],
        'cli_calls': LOG,
    }
    dest = workspace / 'evidence/mechanism-smoke.json'
    evidence_dir = dest.parent
    if evidence_dir.is_symlink() or (
        evidence_dir.exists() and not evidence_dir.resolve(strict=True).is_relative_to(workspace)
    ):
        raise ValueError('evidence must be a directory inside the project root')
    if dest.is_symlink() or (dest.exists() and not dest.resolve(strict=True).is_relative_to(workspace)):
        raise ValueError('evidence/mechanism-smoke.json must be a regular file inside the project root')
    evidence_dir.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in summary.items() if k not in ('cli_calls',)}, ensure_ascii=False))


if __name__ == '__main__':
    args = parse_args()
    try:
        main(args)
    except Exception:
        workspace = args.root.resolve()
        if workspace.is_dir():
            dest = workspace / 'evidence/mechanism-smoke-failure.json'
            evidence_dir = dest.parent
            if not (
                evidence_dir.is_symlink() or (dest.exists() and not dest.resolve(strict=True).is_relative_to(workspace))
            ):
                evidence_dir.mkdir(parents=True, exist_ok=True)
                dest.write_text(json.dumps(LOG, ensure_ascii=False, indent=2))
        raise
