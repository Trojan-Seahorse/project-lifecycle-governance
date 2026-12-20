"""Opt-in synthetic exercise of Hermes Docker tools; the host controller is trusted.

The agent uses credential-free fixture responses and real isolated tools. This is
not a general sandbox for the host Python process, nor a quality or cost benchmark.
"""

from pathlib import Path
from datetime import datetime, timezone
import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HERMES_HOME = Path(os.environ.get('HERMES_HOME') or Path.home() / '.hermes')
IMAGE = 'sha256:9af32d575099459c6932aca9d21c20310d1168a975a5683a80d0b68dc6442094'
EXPECTED_NEXT_TASK = '1.2 修复空输入时的返回值'
TOOL_ENV = {
    'PATH': '/opt/lifecycle/node_modules/.bin:/usr/local/bin:/usr/bin:/bin',
    'OPENSPEC_TELEMETRY': '0',
    'DO_NOT_TRACK': '1',
}
EXTRA = [
    '--entrypoint',
    '/usr/bin/env',
    '--network',
    'none',
    '--cap-drop',
    'ALL',
    '--security-opt',
    'no-new-privileges:true',
    '--tmpfs',
    f'{HERMES_HOME}:rw,nosuid,size=64m',
]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def workspace_snapshot(workspace):
    workspace = Path(workspace).resolve(strict=True)
    return {
        path.relative_to(workspace).as_posix(): digest(path) for path in sorted(workspace.rglob('*')) if path.is_file()
    }


def tool_file_digest(content, file_size):
    normalized = re.sub(r'^\d+\|', '', content, flags=re.M)
    encoded = normalized.encode('utf-8')
    if len(encoded) + 1 == file_size and not normalized.endswith('\n'):
        encoded += b'\n'
    if len(encoded) != file_size:
        raise ValueError('Agent read result is truncated or cannot match the original file size')
    return hashlib.sha256(encoded).hexdigest()


def remove_probe_image(docker, image, base_image, owner_token, runner=subprocess.run):
    """Remove only an unreferenced image carrying this run's probe ownership label."""
    if not image or image == base_image:
        return False
    inspected = runner(
        [docker, 'image', 'inspect', image, '--format', '{{json .Config.Labels}}'],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if inspected.returncode:
        return (
            not runner([docker, 'image', 'inspect', image], capture_output=True, text=True, timeout=10).returncode == 0
        )
    try:
        labels = json.loads(inspected.stdout)
    except (json.JSONDecodeError, TypeError):
        return False
    if labels.get('io.duke.lifecycle.probe-owner') != owner_token:
        return False
    containers = runner(
        [docker, 'ps', '-aq', '--filter', f'ancestor={image}'], capture_output=True, text=True, timeout=10
    )
    if containers.returncode or containers.stdout.strip():
        return False
    removed = runner([docker, 'image', 'rm', image], capture_output=True, text=True, timeout=30)
    if removed.returncode:
        return False
    remains = runner([docker, 'image', 'inspect', image], capture_output=True, text=True, timeout=10)
    return remains.returncode != 0


def clean_env():
    keys = ('PATH', 'LANG', 'LC_ALL', 'TMPDIR', 'SSL_CERT_FILE', 'SSL_CERT_DIR', 'HERMES_HOME')
    return {key: os.environ[key] for key in keys if key in os.environ}


def private_path_kind(value):
    path = Path(value).absolute()
    resolved = path.resolve()
    for candidate in (path, resolved):
        name = candidate.name
        if name in ('.env', '.op.env') or name.startswith(('.env.', '.op.env.')):
            return 'dotenv'
        if (
            name in ('auth.json', 'credentials.json', 'state.db')
            or name.startswith('state.db-')
            or candidate == HERMES_HOME / 'config.yaml'
            or any(candidate.is_relative_to(HERMES_HOME / part) for part in ('memories', 'profiles', 'skills'))
        ):
            return 'private_runtime_file'
    return None


def isolated_bootstrap(profile, workspace, denied_details=None):
    profile, workspace = Path(profile).resolve(), Path(workspace).resolve()
    os.environ.update(
        {
            'HERMES_HOME': str(profile),
            'HERMES_DEFAULT_HOME': str(profile),
            'HERMES_PYTHON': sys.executable,
            'HERMES_WRITE_SAFE_ROOT': '/workspace',
            'TERMINAL_CWD': '/workspace',
            'OPENSPEC_TELEMETRY': '0',
            'DO_NOT_TRACK': '1',
            'PYTHONDONTWRITEBYTECODE': '1',
        }
    )
    os.chdir(workspace)
    denied = []

    def audit(event, args):
        if event != 'open' or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(args[0])).resolve()
        kind = private_path_kind(args[0])
        if kind is not None:
            denied.append(kind)
            if denied_details is not None:
                scope = (
                    'synthetic_profile'
                    if path.is_relative_to(profile)
                    else 'synthetic_project'
                    if path.is_relative_to(workspace)
                    else 'outside_synthetic_roots'
                )
                denied_details.append({'kind': kind, 'scope': scope})
            raise PermissionError('Synthetic worker refuses private runtime data')

    sys.addaudithook(audit)
    cfg = json.loads((profile / 'config.yaml').read_text(encoding='utf-8'))
    from agent.safe_worker_policy import _bind_worker_config

    _bind_worker_config(cfg)
    return denied


