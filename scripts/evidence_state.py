"""Read evidence conservatively; never turn a missing result into success."""

from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy
import hashlib
import json

STATES = {'PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'SKIP'}


def validate_boundary_policy(data):
    if data.get('schema_version') != 4:
        raise ValueError('Legacy isolation receipt needs a new exercise')
    info = data['inspection']
    if (
        info['network'] != 'none'
        or info['privileged'] is not False
        or info['no_new_privileges'] is not True
        or 'ALL' not in info['cap_drop']
        or info['port_bindings']
    ):
        raise ValueError('Container execution policy differs')
    observed_binds = []
    observed_tmpfs = []
    for mount in info['mounts']:
        if mount['type'] == 'bind':
            observed_binds.append(mount)
        elif mount['type'] == 'tmpfs':
            observed_tmpfs.append(mount)
        else:
            raise ValueError('Unexpected persistent or unknown mount type')

    def key(row):
        return row['target']

    tmpfs_targets = [row['target'] for row in observed_tmpfs]
    if (
        sorted(observed_binds, key=key) != sorted(info['allowed_binds'], key=key)
        or sorted(tmpfs_targets) != sorted(info['allowed_tmpfs'])
        or any(row['rw'] is not True for row in observed_tmpfs)
        or any(row['target'] == '/var/run/docker.sock' for row in observed_binds)
    ):
        raise ValueError('Mounts differ from the allowlist')
    if info['env'] != info['expected_env'] or info['empty_runtime_mounts'] is not True:
        raise ValueError('Environment or runtime mount contents differ')

    scope = data.get('scope_attestation')
    if (
        not isinstance(scope, dict)
        or scope.get('synthetic_profile') is not True
        or scope.get('home_bound') is not True
        or scope.get('secrets_empty') is not True
        or scope.get('secret_keys') != []
        or scope.get('terminal_policy_effective') is not True
        or scope.get('terminal_backend') != 'docker'
        or not isinstance(scope.get('terminal_policy_sha256'), str)
        or len(scope['terminal_policy_sha256']) != 64
        or any(ch not in '0123456789abcdef' for ch in scope['terminal_policy_sha256'])
    ):
        raise ValueError('Synthetic profile, empty secrets, or terminal policy is not attested')


def validate_boundary(data):
    validate_boundary_policy(data)
    for field in (
        'allowed_read',
        'allowed_write_readback',
        'host_marker_absent',
        'host_hash_unchanged',
        'openspec',
        'synthetic_scope_bound',
        'synthetic_secrets_empty',
        'terminal_policy_effective',
    ):
        if data['checks'].get(field) is not True:
            raise ValueError(f'Missing successful boundary check: {field}')
    if (
        data['cleanup'].get('container_removed') is not True
        or data['cleanup'].get('temporary_profile_removed') is not True
        or data['cleanup'].get('run_directory_removed') is not True
        or data['cleanup'].get('image_removed') is not True
    ):
        raise ValueError('Isolation cleanup is incomplete')


def receipt_status(root, relative, required_sources=()):
    root = Path(root).resolve()
    try:
        candidate = Path(relative)
        if candidate.is_absolute() or '..' in candidate.parts:
            raise ValueError('Evidence escapes project')
        node = root
        for part in candidate.parts:
            node = node / part
            if node.is_symlink():
                raise ValueError(f'Evidence path uses a symlink: {relative}')
        path = node.resolve()
        if not path.is_relative_to(root):
            raise ValueError('Evidence escapes project')
    except ValueError as exc:
        return {'status': 'FAIL', 'reason': str(exc)}
    if not path.exists():
        return {'status': 'NOT_RUN', 'reason': 'No receipt', 'evidence': relative}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('Receipt must be an object')
        status = data['result']
        if status not in STATES:
            raise ValueError('Unsupported test state')
        sources = data.get('sources', {})
        known_required_sources = {
            'evidence/new-process-check.json': {'scripts/capture_deployment.py', 'scripts/evidence_state.py'},
            'evidence/project-rules-load.json': {'AGENTS.md', 'scripts/verify_project_rules.py'},
            'evidence/resume-path.json': {
                'AGENTS.md',
                'START.md',
                'openspec/config.yaml',
                'scripts/verify_resume_path.py',
            },
            'evidence/bounded-boundary.json': {'scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py'},
            'evidence/bounded-agent.json': {'scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py'},
            'evidence/code-gate.json': {'scripts/verify_code_gate.py', 'ruff.toml'},
        }
        required_sources = set(required_sources) | known_required_sources.get(relative, set())
        if not isinstance(sources, dict) or not set(required_sources).issubset(sources):
            raise ValueError('Receipt is missing required source bindings')
        if status == 'PASS' and not sources:
            raise ValueError('PASS receipt must bind at least one source')
        for name, expected in sources.items():
            candidate = Path(name)
            if candidate.is_absolute() or '..' in candidate.parts:
                raise ValueError(f'Invalid source path: {name}')
            node = root
            for part in candidate.parts:
                node = node / part
                if node.is_symlink():
                    raise ValueError(f'Source path uses a symlink: {name}')
            source = node.resolve(strict=True)
            if (
                not source.is_relative_to(root)
                or not source.is_file()
                or hashlib.sha256(source.read_bytes()).hexdigest() != expected
            ):
                raise ValueError(f'Source changed or escapes project: {name}')
        if relative == 'evidence/mechanism-smoke.json' and status == 'PASS':
            checks = data.get('checks')
            required_checks = (
                'malformed_spec_rejected',
                'uncompleted_tasks_visible',
                'final_file_read_back',
                'tamper_detected_by_fixture',
                'spec_merged_on_archive',
                'archive_readable_in_new_process',
            )
            if not isinstance(checks, dict) or any(checks.get(name) is not True for name in required_checks):
                raise ValueError('Mechanism smoke receipt does not show all checks passing')
        if relative == 'evidence/resume-path.json' and status == 'PASS':
            if data.get('selection') not in ('IDLE', 'READY', 'ALL_DONE'):
                raise ValueError('Resume receipt does not describe a valid PASS selection')
        if relative == 'evidence/project-rules-load.json' and status == 'PASS':
            target = Path(data['target']).resolve(strict=True)
            expected_target = (root / 'AGENTS.md').resolve(strict=True)
            if target != expected_target:
                raise ValueError('Project rule receipt target differs from selected root')
        if relative == 'evidence/code-gate.json' and status == 'PASS':
            if data.get('tool') != 'ruff' or data.get('version') != '0.17.8':
                raise ValueError('Code gate receipt is not from the pinned ruff version')
            commands = data.get('commands')
            if not isinstance(commands, list) or not commands:
                raise ValueError('Code gate receipt lacks command results')
            expected_argv = [
                ['--version'],
                ['check', '--no-cache', 'scripts', 'tests'],
                ['format', '--no-cache', '--check', 'scripts', 'tests'],
            ]
            if len(commands) != len(expected_argv) or any(
                not isinstance(row, dict)
                or row.get('exit_code') != 0
                or not isinstance(row.get('argv'), list)
                or len(row['argv']) < 2
                or Path(row['argv'][0]).name != 'ruff'
                or not isinstance(row.get('stdout'), str)
                or not isinstance(row.get('stderr'), str)
                for row in commands
            ):
                raise ValueError('Code gate receipt has failed or incomplete commands')
            for row, expected in zip(commands, expected_argv):
                if row['argv'][1:] != expected:
                    raise ValueError('Code gate receipt commands differ from pinned gate')
        if relative in ('evidence/bounded-agent.json', 'evidence/bounded-boundary.json') and status == 'PASS':
            validate_boundary(data)
            if relative.endswith('bounded-agent.json'):
                from probe_bounded_handoff import validate_agent_exercise

                validate_agent_exercise(data)
                calls = data['actual_tool_calls']
                transcript = data.get('transcript')
                required_reads = {
                    'AGENTS.md',
                    'START.md',
                    'openspec/config.yaml',
                    'openspec/changes/recover-current/tasks.md',
                }
                if (
                    not isinstance(calls, list)
                    or not isinstance(transcript, dict)
                    or not required_reads.issubset(set(transcript.get('files_read', [])))
                    or not any(
                        call.get('name') == 'terminal'
                        and call.get('result', {}).get('exit_code') == 0
                        and 'openspec instructions apply' in str(call.get('arguments'))
                        for call in calls
                        if isinstance(call, dict)
                    )
                ):
                    raise ValueError('Agent receipt lacks required task and rule reads')
                if data.get('model_requests') is None or not data.get('model_requests'):
                    raise ValueError('Agent receipt is missing model request evidence')
        return {'status': status, 'evidence': relative, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {'status': 'FAIL', 'evidence': relative, 'reason': str(exc)}


def deployment_verification(root):
    receipts = {
        'new_process': (
            'evidence/new-process-check.json',
            ['scripts/capture_deployment.py', 'scripts/evidence_state.py', 'openspec/config.yaml'],
        ),
        'synthetic_mechanism': ('evidence/mechanism-smoke.json', ['scripts/mechanism_smoke.py']),
        'project_rules_prompt_loading': (
            'evidence/project-rules-load.json',
            ['AGENTS.md', 'scripts/verify_project_rules.py'],
        ),
        'resume_path': (
            'evidence/resume-path.json',
            ['AGENTS.md', 'START.md', 'openspec/config.yaml', 'scripts/verify_resume_path.py'],
        ),
        'bounded_tools': (
            'evidence/bounded-boundary.json',
            ['scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py'],
        ),
        'bounded_agent_handoff': (
            'evidence/bounded-agent.json',
            ['scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py'],
        ),
        'code_gate': ('evidence/code-gate.json', ['scripts/verify_code_gate.py', 'ruff.toml']),
    }
    checks = {
        name: receipt_status(root, path, required_sources=sources)['status']
        for name, (path, sources) in receipts.items()
    }
    checks.update(
        {
            'real_task_effectiveness': 'NOT_RUN',
            'windows_local_backend': 'NOT_RUN',
            'token_saving': None,
            'cost_saving': None,
        }
    )
    return checks


def build_manifest(root, previous):
    root = Path(root).resolve()
    manifest = deepcopy(previous)
    checks = deployment_verification(root)
    checks['agent_handoff'] = checks['bounded_agent_handoff']
    manifest.update(
        {
            'schema_version': 2,
            'at': datetime.now(timezone.utc).isoformat(),
            'workspace': str(root),
            'verification': checks,
        }
    )
    components = manifest.setdefault('components', {})
    for name, check, active in [
        ('automatic_project_rules', 'project_rules_prompt_loading', 'ACTIVE'),
        ('resume_path', 'resume_path', 'ACTIVE_READ_ON_START'),
    ]:
        component = components.setdefault(name, {})
        component['status'] = active if checks[check] == 'PASS' else checks[check]
        component['verification_status'] = checks[check]
        if name == 'automatic_project_rules':
            rule_receipt = receipt_status(root, 'evidence/project-rules-load.json')
            if rule_receipt['status'] == 'PASS':
                evidence = json.loads((root / 'evidence/project-rules-load.json').read_text(encoding='utf-8'))
                target = Path(evidence['target']).resolve(strict=True)
                component['path'] = str(target)
                component['sha256'] = evidence['sha256']
                component['verified_at'] = evidence['at']
            elif component['status'] == 'ACTIVE':
                component['status'] = rule_receipt['status']
                component['verification_status'] = rule_receipt['status']
    manifest['historical_failures'] = deepcopy(manifest.get('historical_failures', []))
    historical = root / 'evidence/agent-handoff-assessment.json'
    if historical.is_file():
        try:
            data = json.loads(historical.read_text(encoding='utf-8'))
            if isinstance(data, dict) and data.get('overall') == 'FAIL':
                item = {
                    'result': 'FAIL',
                    'classification': 'FAIL_SCOPE',
                    'evidence': 'evidence/agent-handoff-assessment.json',
                    'sha256': hashlib.sha256(historical.read_bytes()).hexdigest(),
                    'assessment': data,
                }
                if item not in manifest['historical_failures']:
                    manifest['historical_failures'].append(item)
        except (OSError, ValueError):
            manifest['historical_failures'].append(
                {
                    'result': 'FAIL',
                    'evidence': 'evidence/agent-handoff-assessment.json',
                    'reason': 'Historical assessment is unreadable',
                }
            )
    manifest['evidence'] = sorted(
        set(manifest.get('evidence', []))
        | {
            'evidence/bounded-agent.json',
            'evidence/bounded-boundary.json',
            'evidence/resume-path.json',
            'evidence/new-process-check.json',
            'evidence/code-gate.json',
        }
    )
    return manifest
