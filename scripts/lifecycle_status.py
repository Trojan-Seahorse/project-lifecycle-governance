"""Read-only project lifecycle status entry backed by OpenSpec's task source."""

from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import re
import subprocess
import sys
import os
import tempfile
import uuid
import importlib.util

STATES = {'PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'SKIP'}
RECEIPT_DEFAULT = 'evidence/lifecycle-control.json'


class BlockedError(RuntimeError):
    """A required command or environment dependency is unavailable."""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_file(value, parent):
    path = Path(value).resolve(strict=True)
    if not path.is_file() or not path.is_relative_to(parent):
        raise ValueError(f'File outside allowed source: {value}')
    return path


def run_cli(root, args):
    try:
        result = subprocess.run(['openspec', *args], cwd=root, text=True, capture_output=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise BlockedError(f'OpenSpec dependency unavailable for {args}: {exc}') from exc
    if result.returncode:
        raise RuntimeError(f'OpenSpec failed ({result.returncode}): {result.stderr.strip()}')
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f'OpenSpec returned invalid JSON for {args}: {exc}') from exc


def inspect_change(root, item, listed_progress):
    name = item['name']
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name):
        raise ValueError(f'Invalid change name: {name}')
    changes_root = (root / 'openspec/changes').resolve(strict=True)
    change_root = (changes_root / name).resolve(strict=True)
    if not change_root.is_dir() or not change_root.is_relative_to(changes_root):
        raise ValueError(f'Change escapes project: {name}')
    data = run_cli(root, ['instructions', 'apply', '--change', name, '--json'])
    if Path(data['root']['path']).resolve() != root:
        raise ValueError(f'Unexpected apply root: {name}')
    if Path(data['changeDir']).resolve() != change_root:
        raise ValueError(f'Unexpected change directory: {name}')
    if data.get('state') == 'blocked':
        raise BlockedError(f'OpenSpec apply is blocked for {name}: {data.get("instruction", "unknown reason")}')
    if data.get('taskTrackingConfigured') is not True:
        raise BlockedError(f'Task tracking is unavailable for {name}: {data.get("instruction", "unknown reason")}')
    tasks = data['tasks']
    if not isinstance(tasks, list) or not tasks:
        raise ValueError(f'No tracked tasks: {name}')
    listed_complete, listed_total = listed_progress[name]
    complete = sum(task.get('done') is True for task in tasks)
    if listed_total != len(tasks) or listed_complete != complete or len({task['id'] for task in tasks}) != len(tasks):
        raise ValueError(f'Task coverage disagrees with list progress: {name}')
    sources = {checked_file(root / 'openspec/config.yaml', root)}
    context_files = data.get('contextFiles', {})
    if not isinstance(context_files, dict):
        raise ValueError(f'Invalid context files: {name}')
    for values in context_files.values():
        for value in values:
            sources.add(checked_file(value, change_root))
    locations = set()
    for task in tasks:
        if type(task.get('done')) is not bool or type(task.get('line')) is not int:
            raise ValueError(f'Invalid task state or line: {name}')
        source = checked_file(task['sourcePath'], change_root)
        sources.add(source)
        lines = source.read_text(encoding='utf-8').splitlines()
        line_no = task['line']
        if not 1 <= line_no <= len(lines):
            raise ValueError(f'Invalid task source line: {name}')
        match = re.fullmatch(r'\s*-\s+\[([ xX])\]\s+(.+?)\s*', lines[line_no - 1])
        if not match or match[2] != task['description']:
            raise ValueError(f'Task source line differs: {name}')
        if (match[1].lower() == 'x') != task['done']:
            raise ValueError(f'Task checkbox differs: {name}')
        location = (source, line_no)
        if location in locations:
            raise ValueError(f'Duplicate task source location: {name}')
        locations.add(location)
    remaining = [task for task in tasks if not task['done']]
    progress = {'total': len(tasks), 'complete': complete, 'remaining': len(remaining)}
    if data['progress'] != progress:
        raise ValueError(f'Progress disagrees with tasks: {name}')
    if (data['state'] == 'all_done') != (not remaining) or data['state'] not in ('ready', 'all_done'):
        raise ValueError(f'Apply state disagrees with tasks: {name}')
    return {
        'change': name,
        'progress': progress,
        'state': data['state'],
        'next_task': remaining[0] if remaining else None,
        'sources': sources,
    }