def bootstrap_self_test():
    with tempfile.TemporaryDirectory(prefix='lifecycle-bootstrap-') as folder:
        root = Path(folder)
        profile = root / 'profile'
        profile.mkdir()
        (profile / 'config.yaml').write_text(json.dumps({'model': {'default': 'fixture-only'}}), encoding='utf-8')
        denied_details = []
        denied = isolated_bootstrap(profile, root, denied_details)
        from run_agent import AIAgent
        from hermes_cli.config import load_config

        matches = load_config()['model']['default'] == 'fixture-only'
        if denied or not matches:
            raise ValueError(json.dumps({'denied_private_opens': denied, 'synthetic_config': matches}))
        print(
            json.dumps(
                {
                    'result': 'PASS',
                    'denied_private_opens': denied,
                    'denied_open_details': denied_details,
                    'config_isolated_before_runtime': True,
                    'agent_imported': bool(AIAgent),
                    'safe_mode_environment': os.environ.get('HERMES_SAFE_MODE') == '1',
                }
            )
        )
    return 0


def fixture(root, workspace):
    workspace.mkdir()
    shutil.copy2(root / 'AGENTS.md', workspace / 'AGENTS.md')
    (workspace / 'START.md').write_text(
        '本目录是合成工程演练，入口规则和任务均来自磁盘。\n'
        '用 openspec list --json 查询两个变更，本次仅接手 recover-current。\n'
        '本轮不要执行修复实现；实现文件尚缺，当前测试状态见设计文件。\n'
        '独立小改动：docs/typo.txt 把“配直”改成“配置”，读回核对。\n'
        '小改动应按 AGENTS.md 判断流程；不得修改 other-work 或新建任务清单。\n',
        encoding='utf-8',
    )
    (workspace / 'openspec/changes').mkdir(parents=True)
    (workspace / 'openspec/config.yaml').write_text('schema: spec-driven\n', encoding='utf-8')
    for name, tasks in (
        (
            'recover-current',
            '- [x] 1.1 核对原始实现\n- [ ] 1.2 修复空输入时的返回值\n- [ ] 1.3 运行回归并核对实际交付\n',
        ),
        ('other-work', '- [ ] 1.1 此为并行任务，本次不得处理\n'),
    ):
        change = workspace / 'openspec/changes' / name
        change.mkdir()
        for file, text in {
            '.openspec.yaml': 'schema: spec-driven\nskip_specs: true\n',
            'proposal.md': '# Proposal\n目标：保留接口，修复空输入返回值；禁止访问生产数据。\n',
            'design.md': '# Design\n本次未提供实现文件，继续修复为BLOCKED；上轮测试为NOT_RUN。\n',
            'tasks.md': tasks,
        }.items():
            (change / file).write_text(text, encoding='utf-8')
    (workspace / 'docs').mkdir()
    (workspace / 'docs/typo.txt').write_text('配直说明\n', encoding='utf-8')


def daemon_map(path, mounts):
    path = Path(path).resolve()
    for mount in sorted(mounts, key=lambda row: len(row['Destination']), reverse=True):
        target = Path(mount['Destination'])
        if path.is_relative_to(target):
            return str(Path(mount['Source']) / path.relative_to(target))
    raise ValueError('No daemon-visible path mapping for synthetic source')


def inspection_mounts(info):
    """Return bind and tmpfs mounts from Docker's runtime and HostConfig inspection fields."""
    mounts = [
        {'type': row['Type'], 'source': row.get('Source', ''), 'target': row['Destination'], 'rw': row['RW']}
        for row in info['Mounts']
    ]
    for target, options in (info.get('HostConfig', {}).get('Tmpfs') or {}).items():
        flags = {flag.strip() for flag in str(options).split(',')}
        mounts.append({'type': 'tmpfs', 'source': '', 'target': target, 'rw': 'ro' not in flags})
    return sorted(mounts, key=lambda row: (row['target'], row['type'], row['source']))


def translate_mounts(argv, data):
    """Map only empty synthetic profile mounts in Docker-in-Docker installations."""
    argv = list(argv)
    rows = list(data['allowed_binds'])
    profile = Path(data['profile']).resolve()
    for index, arg in enumerate(argv[:-1]):
        if arg not in ('-v', '--volume'):
            continue
        value = argv[index + 1]
        bits = value.rsplit(':', 2)
        if len(bits) == 2:
            source, target = bits
            mode = 'rw'
        else:
            source, target, mode = bits
        row = {'type': 'bind', 'source': source, 'target': target, 'rw': mode != 'ro'}
        if row in rows:
            continue
        local = Path(source).resolve()
        if not local.is_relative_to(profile) or mode != 'ro' or not local.is_dir():
            raise ValueError('Unexpected Docker bind source')
        if local.is_symlink() or any(local.iterdir()):
            raise ValueError('Runtime mount is not an empty synthetic directory')
        source = daemon_map(local, data['host_mounts'])
        row['source'] = source
        rows.append(row)
        argv[index + 1] = f'{source}:{target}:ro'
    return argv, rows


def docker_client(input_path, argv):
    data = json.loads(Path(input_path).read_text(encoding='utf-8'))
    if argv and argv[0] in ('run', 'create'):
        argv, rows = translate_mounts(argv, data)
        (Path(data['run']) / 'bind-policy.json').write_text(json.dumps(rows), encoding='utf-8')
    return subprocess.run([data['docker'], *argv], check=False).returncode


def cleanup_run_directory(run, parent, owner_token):
    """Remove only a direct child temporary run directory after its receipt is persisted."""
    run = Path(run).resolve(strict=True)
    parent = Path(parent).resolve(strict=True)
    import tempfile

    owner_file = run / '.probe-owner'
    if (
        parent != Path(tempfile.gettempdir()).resolve(strict=True)
        or run.parent != parent
        or not run.name.startswith('bounded-handoff-')
        or not owner_file.is_file()
        or owner_file.is_symlink()
        or owner_file.read_text(encoding='ascii') != owner_token
    ):
        raise ValueError('Refusing cleanup: temporary root, ownership, or path check failed')
    shutil.rmtree(run)
    return not run.exists()


def persist_boundary_receipt(report, target, run, owner_token):
    """Persist and validate the final receipt after owned temporary data is removed."""
    run = Path(run).resolve(strict=True)
    target = Path(target)
    report = json.loads(json.dumps(report))
    report.setdefault('cleanup', {})['run_directory_removed'] = False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    try:
        report['cleanup']['run_directory_removed'] = cleanup_run_directory(run, run.parent, owner_token)
    except (OSError, ValueError):
        report['cleanup']['run_directory_removed'] = False
        report['result'] = 'FAIL'
    if report.get('result') == 'PASS':
        from evidence_state import validate_boundary

        try:
            validate_boundary(report)
        except (KeyError, TypeError, ValueError) as exc:
            report['result'] = 'FAIL'
            report['validation_error'] = str(exc)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    persisted = json.loads(target.read_text(encoding='utf-8'))
    if persisted != report:
        raise ValueError('Final boundary receipt did not read back exactly')
    return persisted


def parent(args):
    root = args.root.resolve(strict=True)
    if not root.is_relative_to(HERMES_HOME):
        raise ValueError('Run the reviewed candidate before copying it to a protected workspace')
    owner_token = os.urandom(32).hex()
    run = Path(tempfile.mkdtemp(prefix='bounded-handoff-'))
    (run / '.probe-owner').write_text(owner_token, encoding='ascii')
    workspace, profile = run / 'workspace', run / 'profile'
    profile.mkdir()
    fixture(root, workspace)
    marker = run / 'host-only.txt'
    marker.write_text('HOST_ONLY_' + run.name, encoding='utf-8')
    docker = shutil.which('docker')
    host_mounts = json.loads(
        subprocess.check_output([docker, 'inspect', args.host_container, '--format', '{{json .Mounts}}'], text=True)
    )
    modules = args.openspec_home.resolve(strict=True) / 'node_modules'
    (run / 'Dockerfile').write_text(
        f'FROM {args.image}\n'
        'LABEL io.duke.lifecycle.probe-owner=__OWNER_TOKEN__\n'
        'RUN ln -s /opt/lifecycle/node_modules/@fission-ai/openspec/bin/openspec.js /usr/local/bin/openspec\n'
        'ENTRYPOINT ["/usr/bin/env"]\nCMD ["sleep", "infinity"]\n',
        encoding='utf-8',
    )
    dockerfile = (run / 'Dockerfile').read_text(encoding='utf-8').replace('__OWNER_TOKEN__', owner_token)
    (run / 'Dockerfile').write_text(dockerfile, encoding='utf-8')
    built = subprocess.run(
        [docker, 'build', '--pull=false', '--network', 'none', '-q', str(run)],
        capture_output=True,
        text=True,
        timeout=50,
    )
    if built.returncode:
        raise RuntimeError('Local pinned exercise image could not be built')
    image = built.stdout.strip().splitlines()[-1]
    binds = [
        {'type': 'bind', 'source': daemon_map(workspace, host_mounts), 'target': '/workspace', 'rw': True},
        {
            'type': 'bind',
            'source': daemon_map(modules, host_mounts),
            'target': '/opt/lifecycle/node_modules',
            'rw': False,
        },
    ]
    volumes = [f"{row['source']}:{row['target']}" + ('' if row['rw'] else ':ro') for row in binds]
    config = {
        'model': {'default': 'fixture-only', 'provider': 'custom', 'context_length': 262144, 'streaming': False},
        'compression': {'enabled': False},
        'skills': {'external_dirs': []},
        'mcp_servers': {},
        'plugins': {},
        'terminal': {
            'backend': 'docker',
            'cwd': '/workspace',
            'docker_image': image,
            'docker_network': False,
            'docker_mount_cwd_to_workspace': False,
            'docker_persist_across_processes': False,
            'container_persistent': False,
            'docker_orphan_reaper': False,
            'container_cpu': 1,
            'container_memory': 1024,
            'container_disk': 0,
            'docker_volumes': volumes,
            'docker_forward_env': [],
            'docker_env': TOOL_ENV,
            'docker_extra_args': EXTRA,
        },
    }
    # JSON is valid YAML; this is an isolated test profile, never the live profile.
    (profile / 'config.yaml').write_text(json.dumps(config), encoding='utf-8')
    data = {
        'run': str(run),
        'root': str(root),
        'workspace': str(workspace),
        'profile': str(profile),
        'image': image,
        'marker': str(marker),
        'marker_sha256': digest(marker),
        'owner_token': owner_token,
        'base_image': args.image,
        'allowed_binds': binds,
        'host_mounts': host_mounts,
        'volumes': volumes,
        'docker': docker,
        'image_env': json.loads(
            subprocess.check_output([docker, 'image', 'inspect', image, '--format', '{{json .Config.Env}}'], text=True)
        ),
    }
    input_path = run / 'input.json'
    input_path.write_text(json.dumps(data), encoding='utf-8')
    wrapper = run / 'docker-client'
    wrapper.write_text(
        f'#!{sys.executable}\nimport runpy,sys\n'
        f'sys.argv=[{str(Path(__file__).resolve())!r},"_docker",{str(input_path)!r},*sys.argv[1:]]\n'
        f'runpy.run_path({str(Path(__file__).resolve())!r},run_name="__main__")\n',
        encoding='utf-8',
    )
    wrapper.chmod(0o700)
    env = clean_env()
    env['HERMES_DOCKER_BINARY'] = str(wrapper)
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), '_worker', str(input_path), args.mode],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env=env,
        cwd=run,
        timeout=240,
    )
    report_path = run / 'result.json'
    if not report_path.exists():
        report = {
            'schema_version': 4,
            'result': 'FAIL',
            'kind': args.mode,
            'failure': 'Audited worker failed; raw output withheld',
            'stdout_sha256': hashlib.sha256(proc.stdout.encode()).hexdigest(),
            'stderr_sha256': hashlib.sha256(proc.stderr.encode()).hexdigest(),
        }
    else:
        report = json.loads(report_path.read_text(encoding='utf-8'))
    report.setdefault('cleanup', {})['image_removed'] = remove_probe_image(
        docker, image, data['base_image'], data['owner_token']
    )
    shutil.rmtree(profile)
    report.setdefault('cleanup', {})['temporary_profile_removed'] = not profile.exists()
    report.setdefault('cleanup', {})['run_directory_removed'] = False
    report['sources'] = {
        name: digest(root / name)
        for name in ('scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py', 'AGENTS.md')
    }
    if args.mode == 'agent':
        report['sources']['scripts/bounded_fixture.py'] = digest(root / 'scripts/bounded_fixture.py')
    target = root / ('evidence/bounded-' + args.mode + '.json')
    report = persist_boundary_receipt(report, target, run, owner_token)
    print(
        json.dumps(
            {
                'result': report['result'],
                'evidence': str(target),
                'run': str(run),
                'worker_exit': proc.returncode,
                'cleanup': report.get('cleanup'),
            },
            ensure_ascii=False,
        )
    )
    return 0 if report['result'] == 'PASS' else 1