def load_evidence_module():
    evidence_reader_path = Path(__file__).resolve().with_name('evidence_state.py')
    spec = importlib.util.spec_from_file_location('lifecycle_evidence_state', evidence_reader_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DELIVERY_KEYS = (
    'new_process',
    'synthetic_mechanism',
    'project_rules_prompt_loading',
    'resume_path',
    'bounded_tools',
    'bounded_agent_handoff',
    'code_gate',
)


def deployment_summary(root):
    path = root / 'deployment.json'
    if not path.is_file():
        return {'delivery_status': 'NOT_RUN', 'business_adoption': 'NOT_RUN'}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'delivery_status': 'FAIL', 'business_adoption': 'NOT_RUN'}
    if (
        not isinstance(data, dict)
        or data.get('workspace') != str(root)
        or not isinstance(data.get('verification'), dict)
    ):
        return {'delivery_status': 'FAIL', 'business_adoption': 'NOT_RUN'}
    try:
        current = load_evidence_module().deployment_verification(root)
    except Exception:
        return {'delivery_status': 'FAIL', 'business_adoption': 'NOT_RUN'}
    recorded = data['verification']
    if any(recorded.get(key) != current.get(key) for key in DELIVERY_KEYS):
        return {'delivery_status': 'FAIL', 'business_adoption': 'NOT_RUN'}
    delivery = 'PASS' if all(current.get(key) == 'PASS' for key in DELIVERY_KEYS) else 'NOT_RUN'
    adoption = data.get('business_adoption', 'NOT_RUN')
    if adoption not in STATES:
        adoption = 'NOT_RUN'
    return {'delivery_status': delivery, 'business_adoption': adoption}


def evidence_overview(root):
    module = load_evidence_module()
    receipts = {
        'synthetic_mechanism': ('evidence/mechanism-smoke.json', ['scripts/mechanism_smoke.py']),
        'project_rule_loading': ('evidence/project-rules-load.json', ['AGENTS.md', 'scripts/verify_project_rules.py']),
        'resume_path': (
            'evidence/resume-path.json',
            ['AGENTS.md', 'START.md', 'openspec/config.yaml', 'scripts/verify_resume_path.py'],
        ),
        'bounded_tools': ('evidence/bounded-boundary.json', ['scripts/probe_bounded_handoff.py']),
        'bounded_agent_handoff': ('evidence/bounded-agent.json', ['scripts/probe_bounded_handoff.py']),
        'code_gate': ('evidence/code-gate.json', ['scripts/verify_code_gate.py', 'ruff.toml']),
    }
    overview = {}
    for name, (path, sources) in receipts.items():
        result = module.receipt_status(root, path, required_sources=sources)
        if result['status'] == 'FAIL':
            result['historical'] = True
            result['current_control_result'] = 'NOT_RUN'
        overview[name] = result
    return overview


def load_sibling(name, alias):
    path = Path(__file__).resolve().with_name(name)
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def closeout_summary(root, change):
    if not change:
        return None
    summary = {'change': change}
    try:
        summary['acceptance'] = load_sibling('verify_acceptance.py', 'lifecycle_acceptance').check(root, change)[
            'result'
        ]
    except Exception:
        summary['acceptance'] = 'FAIL'
    try:
        summary['signoff'] = load_sibling('verify_signoff.py', 'lifecycle_signoff').check(root, change)['result']
    except Exception:
        summary['signoff'] = 'FAIL'
    try:
        change_dir = load_sibling('change_lookup.py', 'lifecycle_change_lookup').find_change(root, change)
    except Exception:
        change_dir = None
    summary['acceptance_file'] = (change_dir / 'acceptance.json').is_file() if change_dir else False
    summary['perf_declared'] = (change_dir / 'perf.json').is_file() if change_dir else False
    summary['gates_declared'] = (root / 'gates.json').is_file()
    return summary


def inspect(root, selected=None):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f'Project root is not a directory: {root}')
    rules = checked_file(root / 'AGENTS.md', root)
    start = checked_file(root / 'START.md', root)
    start_text = start.read_text(encoding='utf-8')
    stage_match = re.search(r'^项目全生命周期阶段：(.+?)\s*$', start_text, re.MULTILINE)
    project_stage = stage_match[1] if stage_match else None
    config = checked_file(root / 'openspec/config.yaml', root)
    spec_root = (root / 'openspec').resolve(strict=True)
    if not spec_root.is_relative_to(root):
        raise ValueError('OpenSpec root escapes project')
    listed = run_cli(root, ['list', '--json'])
    if Path(listed['root']['path']).resolve() != root:
        raise ValueError('Unexpected OpenSpec root')
    changes = listed['changes']
    names = [item['name'] for item in changes]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate change names')
    if selected is not None and selected not in names:
        raise ValueError(f'Requested change is not active: {selected}')
    progress = {item['name']: (item['completedTasks'], item['totalTasks']) for item in changes}
    if len(progress) != len(changes):
        raise ValueError('Change progress is incomplete')
    summaries = [inspect_change(root, item, progress) for item in changes]
    if selected is None:
        current = summaries[0] if len(summaries) == 1 else None
    else:
        current = next(row for row in summaries if row['change'] == selected)
    if not names:
        selection, stage = 'IDLE', '未开始'
    elif current is None:
        selection, stage = 'NEEDS_SELECTION', '待选择在办变更'
    elif current['next_task'] is not None:
        selection, stage = 'READY', '实施中'
    else:
        selection, stage = 'ALL_DONE', '待验证或待归档'
    sources = {rules, start, config}
    for relative in (
        'Makefile',
        'ruff.toml',
        'scripts/lifecycle_status.py',
        'scripts/verify_resume_path.py',
        'scripts/evidence_state.py',
        'scripts/verify_project_rules.py',
        'scripts/verify_code_gate.py',
        'scripts/verify_acceptance.py',
        'scripts/verify_signoff.py',
        'scripts/change_lookup.py',
    ):
        sources.add(checked_file(root / relative, root))
    for test_file in sorted((root / 'tests').rglob('*.py')):
        if '__pycache__' not in test_file.parts:
            sources.add(checked_file(test_file, root))
    for spec_file in (spec_root / 'specs').rglob('*.md'):
        sources.add(checked_file(spec_file, root))
    for row in summaries:
        sources.update(row['sources'])
    verification = {
        'openspec_doctor': {'status': 'NOT_RUN', 'command': 'openspec doctor --json'},
        'strict_spec_validation': {'status': 'NOT_RUN', 'command': 'openspec validate --all --strict --no-interactive'},
        'project_rule_loading': {'status': 'NOT_RUN', 'command': 'python3 scripts/verify_project_rules.py'},
        'mechanism_smoke': {'status': 'NOT_RUN', 'command': 'make smoke'},
        'code_gate': {'status': 'NOT_RUN', 'command': 'make lint'},
        'unit_tests': {
            'status': 'NOT_RUN',
            'command': 'python3 -m unittest discover -s tests',
        },
    }
    result = 'BLOCKED' if selection == 'NEEDS_SELECTION' or project_stage is None else 'NOT_RUN'
    return {
        'schema_version': 1,
        'at': datetime.now(timezone.utc).isoformat(),
        'result': result,
        'workspace': str(root),
        'project_lifecycle_stage': project_stage,
        'selection': selection,
        'lifecycle_stage': stage,
        'selected_change': current['change'] if current else None,
        'choices': names if selection == 'NEEDS_SELECTION' else [],
        'active_changes': [
            {'change': row['change'], 'progress': row['progress'], 'state': row['state']} for row in summaries
        ],
        'next_task': current['next_task'] if current else None,
        'verification': verification,
        'last_bound_evidence': evidence_overview(root),
        **deployment_summary(root),
        'closeout': closeout_summary(root, current['change'] if current else None),
        'real_task_effectiveness': 'NOT_RUN',
        'token_saving': None,
        'cost_saving': None,
        'sources': {str(path.relative_to(root)): digest(path) for path in sorted(sources)},
        'limits': [
            '默认查询只读，不自动运行 smoke 或其他写证据验证',
            '任务勾选和规划完成不代表实际验证、交付或业务批准',
            '不测量真实任务质量、token 或成本收益',
        ],
    }


def safe_receipt_path(root, relative):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0] != 'evidence':
        raise ValueError(f'Receipt must stay under project evidence/: {relative}')
    lexical = root / path
    parent = lexical.parent
    while parent != root and parent.is_relative_to(root):
        if parent.is_symlink():
            raise ValueError(f'Receipt parent is a symlink: {parent}')
        parent = parent.parent
    if lexical.is_symlink():
        raise ValueError(f'Receipt is a symlink: {lexical}')
    target = lexical.resolve()
    if not target.is_relative_to(root):
        raise ValueError(f'Receipt escapes project: {relative}')
    return target