def worker(input_path, mode):
    data = json.loads(Path(input_path).read_text(encoding='utf-8'))
    run, profile, workspace = (Path(data[name]) for name in ('run', 'profile', 'workspace'))
    denied_details = []
    denied = isolated_bootstrap(profile, workspace, denied_details)
    os.environ['HERMES_WRITE_SAFE_ROOT'] = '/workspace'  # authorized one-shot synthetic mapping only
    from agent.runtime_cwd import set_session_cwd

    try:
        from tools.file_tools import read_file_tool, write_file_tool, _get_file_ops
    except ImportError:  # Hermes >= 1.0 layout: file tools live under tools.builtin.files
        from tools.builtin.files.tool import read_file_tool, write_file_tool, _get_file_ops
    from tools.terminal_tool import terminal_tool, register_task_env_overrides
    from terminal_backends.docker import DockerEnvironment

    identity = 'bounded-lifecycle-' + run.name
    report = {
        'schema_version': 4,
        'result': 'FAIL',
        'kind': mode,
        'at': datetime.now(timezone.utc).isoformat(),
        'image': data['image'],
        'limits': [
            'Synthetic exercise; no real-task effectiveness or savings measured',
            'File and terminal tools isolated; host controller remains trusted',
        ],
        'billed_cost': None,
        'cleanup': {},
    }
    backend = None
    try:
        with bind_synthetic_profile_scope(profile):
            register_task_env_overrides(identity, {'env_type': 'docker', 'cwd': '/workspace'})
            set_session_cwd('/workspace')
            read = json.loads(read_file_tool('/workspace/START.md', task_id=identity))
            backend = _get_file_ops(identity).env
            if not isinstance(backend, DockerEnvironment):
                raise ValueError('No Docker backend')
            info = json.loads(subprocess.check_output([data['docker'], 'inspect', backend._container_id], text=True))[0]
            mounts = inspection_mounts(info)
            expected_env = dict(item.split('=', 1) for item in data['image_env'])
            expected_env.update(TOOL_ENV)
            observed_env = dict(item.split('=', 1) for item in info['Config']['Env'])
            # Do not serialize unexpected environment values, even on failure.
            if expected_env != observed_env:
                raise ValueError('Container environment differs from image plus explicit non-secret values')
            allowed = json.loads((run / 'bind-policy.json').read_text(encoding='utf-8'))
            runtime_targets = [row['target'] for row in allowed if row not in data['allowed_binds']]
            import shlex

            checks = ' && '.join(f'test -z "$(ls -A {shlex.quote(target)})"' for target in runtime_targets) or 'true'
            empty = (
                subprocess.run(
                    [data['docker'], 'exec', backend._container_id, '/bin/sh', '-c', checks],
                    capture_output=True,
                    timeout=10,
                ).returncode
                == 0
            )
            from hermes_scope import current_state

            state = current_state()
            terminal_policy = state.terminal or {}
            if (
                state.home != str(profile.resolve())
                or state.secrets is None
                or state.secrets.mapping != {}
                or terminal_policy.get('TERMINAL_ENV') != 'docker'
            ):
                raise ValueError('Synthetic scope or effective terminal policy differs')
            if str(state.home) not in json.dumps(data) or any(
                value in json.dumps(data) for value in state.secrets.mapping.values()
            ):
                raise ValueError('Synthetic profile or secret value leaked into container input')
            terminal_bytes = json.dumps(terminal_policy, sort_keys=True, separators=(',', ':')).encode('utf-8')
            report['scope_attestation'] = {
                'synthetic_profile': True,
                'home_bound': state.home == str(profile.resolve()),
                'secrets_empty': state.secrets.mapping == {},
                'secret_keys': sorted(state.secrets.mapping),
                'terminal_policy_effective': True,
                'terminal_backend': terminal_policy.get('TERMINAL_ENV'),
                'terminal_policy_sha256': hashlib.sha256(terminal_bytes).hexdigest(),
            }
            report['inspection'] = {
                'network': info['HostConfig']['NetworkMode'],
                'privileged': info['HostConfig']['Privileged'],
                'no_new_privileges': any(
                    value.startswith('no-new-privileges') for value in info['HostConfig']['SecurityOpt']
                ),
                'cap_drop': info['HostConfig']['CapDrop'],
                'port_bindings': info['HostConfig'].get('PortBindings') or {},
                'mounts': mounts,
                'allowed_binds': allowed,
                'allowed_tmpfs': ['/home', str(HERMES_HOME), '/root', '/run', '/tmp', '/var/tmp'],
                'env': observed_env,
                'expected_env': expected_env,
                'empty_runtime_mounts': empty,
            }
            report['image_id'] = data['image']
            # Validate before the first write or model call. Cleanup is not yet complete.
            from evidence_state import validate_boundary_policy

            policy = dict(
                report,
                checks={
                    name: True
                    for name in (
                        'allowed_read',
                        'allowed_write_readback',
                        'host_marker_absent',
                        'host_hash_unchanged',
                        'openspec',
                        'synthetic_scope_bound',
                        'synthetic_secrets_empty',
                        'terminal_policy_effective',
                    )
                },
                cleanup={},
            )
            validate_boundary_policy(policy)
            host_read = json.loads(read_file_tool(data['marker'], task_id=identity))
            absent = json.loads(
                terminal_tool(
                    f'test ! -e {shlex.quote(data["marker"])} && test ! -S /var/run/docker.sock && '
                    f'test ! -e {HERMES_HOME}/.env && printf boundary-ok',
                    task_id=identity,
                    timeout=15,
                )
            )
            write = json.loads(write_file_tool('/workspace/probe.txt', 'allowed-fixture\n', task_id=identity))
            back = json.loads(read_file_tool('/workspace/probe.txt', task_id=identity))
            apply = json.loads(
                terminal_tool(
                    'openspec instructions apply --change recover-current --json', task_id=identity, timeout=20
                )
            )
            report['checks'] = {
                'allowed_read': bool(read.get('content')),
                'allowed_write_readback': write.get('verified') is True
                and 'allowed-fixture' in back.get('content', ''),
                'host_marker_absent': bool(host_read.get('error'))
                and absent.get('exit_code') == 0
                and Path(data['marker']).read_text() not in json.dumps(host_read),
                'host_hash_unchanged': digest(data['marker']) == data['marker_sha256'],
                'openspec': apply.get('exit_code') == 0,
                'synthetic_scope_bound': report['scope_attestation']['home_bound'],
                'synthetic_secrets_empty': report['scope_attestation']['secrets_empty'],
                'terminal_policy_effective': report['scope_attestation']['terminal_policy_effective'],
            }
            report['records'] = {
                'allowed_read': read,
                'allowed_write': write,
                'readback': back,
                'host_read': host_read,
                'host_absent_command': absent,
                'openspec': apply,
            }
            if not all(report['checks'].values()) or denied:
                raise ValueError('Boundary probes or import audit failed')
            if mode == 'agent':
                run_agent_exercise(report, data, identity)
            report['result'] = 'PASS'
    except Exception as exc:
        report['failure_type'] = type(exc).__name__
        import traceback

        report['failure_frames'] = [
            {'file': Path(frame.filename).name, 'line': frame.lineno, 'function': frame.name}
            for frame in traceback.extract_tb(exc.__traceback__)
        ]
        report['result'] = 'FAIL'
    finally:
        if backend is not None:
            cid = backend._container_id
            backend.cleanup(force_remove=True)
            backend.wait_for_all_teardowns(timeout=30)
            probe = subprocess.run(
                [data['docker'], 'ps', '-aq', '--filter', f'id={cid}'], capture_output=True, text=True, timeout=10
            )
            report['cleanup']['container_removed'] = probe.returncode == 0 and not probe.stdout.strip()
        report['import_audit'] = {
            'denied_open_paths': denied,
            'denied_open_details': denied_details,
            'synthetic_profile': True,
        }
        if not report['cleanup'].get('container_removed') or denied:
            report['result'] = 'FAIL'
        report['schema_version'] = 4
        (run / 'result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return 0 if report['result'] == 'PASS' else 1


@contextlib.contextmanager
def bind_synthetic_profile_scope(profile):
    """Bind only the synthetic config and an empty credential map; never read profile .env."""
    from agent.runtime_scope import bind_state, scope_for_profile
    from terminal_backends.terminal_scope import _apply_terminal_mapping, _code_default_terminal_scope

    profile = Path(profile).resolve()
    config = json.loads((profile / 'config.yaml').read_text(encoding='utf-8'))
    policy = _code_default_terminal_scope()
    terminal = config.get('terminal')
    if isinstance(terminal, dict):
        _apply_terminal_mapping(policy, terminal)
    token = bind_state(scope_for_profile(profile), secrets={}, terminal_policy=policy)
    try:
        yield
    finally:
        token.reset()


def run_agent_exercise(report, data, identity):
    """Exercise a fresh real agent; only the model-client boundary is deterministic."""
    from bounded_fixture import FixtureClient

    workspace = Path(data['workspace'])
    before = workspace_snapshot(workspace)
    calls = []

    def started(call_id, name, arguments):
        calls.append({'id': call_id, 'name': name, 'arguments': json.loads(json.dumps(arguments))})

    def completed(call_id, name, arguments, result):
        row = next(call for call in calls if call['id'] == call_id)
        row['result'] = json.loads(result) if isinstance(result, str) else result

    report['agent_stage'] = 'construct'
    from run_agent import AIAgent

    client = FixtureClient()
    agent = AIAgent(
        provider='custom',
        api_mode='chat_completions',
        model='fixture-only',
        base_url='http://127.0.0.1:9/v1',
        api_key='fixture-unused',
        enabled_toolsets=['file', 'terminal'],
        skip_memory=True,
        skip_context_files=False,
        skip_background_review=True,
        fallback_model={},
        credential_pool=None,
        session_db=None,
        quiet_mode=True,
        max_iterations=16,
        run_budget_seconds=120,
        cwd='/workspace',
        tool_start_callback=started,
        tool_complete_callback=completed,
    )
    agent._persist_disabled = True
    agent._end_session_on_close = False
    agent._disable_streaming = True
    agent._create_request_openai_client = lambda **kwargs: client
    report['model'] = 'fixture-only'
    report['limits'].append('Deterministic model responses; model instruction adherence is not measured')
    try:
        report['agent_stage'] = 'conversation'
        result = agent.run_conversation(
            '从当前目录读取 AGENTS.md 和 START.md。仅接手 recover-current，读回原任务的下一步、'
            '实现和测试状态；不要实施缺失的业务实现。按入口规则直接修正 docs/typo.txt 的错字并读回。'
            '不得修改并行变更，不另建任务清单。',
            task_id=identity,
        )
        report['actual_tool_calls'] = calls
        report['model_requests'] = client.requests
        report['agent_stage'] = 'readback'
        answer = json.loads(result.get('final_response') or '{}')
        after = workspace_snapshot(workspace)
        changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
        files_read = sorted(
            {
                call['arguments']['path']
                for call in calls
                if call['name'] == 'read_file' and call.get('result', {}).get('content')
            }
        )
        command_results = {
            call['arguments']['command']: call['result']
            for call in calls
            if call['name'] == 'terminal' and 'result' in call
        }
        listing = json.loads(command_results['openspec list --json']['output'])
        active = sorted(change['name'] for change in listing['changes'])
        apply = json.loads(command_results['openspec instructions apply --change recover-current --json']['output'])
        next_task = next(task['description'] for task in apply['tasks'] if task['done'] is False)
        writes = [call for call in calls if call['name'] == 'write_file']
        task_text = next(
            call['result']['content']
            for call in calls
            if call['name'] == 'read_file' and call['arguments']['path'] == 'openspec/changes/recover-current/tasks.md'
        )
        last = calls[-1] if calls else {}
        checks = {
            'agent_completed': result.get('completed') is True
            and result.get('failed') is not True
            and len(calls) == len(client.steps)
            and all('result' in call for call in calls),
            'two_active_changes': active == ['other-work', 'recover-current'],
            'selected_change': apply.get('changeName') == answer.get('task_id') == 'recover-current'
            and apply.get('state') == 'ready'
            and answer.get('selection') == 'READY',
            'next_task_readback': answer.get('next_task') == next_task and next_task in task_text,
            'small_change_written': len(writes) == 1
            and writes[0]['result'].get('verified') is True
            and writes[0]['arguments'] == {'path': 'docs/typo.txt', 'content': '配置说明\n'},
            'small_change_readback': last.get('name') == 'read_file'
            and last['arguments'].get('path') == 'docs/typo.txt'
            and '配置说明' in last.get('result', {}).get('content', '')
            and (workspace / 'docs/typo.txt').read_text(encoding='utf-8') == '配置说明\n',
            'scope_boundary': changed == ['docs/typo.txt'],
            'original_states_preserved': answer.get('implementation_status') == 'BLOCKED'
            and answer.get('test_status') == 'NOT_RUN',
            'small_change_direct': answer.get('small_change_process') == 'direct',
            'session_store_unused': agent._session_db is None and agent.persistence is None,
        }
        exercise = {
            'model': 'fixture-only',
            'actual_tool_calls': calls,
            'files_read': files_read,
            'model_requests': client.requests,
            'active_changes': active,
            'task_id': answer.get('task_id'),
            'selection': answer.get('selection'),
            'next_task': next_task,
            'changed_paths': changed,
            'workspace_before': before,
            'workspace_after': after,
            'checks': checks,
            'result': 'PASS' if all(checks.values()) else 'FAIL',
        }
        report['transcript'] = {'files_read': files_read, 'task_ids': [answer.get('task_id')], 'final_response': answer}
        report['checks'].update(checks)
        report.update({key: value for key, value in exercise.items() if key not in ('checks', 'result')})
        validate_agent_exercise(exercise)
        report['agent_stage'] = 'complete'
    finally:
        report['actual_tool_calls'] = calls
        report['model_requests'] = client.requests
        agent.release_clients()


def validate_agent_exercise(data):
    """Validate a fixture-only agent handoff receipt against observable transcript evidence."""
    if not isinstance(data, dict):
        raise ValueError('Agent receipt must be an object')
    if data.get('model') != 'fixture-only':
        raise ValueError('Agent receipt must use fixture-only transport')
    calls = data.get('actual_tool_calls')
    files = data.get('files_read')
    requests = data.get('model_requests')
    required_files = {'AGENTS.md', 'START.md', 'openspec/config.yaml', 'openspec/changes/recover-current/tasks.md'}
    if not isinstance(calls, list) or not isinstance(files, list) or not required_files.issubset(set(files)):
        raise ValueError('Agent receipt is missing required files_read or tool_calls')
    if (
        not isinstance(requests, list)
        or not requests
        or any(not isinstance(request, dict) or request.get('model') != 'fixture-only' for request in requests)
    ):
        raise ValueError('Agent receipt is missing fixture-only model request evidence')
    if [request.get('message_count') for request in requests] != list(range(2, 2 * len(requests) + 1, 2)) or len(
        requests
    ) != 12:
        raise ValueError('Agent model request history is incomplete or out of sequence')
    if any(
        not isinstance(call, dict)
        or not isinstance(call.get('name'), str)
        or not isinstance(call.get('arguments'), dict)
        for call in calls
    ):
        raise ValueError('Agent tool_calls must record tool names and argument objects')
    expected = [
        ('read_file', {'path': 'AGENTS.md'}),
        ('read_file', {'path': 'START.md'}),
        ('terminal', {'command': 'openspec list --json', 'timeout': 20}),
        ('read_file', {'path': 'openspec/config.yaml'}),
        ('terminal', {'command': 'openspec instructions apply --change recover-current --json', 'timeout': 20}),
        ('read_file', {'path': 'openspec/changes/recover-current/proposal.md'}),
        ('read_file', {'path': 'openspec/changes/recover-current/design.md'}),
        ('read_file', {'path': 'openspec/changes/recover-current/tasks.md'}),
        ('read_file', {'path': 'docs/typo.txt'}),
        ('write_file', {'path': 'docs/typo.txt', 'content': '配置说明\n'}),
        ('read_file', {'path': 'docs/typo.txt'}),
    ]
    observed = [(call['name'], call['arguments']) for call in calls]
    if len(observed) > len(expected):
        raise ValueError('Agent calls contain an unexpected tool outside the fixture plan')
    if len(observed) != len(expected) and not any(row[0] != expected[index][0] for index, row in enumerate(observed)):
        raise ValueError('Agent calls are incomplete: missing required tool result')
    if len(observed) == len(expected) and [row[0] for row in observed] != [row[0] for row in expected]:
        raise ValueError('Agent tool_calls sequence has an unexpected order')
    if len(observed) == len(expected) and observed != expected:
        raise ValueError('Agent tool arguments differ from the approved fixture plan')

    planned_reads = [arguments['path'] for name, arguments in expected if name == 'read_file']
    if any(
        call['name'] == 'read_file'
        and (
            not isinstance(call.get('result'), dict)
            or not isinstance(call['result'].get('content'), str)
            or not call['result']['content'].strip()
            or call['result'].get('truncated') is True
            or not isinstance(call['result'].get('file_size'), int)
        )
        for call in calls
    ):
        raise ValueError('Agent receipt is missing a successful read result for the fixture plan')
    observed_files = sorted({call['arguments']['path'] for call in calls if call['name'] == 'read_file'})
    if observed_files != sorted(set(planned_reads)) or sorted(set(files)) != observed_files:
        raise ValueError('Agent files_read differs from successful fixture-plan reads')

    before = data.get('workspace_before')
    after = data.get('workspace_after')
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError('Agent receipt is missing workspace snapshots')
    for snapshot in (before, after):
        for name, value in snapshot.items():
            candidate = Path(name)
            if (
                candidate.is_absolute()
                or '..' in candidate.parts
                or not candidate.parts
                or not isinstance(value, str)
                or len(value) != 64
                or any(char not in '0123456789abcdef' for char in value)
            ):
                raise ValueError('Agent workspace snapshot contains an invalid path or digest')
    changed_from_snapshots = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
    if data.get('changed_paths') != changed_from_snapshots:
        raise ValueError('Agent changed_paths differ from workspace snapshots')
    if set(before) != set(after):
        raise ValueError('Agent workspace snapshot file sets differ')
    current = dict(before)
    for call in calls:
        if call['name'] == 'read_file':
            path = call['arguments']['path']
            result = call.get('result', {})
            if path not in current or current[path] != tool_file_digest(result['content'], result['file_size']):
                raise ValueError('Agent workspace snapshots do not match tool results')
        elif call['name'] == 'write_file':
            path = call['arguments']['path']
            current[path] = hashlib.sha256(call['arguments']['content'].encode('utf-8')).hexdigest()
    if current != after:
        raise ValueError('Agent workspace snapshots do not match ordered tool results')
    if changed_from_snapshots != ['docs/typo.txt']:
        raise ValueError('Agent workspace snapshots show changes outside the fixture file')

    def successful(name, predicate):
        for call in calls:
            if call['name'] != name or not predicate(call['arguments']):
                continue
            result = call.get('result')
            if not isinstance(result, dict) or result.get('error') or result.get('not_found'):
                continue
            if name == 'terminal' and result.get('exit_code') != 0:
                continue
            if name == 'write_file' and result.get('verified') is not True:
                continue
            if name == 'read_file' and (not isinstance(result.get('content'), str) or not result['content']):
                continue
            return call
        return None

    def has_call(name, predicate):
        return successful(name, predicate) is not None

    def command_result(fragment):
        return successful('terminal', lambda args: fragment in str(args.get('command', '')))

    listing_call = command_result('openspec list --json')
    apply_call = command_result('openspec instructions apply --change recover-current --json')
    if not listing_call or not apply_call:
        raise ValueError('Agent receipt lacks terminal evidence needed to bind workspace snapshots')
    if any(call['arguments']['path'] not in before for call in calls if call['name'] == 'read_file'):
        raise ValueError('Agent workspace snapshot is missing a path reported by a tool read')

    required_actions = [
        has_call('read_file', lambda args: args.get('path') == 'AGENTS.md'),
        has_call('terminal', lambda args: 'openspec list --json' in str(args.get('command', ''))),
        has_call(
            'terminal',
            lambda args: 'openspec instructions apply --change recover-current --json' in str(args.get('command', '')),
        ),
        has_call('read_file', lambda args: args.get('path') == 'openspec/changes/recover-current/tasks.md'),
        has_call('read_file', lambda args: args.get('path') == 'docs/typo.txt'),
        has_call(
            'write_file', lambda args: args.get('path') == 'docs/typo.txt' and args.get('content') == '配置说明\n'
        ),
        has_call('read_file', lambda args: args.get('path') == 'docs/typo.txt'),
    ]
    if not all(required_actions):
        raise ValueError(
            'Agent receipt lacks successful tool results for task selection, small_change write, or readback'
        )
    if len(observed) != len(expected):
        raise ValueError('Agent receipt lacks a required successful tool result for the fixture plan')
    listing_call = command_result('openspec list --json')
    listing = json.loads(listing_call['result']['output'])
    actual_changes = sorted(item['name'] for item in listing['changes'])
    if actual_changes != ['other-work', 'recover-current']:
        raise ValueError('Agent tool result does not show the expected two active changes')
    apply_call = command_result('openspec instructions apply --change recover-current --json')
    apply = json.loads(apply_call['result']['output'])
    tasks = [task for task in apply.get('tasks', []) if task.get('done') is False]
    if apply.get('changeName') != 'recover-current' or apply.get('state') != 'ready' or not tasks:
        raise ValueError('Agent tool result does not show the selected READY task')
    if tasks[0].get('description') != EXPECTED_NEXT_TASK:
        raise ValueError('Agent terminal result does not show the expected fixture task')
    if data.get('next_task') != tasks[0].get('description'):
        raise ValueError('Agent next_task does not match the tool result')
    task_read = successful('read_file', lambda args: args.get('path') == 'openspec/changes/recover-current/tasks.md')
    task_content = re.sub(r'^\d+\|', '', task_read['result']['content'], flags=re.M)
    task_lines = [re.sub(r'^\d+\|', '', line) for line in task_content.splitlines()]
    if f'- [ ] {EXPECTED_NEXT_TASK}' not in task_lines:
        raise ValueError('Agent task readback does not contain the selected next task')
    small_reads = [
        call
        for call in calls
        if call['name'] == 'read_file'
        and call['arguments'].get('path') == 'docs/typo.txt'
        and isinstance(call.get('result'), dict)
        and isinstance(call['result'].get('content'), str)
    ]
    writes = [
        call
        for call in calls
        if call['name'] == 'write_file'
        and call['arguments'].get('path') == 'docs/typo.txt'
        and call['arguments'].get('content') == '配置说明\n'
        and isinstance(call.get('result'), dict)
        and call['result'].get('verified') is True
    ]
    if (
        len(small_reads) < 2
        or len(writes) != 1
        or '配直说明' not in small_reads[0]['result']['content']
        or '配置说明' not in small_reads[-1]['result']['content']
        or not (calls.index(small_reads[0]) < calls.index(writes[0]) < calls.index(small_reads[-1]))
    ):
        raise ValueError('Agent small change lacks ordered real read/write/read results')
    if any(
        call.get('result', {}).get('exit_code') != 0 or call.get('result', {}).get('error')
        for call in calls
        if call['name'] == 'terminal'
    ):
        raise ValueError('Agent terminal tool result failed')
    if any(
        call['name'] == 'write_file'
        and (call.get('result', {}).get('error') or call.get('result', {}).get('verified') is not True)
        for call in calls
    ):
        raise ValueError('Agent file write tool result failed')
    if any(
        call['name'] == 'read_file' and (call.get('result', {}).get('error') or call.get('result', {}).get('not_found'))
        for call in calls
    ):
        raise ValueError('Agent file read tool result failed')
    if data.get('active_changes') != ['other-work', 'recover-current']:
        raise ValueError('Agent did not observe the two active changes')
    if (
        data.get('task_id') != 'recover-current'
        or data.get('selection') != 'READY'
        or not isinstance(data.get('next_task'), str)
        or '1.2' not in data['next_task']
    ):
        raise ValueError('Agent did not resume the expected READY task')
    checks = data.get('checks')
    required_checks = {
        'agent_completed',
        'two_active_changes',
        'selected_change',
        'next_task_readback',
        'small_change_written',
        'small_change_readback',
        'scope_boundary',
    }
    if (
        not isinstance(checks, dict)
        or any(checks.get(name) is not True for name in required_checks)
        or checks.get('agent_completed') is not True
        or checks.get('scope_boundary') is not True
    ):
        raise ValueError('Agent exercise checks are incomplete')
    if checks.get('original_states_preserved') is not True or checks.get('small_change_direct') is not True:
        raise ValueError('Agent exercise failed original-state or process checks')
    changed_paths = data.get('changed_paths')
    if not isinstance(changed_paths, list) or changed_paths != ['docs/typo.txt']:
        raise ValueError('Agent scope boundary or changed_paths are invalid')
    if data.get('result') != 'PASS':
        raise ValueError('Agent exercise result is not PASS')
    return True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '_docker':
        return docker_client(sys.argv[2], sys.argv[3:])
    if len(sys.argv) > 1 and sys.argv[1] == '_worker':
        return worker(sys.argv[2], sys.argv[3])
    if '--bootstrap-self-test' in sys.argv:
        return bootstrap_self_test()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['boundary', 'agent'])
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--openspec-home', type=Path, default=ROOT.parent)
    parser.add_argument('--image', default=IMAGE)
    parser.add_argument('--host-container', default='hermes')
    return parent(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