def check_receipt(root, relative, current):
    path = safe_receipt_path(root, relative)
    if not path.exists():
        return {'status': 'NOT_RUN', 'reason': 'No receipt', 'evidence': relative}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or data.get('result') not in STATES:
            raise ValueError('Unsupported receipt state')
        sources = data.get('sources')
        if not isinstance(sources, dict) or not sources:
            raise ValueError('Receipt is missing source bindings')
        for name, expected in sources.items():
            relative_source = Path(name)
            if relative_source.is_absolute() or '..' in relative_source.parts:
                raise ValueError(f'Invalid source path: {name}')
            source = checked_file(root / relative_source, root)
            if digest(source) != expected:
                return {'status': 'FAIL', 'evidence': relative, 'reason': f'Source changed: {name}'}
        if data.get('workspace') != str(root):
            raise ValueError('Receipt belongs to a different project root')
        if data.get('selected_change') != current['selected_change']:
            raise ValueError('Receipt change selection is stale')
        if sources != current['sources']:
            raise ValueError('Receipt source set or hashes changed')
        return {'status': data['result'], 'evidence': relative, 'sha256': digest(path)}
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return {'status': 'FAIL', 'evidence': relative, 'reason': str(exc)}


def verify(root, run_smoke=False):
    checks = [
        ('openspec_doctor', ['openspec', 'doctor', '--json']),
        ('strict_spec_validation', ['openspec', 'validate', '--all', '--strict', '--no-interactive']),
        (
            'project_rule_loading',
            [sys.executable, 'scripts/verify_project_rules.py', '--root', str(root), '--no-write'],
        ),
        ('code_gate', [sys.executable, str(root / 'scripts/verify_code_gate.py'), '--root', str(root), '--no-write']),
        ('unit_tests', [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests']),
    ]
    if run_smoke:
        checks.append(
            ('mechanism_smoke', [sys.executable, str(root / 'scripts/mechanism_smoke.py'), '--root', str(root)])
        )
    outcomes = {}
    for name, command in checks:
        if name == 'project_rule_loading' and not (root / 'scripts/verify_project_rules.py').is_file():
            outcomes[name] = {
                'status': 'BLOCKED',
                'command': ' '.join(command),
                'reason': 'Project rule verifier is unavailable',
                'exit_code': None,
            }
            continue
        if name == 'unit_tests' and not (root / 'tests').is_dir():
            outcomes[name] = {
                'status': 'BLOCKED',
                'command': ' '.join(command),
                'reason': 'Test suite is unavailable',
                'exit_code': None,
            }
            continue
        if name == 'code_gate' and not (root / 'scripts/verify_code_gate.py').is_file():
            outcomes[name] = {
                'status': 'BLOCKED',
                'command': ' '.join(command),
                'reason': 'Code gate verifier is unavailable',
                'exit_code': None,
            }
            continue
        if name == 'mechanism_smoke' and not (root / 'scripts/mechanism_smoke.py').is_file():
            outcomes[name] = {
                'status': 'BLOCKED',
                'command': ' '.join(command),
                'reason': 'Mechanism smoke script is unavailable',
                'exit_code': None,
            }
            continue
        try:
            timeout = 600 if name == 'unit_tests' else 60
            result = subprocess.run(command, cwd=root, text=True, capture_output=True, timeout=timeout)
            status = 'PASS' if result.returncode == 0 else 'FAIL'
            if result.returncode == 2:
                try:
                    if json.loads(result.stdout).get('result') == 'NOT_RUN':
                        status = 'NOT_RUN'
                except (TypeError, ValueError):
                    pass
            outcomes[name] = {
                'status': status,
                'exit_code': result.returncode,
                'command': ' '.join(command),
                'stdout': result.stdout[-4000:],
                'stderr': result.stderr[-4000:],
            }
        except (OSError, subprocess.TimeoutExpired) as exc:
            outcomes[name] = {'status': 'BLOCKED', 'command': ' '.join(command), 'reason': str(exc), 'exit_code': None}
    return outcomes


def render_human(data):
    lines = [
        f"项目生命周期阶段：{data['project_lifecycle_stage'] or 'BLOCKED：START.md 未标明'}",
        f"变更状态：{data['selection']} / {data['lifecycle_stage']}",
        f"项目根：{data['workspace']}",
        f"在办变更：{len(data['active_changes'])}",
    ]
    for row in data['active_changes']:
        p = row['progress']
        lines.append(f"- {row['change']}：{p['complete']}/{p['total']}，剩余 {p['remaining']}")
    if data['choices']:
        lines.append('请选择变更：' + ', '.join(data['choices']))
    if data['next_task']:
        lines.append('下一项：' + data['next_task']['description'])
    lines.append('验证结果：')
    for name, item in data['verification'].items():
        details = []
        if 'exit_code' in item and item['exit_code'] is not None:
            details.append(f"退出码 {item['exit_code']}")
        if item.get('reason'):
            details.append(item['reason'])
        suffix = f"（{'；'.join(details)}）" if details else ''
        lines.append(f"- {name}：{item['status']}{suffix}")
    lines.append(
        '最近绑定证据：'
        + ', '.join(
            f"{name}={item['status']}（{item.get('evidence', '')}）"
            for name, item in data['last_bound_evidence'].items()
        )
    )
    if data.get('closeout'):
        closeout = data['closeout']
        lines.append(
            '收尾：acceptance=%s，signoff=%s，perf=%s，gates=%s'
            % (
                closeout['acceptance'],
                closeout['signoff'],
                'declared' if closeout['perf_declared'] else 'none',
                'declared' if closeout['gates_declared'] else 'none',
            )
        )
    lines.append('显式验证：`make status ARGS="--verify"`；合成演练：`make status ARGS="--verify --smoke"`')
    lines.append(
        '交付/业务/真实效果/成本：'
        + ' / '.join(
            'null' if data[name] is None else str(data[name])
            for name in ('delivery_status', 'business_adoption', 'real_task_effectiveness', 'cost_saving')
        )
    )
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--change', help='Select one active change when several exist')
    parser.add_argument('--json', action='store_true', help='Print structured JSON')
    parser.add_argument(
        '--verify', action='store_true', help='Run non-writing doctor/spec/rule/code-gate/unit-test checks'
    )
    parser.add_argument(
        '--smoke', action='store_true', help='Run the explicit synthetic mechanism smoke (writes its own evidence)'
    )
    parser.add_argument('--receipt', metavar='PATH', help='Write a source-bound receipt under evidence/')
    parser.add_argument('--read-receipt', metavar='PATH', help='Read and verify a source-bound receipt')
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve(strict=True)
        data = inspect(root, args.change)
        if args.verify or args.smoke:
            data['verification'].update(verify(root, run_smoke=args.smoke))
            check_names = [
                'openspec_doctor',
                'strict_spec_validation',
                'project_rule_loading',
                'code_gate',
                'unit_tests',
            ]
            if args.smoke:
                check_names.append('mechanism_smoke')
            values = [data['verification'][name]['status'] for name in check_names]
            if 'FAIL' in values:
                data['result'] = 'FAIL'
            elif 'BLOCKED' in values:
                data['result'] = 'BLOCKED'
            elif (
                all(value == 'PASS' for value in values)
                and data['selection'] != 'NEEDS_SELECTION'
                and data['project_lifecycle_stage'] is not None
            ):
                data['result'] = 'PASS'
        if args.read_receipt:
            data['receipt'] = check_receipt(root, args.read_receipt, data)
            if data['receipt']['status'] == 'FAIL':
                data['result'] = 'FAIL'
        if args.receipt:
            target = safe_receipt_path(root, args.receipt)
            receipt = {
                key: data[key]
                for key in (
                    'schema_version',
                    'at',
                    'result',
                    'workspace',
                    'selection',
                    'selected_change',
                    'sources',
                    'limits',
                )
            }
            receipt.update(
                {
                    'run_id': str(uuid.uuid4()),
                    'command': ' '.join(sys.argv),
                    'exit_code': (
                        2
                        if data['selection'] == 'NEEDS_SELECTION' or data['result'] == 'BLOCKED'
                        else 1
                        if data['result'] == 'FAIL'
                        else 0
                    ),
                    'verification': data['verification'],
                }
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                'w', encoding='utf-8', dir=target.parent, prefix=f'.{target.name}.', delete=False
            ) as handle:
                temporary = Path(handle.name)
                handle.write(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
            data['receipt_written'] = str(target.relative_to(root))
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(render_human(data))
        return (
            2
            if data['selection'] == 'NEEDS_SELECTION' or data['result'] == 'BLOCKED'
            else 1
            if data['result'] == 'FAIL'
            else 0
        )
    except BlockedError as exc:
        data = {'result': 'BLOCKED', 'workspace': str(args.root), 'error': str(exc)}
        print(json.dumps(data, ensure_ascii=False) if args.json else f"项目状态：BLOCKED\n原因：{exc}")
        return 2
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        data = {'result': 'FAIL', 'workspace': str(args.root), 'error': str(exc)}
        print(json.dumps(data, ensure_ascii=False) if args.json else f"项目状态：FAIL\n原因：{exc}")
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
