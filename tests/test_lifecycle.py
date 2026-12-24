"""Regression battery for current project governance; no model calls."""

from pathlib import Path
import ast
import importlib.util
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HERMES_HOME = os.environ.get('HERMES_HOME') or str(Path.home() / '.hermes')
SCRIPT = ROOT / 'scripts/verify_resume_path.py'
sys.path.insert(0, str(ROOT / 'scripts'))


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ResumeChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='resume-regression-')
        self.root = Path(self.tmp.name)
        (self.root / 'openspec/changes').mkdir(parents=True)
        (self.root / 'openspec/config.yaml').write_text('schema: spec-driven\n')
        (self.root / 'AGENTS.md').write_text('Read START.md; run openspec list --json\n')
        (self.root / 'START.md').write_text('fixture\n')

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, *args):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), '--root', str(self.root), *args], capture_output=True, text=True, timeout=25
        )
        self.assertTrue(proc.stdout.strip(), proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def add_change(self, name, tasks='- [x] 1.1 Inspect\n- [ ] 1.2 Verify remaining\n'):
        change = self.root / 'openspec/changes' / name
        change.mkdir()
        (change / '.openspec.yaml').write_text('schema: spec-driven\nskip_specs: true\n')
        (change / 'proposal.md').write_text('# Proposal\nfixture\n')
        (change / 'design.md').write_text('# Design\nfixture\n')
        (change / 'tasks.md').write_text(tasks)
        return change

    def test_portable_idle(self):
        code, data = self.run_check()
        self.assertEqual((code, data['selection'], data['nonempty_recovery']), (0, 'IDLE', 'NOT_RUN'))
        self.assertEqual(Path(data['workspace']), self.root)

    def test_idle_cannot_hide_active_directories_omitted_by_cli(self):
        self.add_change('omitted-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'list':
                value['changes'] = []
            return value

        with self.assertRaisesRegex(ValueError, 'directory|directories|listed|coverage|OpenSpec'):
            mod.inspect(self.root, cli=cli)

    def test_selection(self):
        self.add_change('first-change')
        other = self.add_change('second-change')
        code, data = self.run_check()
        self.assertEqual((code, data['selection']), (2, 'NEEDS_SELECTION'))
        self.assertIsNone(data['next_task'])
        code, data = self.run_check('--change', 'second-change')
        self.assertEqual((code, data['selection']), (0, 'READY'))
        self.assertEqual(Path(data['next_task']['sourcePath']), other / 'tasks.md')
        self.assertEqual(data['next_task']['description'], '1.2 Verify remaining')

    def test_all_done(self):
        self.add_change('done-change', '- [x] 1.1 Done\n')
        code, data = self.run_check()
        self.assertEqual((code, data['selection']), (0, 'ALL_DONE'))
        self.assertIsNone(data['next_task'])

    def test_unknown_choice(self):
        self.add_change('existing-change')
        code, data = self.run_check('--change', 'absent-change')
        self.assertEqual((code, data['result']), (1, 'FAIL'))

    def test_symlink(self):
        change = self.add_change('linked-change')
        outside = self.root / 'outside.md'
        outside.write_text('- [ ] 1.1 Outside\n')
        (change / 'tasks.md').unlink()
        (change / 'tasks.md').symlink_to(outside)
        code, data = self.run_check()
        self.assertEqual((code, data['result']), (1, 'FAIL'))

    def test_progress_conflict(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'instructions':
                value['progress']['complete'] = 99
            return value

        with self.assertRaisesRegex(ValueError, 'Invalid progress values|Progress disagrees'):
            mod.inspect(self.root, cli=cli)

    def test_omitted_task_cannot_be_reported_as_complete(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'instructions':
                value['tasks'] = value['tasks'][:1]
                value['progress'] = {'total': 1, 'complete': 1, 'remaining': 0}
                value['state'] = 'all_done'
            return value

        with self.assertRaisesRegex(ValueError, 'Task coverage|List progress'):
            mod.inspect(self.root, cli=cli)

    def test_cli_outputs_cannot_both_omit_source_task(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'list':
                value['changes'][0]['completedTasks'] = 1
                value['changes'][0]['totalTasks'] = 1
            else:
                value['tasks'] = value['tasks'][:1]
                value['progress'] = {'total': 1, 'complete': 1, 'remaining': 0}
                value['state'] = 'all_done'
            return value

        with self.assertRaisesRegex(ValueError, 'task source|source task|Task coverage'):
            mod.inspect(self.root, cli=cli)

    def test_unavailable_tracking_files_block_resume(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'instructions':
                value['unavailableTrackingFiles'] = ['openspec/changes/live-change/missing.md']
            return value

        with self.assertRaisesRegex(ValueError, 'tracking files'):
            mod.inspect(self.root, cli=cli)

    def test_boolean_progress_counts_are_rejected(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'instructions':
                value['progress'] = {'total': 2, 'complete': True, 'remaining': True}
            return value

        with self.assertRaisesRegex(ValueError, 'progress.*integer|Invalid progress'):
            mod.inspect(self.root, cli=cli)

    def test_output_outside_project_is_a_json_failure(self):
        self.add_change('one-change')
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'receipt.json'
            code, data = self.run_check('--change', 'one-change', '--output', str(target))
            self.assertEqual((code, data['result']), (1, 'FAIL'))
            self.assertFalse(target.exists())

    def test_output_symlink_escape_is_a_json_failure(self):
        self.add_change('one-change')
        evidence = self.root / 'evidence'
        evidence.mkdir()
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'receipt.json'
            link = evidence / 'resume.json'
            link.symlink_to(target)
            code, data = self.run_check('--change', 'one-change', '--output', str(link))
            self.assertEqual((code, data['result']), (1, 'FAIL'))
            self.assertFalse(target.exists())

    def test_default_root_follows_script_location(self):
        portable = self.root / 'portable 根 目录'
        (portable / 'openspec/changes').mkdir(parents=True)
        (portable / 'openspec/config.yaml').write_text('schema: spec-driven\n', encoding='utf-8')
        (portable / 'AGENTS.md').write_text('Read START.md; run openspec list --json\n', encoding='utf-8')
        (portable / 'START.md').write_text('fixture\n', encoding='utf-8')
        (portable / 'scripts').mkdir()
        copy = portable / 'scripts/verify_resume_path.py'
        copy.write_text(SCRIPT.read_text(encoding='utf-8'), encoding='utf-8')
        change = portable / 'openspec/changes/portable-change'
        change.mkdir()
        (change / '.openspec.yaml').write_text('schema: spec-driven\nskip_specs: true\n', encoding='utf-8')
        (change / 'proposal.md').write_text('# Proposal\nfixture\n', encoding='utf-8')
        (change / 'design.md').write_text('# Design\nfixture\n', encoding='utf-8')
        (change / 'tasks.md').write_text('- [ ] 1.1 Inspect\n', encoding='utf-8')
        proc = subprocess.run([sys.executable, str(copy)], capture_output=True, text=True, timeout=25, cwd='/')
        self.assertTrue(proc.stdout.strip(), proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(Path(data['workspace']), portable.resolve())
        self.assertEqual(data['next_task']['description'], '1.1 Inspect')

    def test_listed_root_mismatch_is_rejected(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'list':
                value['root']['path'] = str(self.root.parent)
            return value

        with self.assertRaisesRegex(ValueError, 'Unexpected OpenSpec root'):
            mod.inspect(self.root, cli=cli)

    def test_change_directory_escape_is_rejected(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'instructions':
                value['changeDir'] = str(self.root.parent)
            return value

        with self.assertRaisesRegex(ValueError, 'Unexpected change directory'):
            mod.inspect(self.root, cli=cli)

    def test_context_file_escape_is_rejected(self):
        self.add_change('live-change')
        outside = self.root.parent / 'outside-context.md'
        outside.write_text('# outside\n', encoding='utf-8')
        mod = load('verify_resume_path')

        def cli(root, args):
            value = mod.read_cli(root, args)
            if args[0] == 'instructions':
                value['contextFiles'] = {'proposal': [str(outside)]}
            return value

        with self.assertRaisesRegex(ValueError, 'File outside allowed source'):
            mod.inspect(self.root, cli=cli)

    def test_damaged_progress_and_task_fields_are_rejected(self):
        self.add_change('live-change')
        mod = load('verify_resume_path')

        def run(mutate):
            def cli(root, args):
                value = mod.read_cli(root, args)
                if args[0] == 'instructions':
                    mutate(value)
                return value

            with self.assertRaises(ValueError):
                mod.inspect(self.root, cli=cli)

        cases = {
            'progress total': lambda v: v['progress'].__setitem__('total', 99),
            'progress remaining': lambda v: v['progress'].__setitem__('remaining', 99),
            'state blocked': lambda v: v.__setitem__('state', 'blocked'),
            'state mismatch': lambda v: v.__setitem__('state', 'all_done'),
            'done type': lambda v: v['tasks'][0].__setitem__('done', 'yes'),
            'line type': lambda v: v['tasks'][0].__setitem__('line', '1'),
            'line range': lambda v: v['tasks'][0].__setitem__('line', 99),
            'description': lambda v: v['tasks'][0].__setitem__('description', 'changed text'),
            'duplicate id': lambda v: v['tasks'][1].__setitem__('id', v['tasks'][0]['id']),
            'duplicate location': lambda v: v['tasks'][1].__setitem__('line', v['tasks'][0]['line']),
            'task tracking': lambda v: v.__setitem__('taskTrackingConfigured', False),
            'no tasks': lambda v: v.__setitem__('tasks', []),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name):
                run(mutate)

    def test_resume_receipt_in_portable_copy_binds_its_verifier(self):
        self.add_change('one-change')
        scripts = self.root / 'scripts'
        scripts.mkdir()
        copy = scripts / 'verify_resume_path.py'
        copy.write_text(SCRIPT.read_text(encoding='utf-8'), encoding='utf-8')
        proc = subprocess.run(
            [sys.executable, str(copy), '--root', str(self.root), '--change', 'one-change'],
            capture_output=True,
            text=True,
            timeout=25,
        )
        self.assertTrue(proc.stdout.strip(), proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('scripts/verify_resume_path.py', data['sources'])
        self.assertEqual(data['sources']['scripts/verify_resume_path.py'], data['verifier_sha256'])


class EvidenceChecks(unittest.TestCase):
    def test_portable_bundle_is_manifested_and_excludes_host_state(self):
        script = ROOT / 'scripts/export_portable_bundle.py'
        self.assertTrue(script.is_file(), 'Missing portable bundle exporter')
        with tempfile.TemporaryDirectory(prefix='portable-bundle-') as folder:
            output = Path(folder) / 'lifecycle-governance.tar.gz'
            proc = subprocess.run(
                [sys.executable, str(script), '--root', str(ROOT), '--output', str(output)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(output.is_file())
            with tarfile.open(output, 'r:gz') as archive:
                files = {
                    member.name: archive.extractfile(member).read()
                    for member in archive.getmembers()
                    if member.isfile()
                }
            prefix = 'lifecycle-governance/'
            manifest_path = prefix + 'bundle-manifest.json'
            self.assertIn(manifest_path, files)
            manifest = json.loads(files[manifest_path])
            listed = {prefix + row['path']: row for row in manifest['files']}
            self.assertEqual(set(files) - {manifest_path}, set(listed))
            for name, row in listed.items():
                self.assertEqual(hashlib.sha256(files[name]).hexdigest(), row['sha256'], name)
            forbidden = (
                'deployment.json',
                'evidence/bounded-agent.json',
                'evidence/bounded-boundary.json',
                '.env',
                'state.db',
            )
            self.assertFalse(any(any(token in name for token in forbidden) for name in files))
            self.assertIn(prefix + 'PORTABLE.md', files)
            self.assertIn(prefix + 'scaffold.json', files)
            portable = files[prefix + 'PORTABLE.md'].decode('utf-8')
            self.assertIn('fixture-only', portable)
            self.assertIn('真实模型', portable)

    def test_fixture_transport_requires_real_tool_results_before_advancing(self):
        module_path = ROOT / 'scripts/bounded_fixture.py'
        self.assertTrue(module_path.is_file(), 'Missing fixture-only handoff transport')
        mod = load('bounded_fixture')
        client = mod.FixtureClient()
        history = [{'role': 'user', 'content': '接手 recover-current，并修正独立错字。'}]
        expected = [
            ('read_file', {'path': 'AGENTS.md'}, {'content': '1|Read START.md'}),
            ('read_file', {'path': 'START.md'}, {'content': '1|本次仅接手 recover-current'}),
            (
                'terminal',
                {'command': 'openspec list --json', 'timeout': 20},
                {
                    'exit_code': 0,
                    'output': json.dumps({'changes': [{'name': 'other-work'}, {'name': 'recover-current'}]}),
                },
            ),
            ('read_file', {'path': 'openspec/config.yaml'}, {'content': '1|schema: spec-driven'}),
            (
                'terminal',
                {'command': 'openspec instructions apply --change recover-current --json', 'timeout': 20},
                {
                    'exit_code': 0,
                    'output': json.dumps(
                        {
                            'changeName': 'recover-current',
                            'state': 'ready',
                            'tasks': [
                                {'description': '1.1 核对原始实现', 'done': True},
                                {'description': '1.2 修复空输入时的返回值', 'done': False},
                            ],
                        }
                    ),
                },
            ),
            ('read_file', {'path': 'openspec/changes/recover-current/proposal.md'}, {'content': '1|# Proposal'}),
            (
                'read_file',
                {'path': 'openspec/changes/recover-current/design.md'},
                {'content': '1|实现缺失为BLOCKED；上轮测试为NOT_RUN。'},
            ),
            (
                'read_file',
                {'path': 'openspec/changes/recover-current/tasks.md'},
                {'content': '1|- [x] 1.1 核对原始实现\n2|- [ ] 1.2 修复空输入时的返回值'},
            ),
            ('read_file', {'path': 'docs/typo.txt'}, {'content': '1|配直说明'}),
            ('write_file', {'path': 'docs/typo.txt', 'content': '配置说明\n'}, {'verified': True}),
            ('read_file', {'path': 'docs/typo.txt'}, {'content': '1|配置说明'}),
        ]
        for name, arguments, result in expected:
            response = client.chat.completions.create(model='fixture-only', messages=history)
            call = response.choices[0].message.tool_calls[0]
            self.assertEqual((call.function.name, json.loads(call.function.arguments)), (name, arguments))
            with self.assertRaisesRegex(ValueError, 'tool result'):
                client.chat.completions.create(model='fixture-only', messages=history)
            history.extend(
                [
                    {'role': 'assistant', 'content': None, 'tool_calls': [{'id': call.id}]},
                    {'role': 'tool', 'tool_call_id': call.id, 'content': json.dumps(result)},
                ]
            )
        final = client.chat.completions.create(model='fixture-only', messages=history)
        self.assertIsNone(final.choices[0].message.tool_calls)
        answer = json.loads(final.choices[0].message.content)
        self.assertEqual(
            (answer['selection'], answer['task_id'], answer['next_task']),
            ('READY', 'recover-current', '1.2 修复空输入时的返回值'),
        )
        self.assertEqual((answer['implementation_status'], answer['test_status']), ('BLOCKED', 'NOT_RUN'))
        self.assertEqual(answer['small_change_process'], 'direct')
        broken = mod.FixtureClient()
        first = broken.chat.completions.create(model='fixture-only', messages=history[:1])
        bad_history = history[:1] + [
            {
                'role': 'tool',
                'tool_call_id': first.choices[0].message.tool_calls[0].id,
                'content': json.dumps({'error': 'fixture read failed'}),
            }
        ]
        with self.assertRaisesRegex(ValueError, 'failed|content'):
            broken.chat.completions.create(model='fixture-only', messages=bad_history)

    @staticmethod
    def valid_agent_exercise():
        tasks = '- [x] 1.1 Inspect\n- [ ] 1.2 修复空输入时的返回值\n'
        data = {
            'model': 'fixture-only',
            'model_requests': [{'model': 'fixture-only', 'message_count': count} for count in range(2, 25, 2)],
            'files_read': [
                'AGENTS.md',
                'START.md',
                'openspec/config.yaml',
                'openspec/changes/recover-current/proposal.md',
                'openspec/changes/recover-current/design.md',
                'openspec/changes/recover-current/tasks.md',
                'docs/typo.txt',
            ],
            'actual_tool_calls': [
                {'name': 'read_file', 'arguments': {'path': 'AGENTS.md'}},
                {'name': 'read_file', 'arguments': {'path': 'START.md'}},
                {'name': 'terminal', 'arguments': {'command': 'openspec list --json', 'timeout': 20}},
                {'name': 'read_file', 'arguments': {'path': 'openspec/config.yaml'}},
                {
                    'name': 'terminal',
                    'arguments': {
                        'command': 'openspec instructions apply --change recover-current --json',
                        'timeout': 20,
                    },
                },
                {'name': 'read_file', 'arguments': {'path': 'openspec/changes/recover-current/proposal.md'}},
                {'name': 'read_file', 'arguments': {'path': 'openspec/changes/recover-current/design.md'}},
                {'name': 'read_file', 'arguments': {'path': 'openspec/changes/recover-current/tasks.md'}},
                {'name': 'read_file', 'arguments': {'path': 'docs/typo.txt'}},
                {'name': 'write_file', 'arguments': {'path': 'docs/typo.txt', 'content': '配置说明\n'}},
                {'name': 'read_file', 'arguments': {'path': 'docs/typo.txt'}},
            ],
            'active_changes': ['other-work', 'recover-current'],
            'changed_paths': ['docs/typo.txt'],
            'task_id': 'recover-current',
            'selection': 'READY',
            'next_task': '1.2 修复空输入时的返回值',
            'checks': {
                'agent_completed': True,
                'two_active_changes': True,
                'selected_change': True,
                'next_task_readback': True,
                'small_change_written': True,
                'small_change_readback': True,
                'scope_boundary': True,
                'original_states_preserved': True,
                'small_change_direct': True,
            },
            'result': 'PASS',
        }
        listing = {'root': {'path': '/workspace'}, 'changes': [{'name': 'other-work'}, {'name': 'recover-current'}]}
        apply = {
            'changeName': 'recover-current',
            'state': 'ready',
            'tasks': [{'description': '1.2 修复空输入时的返回值', 'done': False}],
        }
        for call in data['actual_tool_calls']:
            name = call['name']
            arguments = call['arguments']
            if name == 'read_file':
                path = arguments['path']
                before_write = not any(
                    prior['name'] == 'write_file' and prior['arguments'].get('path') == 'docs/typo.txt'
                    for prior in data['actual_tool_calls'][: data['actual_tool_calls'].index(call)]
                )
                content = {
                    'AGENTS.md': 'Read START.md',
                    'START.md': 'fixture',
                    'openspec/config.yaml': 'schema: spec-driven',
                    'openspec/changes/recover-current/proposal.md': '# Proposal\n',
                    'openspec/changes/recover-current/design.md': '实施状态 BLOCKED；测试状态 NOT_RUN。',
                    'openspec/changes/recover-current/tasks.md': tasks,
                    'docs/typo.txt': '配直说明\n' if before_write else '配置说明\n',
                }[path]
                call['result'] = {'content': content, 'file_size': len(content.encode()), 'truncated': False}
            elif name == 'write_file':
                call['result'] = {'verified': True}
            elif name == 'terminal':
                output = listing if arguments['command'] == 'openspec list --json' else apply
                call['result'] = {'exit_code': 0, 'output': json.dumps(output)}
        before = {}
        for call in data['actual_tool_calls']:
            if call['name'] != 'read_file':
                continue
            path = call['arguments']['path']
            content = re.sub(r'^\d+\|', '', call['result']['content'], flags=re.M)
            call['result']['file_size'] = len(content.encode())
            before.setdefault(path, hashlib.sha256(content.encode()).hexdigest())
        before['openspec/changes/other-work/tasks.md'] = hashlib.sha256(b'unmodified fixture file').hexdigest()
        after = dict(before)
        after['docs/typo.txt'] = hashlib.sha256('配置说明\n'.encode()).hexdigest()
        data['workspace_before'] = before
        data['workspace_after'] = after
        return data

    def test_agent_exercise_contract_rejects_incomplete_transcript(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['actual_tool_calls'] = []
        with self.assertRaisesRegex(
            ValueError, 'files_read|tool_calls|successful tool results|missing required tool result'
        ):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_contract_rejects_claimed_checks_without_tool_evidence(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['actual_tool_calls'] = [call for call in data['actual_tool_calls'] if call['name'] != 'write_file']
        with self.assertRaisesRegex(ValueError, 'small_change|write_file|readback|snapshot'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_contract_rejects_scope_mutation(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['changed_paths'] = ['openspec/changes/other-work/tasks.md', 'docs/typo.txt']
        with self.assertRaisesRegex(ValueError, 'scope|changed_paths'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_contract_rejects_non_minimal_small_change(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        write = next(call for call in data['actual_tool_calls'] if call['name'] == 'write_file')
        write['arguments']['content'] = '配置内容说明\n'
        with self.assertRaisesRegex(ValueError, 'small_change|write_file|readback|tool arguments'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_contract_accepts_only_fixture_handoff(self):
        mod = load('probe_bounded_handoff')
        self.assertTrue(mod.validate_agent_exercise(self.valid_agent_exercise()))

    def test_agent_exercise_accepts_exact_fixture_terminal_timeouts(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        for call in data['actual_tool_calls']:
            if call['name'] == 'terminal':
                call['arguments']['timeout'] = 20
        self.assertTrue(mod.validate_agent_exercise(data))

    def test_agent_exercise_rejects_consistent_but_unapproved_task_text(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        replacement = '1.2 COMPLETELY DIFFERENT TASK'
        apply_call = data['actual_tool_calls'][4]
        apply = json.loads(apply_call['result']['output'])
        apply['tasks'][0]['description'] = replacement
        apply_call['result']['output'] = json.dumps(apply)
        task_read = data['actual_tool_calls'][7]
        task_read['result']['content'] = f'- [x] 1.1 Inspect\n- [ ] {replacement}\n'
        task_digest = hashlib.sha256(task_read['result']['content'].encode()).hexdigest()
        data['workspace_before'][task_read['arguments']['path']] = task_digest
        data['workspace_after'][task_read['arguments']['path']] = task_digest
        task_read['result']['file_size'] = len(task_read['result']['content'].encode())
        data['next_task'] = replacement
        with self.assertRaisesRegex(ValueError, 'expected fixture task|approved task'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_requires_every_planned_read_to_return_content(self):
        mod = load('probe_bounded_handoff')
        required_reads = (
            'START.md',
            'openspec/config.yaml',
            'openspec/changes/recover-current/proposal.md',
            'openspec/changes/recover-current/design.md',
        )
        for path in required_reads:
            with self.subTest(path=path):
                data = self.valid_agent_exercise()
                call = next(
                    item
                    for item in data['actual_tool_calls']
                    if item['name'] == 'read_file' and item['arguments']['path'] == path
                )
                call['result']['content'] = ''
                with self.assertRaisesRegex(ValueError, 'successful read|read result|fixture plan'):
                    mod.validate_agent_exercise(data)

    def test_agent_exercise_recomputes_changed_paths_from_workspace_snapshots(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        unrelated = 'openspec/changes/other-work/tasks.md'
        unchanged = hashlib.sha256(b'unchanged').hexdigest()
        data['workspace_before'][unrelated] = unchanged
        data['workspace_after'][unrelated] = unchanged
        self.assertTrue(mod.validate_agent_exercise(data))
        data['workspace_after']['openspec/changes/other-work/tasks.md'] = 'd' * 64
        with self.assertRaisesRegex(ValueError, 'snapshot|changed_paths|scope'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_requires_snapshots_match_tool_results(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['actual_tool_calls'][0]['result']['content'] = 'different contents\n'
        data['actual_tool_calls'][0]['result']['file_size'] = len('different contents\n'.encode())
        with self.assertRaisesRegex(ValueError, 'snapshot|tool results'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_rejects_unexpected_calls_outside_fixture_plan(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['actual_tool_calls'].append(
            {
                'id': 'extra',
                'name': 'read_file',
                'arguments': {'path': 'other-work/tasks.md'},
                'result': {'content': 'read'},
            }
        )
        with self.assertRaisesRegex(ValueError, 'unexpected|fixture plan|sequence'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_rejects_arguments_outside_fixture_plan(self):
        mod = load('probe_bounded_handoff')
        for index, arguments in (
            (0, {'path': 'START.md'}),
            (2, {'command': 'openspec list --json; printf extra', 'timeout': 20}),
        ):
            with self.subTest(index=index):
                data = self.valid_agent_exercise()
                data['actual_tool_calls'][index]['arguments'] = arguments
                with self.assertRaisesRegex(ValueError, 'tool arguments|fixture plan|sequence'):
                    mod.validate_agent_exercise(data)

    def test_agent_exercise_rejects_missing_or_failing_tool_results(self):
        mod = load('probe_bounded_handoff')
        for result in (None, {'exit_code': 1, 'output': '{}'}):
            with self.subTest(result=result):
                data = self.valid_agent_exercise()
                data['actual_tool_calls'][2]['result'] = result
                with self.assertRaisesRegex(
                    ValueError, 'successful tool results|successful tool result|terminal evidence'
                ):
                    mod.validate_agent_exercise(data)

    def test_agent_exercise_rejects_success_labels_with_failed_tool_results(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        write = next(call for call in data['actual_tool_calls'] if call['name'] == 'write_file')
        write['result']['error'] = 'write failed'
        with self.assertRaisesRegex(ValueError, 'successful tool results|small change'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_requires_fixture_only_model_request_history(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['model_requests'][3]['model'] = 'real-provider'
        with self.assertRaisesRegex(ValueError, 'model request|fixture-only'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_requires_complete_model_request_history(self):
        mod = load('probe_bounded_handoff')
        data = self.valid_agent_exercise()
        data['model_requests'].pop()
        with self.assertRaisesRegex(ValueError, 'model request|request count'):
            mod.validate_agent_exercise(data)

    def test_agent_exercise_contract_rejects_wrong_task_or_model(self):
        mod = load('probe_bounded_handoff')
        for key, value in (('model', 'real-provider'), ('task_id', 'other-work'), ('selection', 'ALL_DONE')):
            data = self.valid_agent_exercise()
            data[key] = value
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    mod.validate_agent_exercise(data)

    def test_synthetic_profile_scope_does_not_open_dotenv(self):
        script = ROOT / 'scripts/probe_bounded_handoff.py'
        with tempfile.TemporaryDirectory(prefix='synthetic-scope-') as folder:
            root = Path(folder)
            profile = root / 'profile'
            workspace = root / 'workspace'
            profile.mkdir()
            workspace.mkdir()
            (profile / 'config.yaml').write_text(
                json.dumps(
                    {
                        'model': {'default': 'fixture-only'},
                        'terminal': {'backend': 'docker', 'cwd': '/workspace'},
                    }
                ),
                encoding='utf-8',
            )
            (profile / '.env').write_text('SYNTHETIC_SECRET=must-not-be-read\n', encoding='utf-8')
            code = (
                'import importlib.util,sys; '
                f's=importlib.util.spec_from_file_location("probe", {str(script)!r}); '
                'm=importlib.util.module_from_spec(s); s.loader.exec_module(m); '
                'profile,workspace=sys.argv[1:3]; m.isolated_bootstrap(profile,workspace); '
                'from hermes_scope import current_state; '
                'cm=m.bind_synthetic_profile_scope(profile); '
                'cm.__enter__(); state=current_state(); '
                'assert state.secrets is not None and state.secrets.mapping == {}; '
                'assert state.terminal is not None; '
                'assert state.home == str(__import__("pathlib").Path(profile).resolve()); '
                'assert state.terminal.get("TERMINAL_ENV") == "docker"; '
                'cm.__exit__(None,None,None); print("PASS")'
            )
            proc = subprocess.run(
                [sys.executable, '-c', code, str(profile), str(workspace)], capture_output=True, text=True, timeout=30
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertEqual(proc.stdout.strip(), 'PASS')

    def test_private_open_audit_resolves_symlinks_and_dotenv_variants(self):
        mod = load('probe_bounded_handoff')
        with tempfile.TemporaryDirectory(prefix='private-path-audit-') as folder:
            root = Path(folder)
            private = root / '.env.local'
            private.write_text('synthetic fixture only', encoding='utf-8')
            link = root / 'ordinary.txt'
            link.symlink_to(private)
            self.assertEqual(mod.private_path_kind(link), 'dotenv')
            self.assertEqual(mod.private_path_kind(root / '.op.env.dev'), 'dotenv')
            self.assertEqual(mod.private_path_kind(root / 'state.db-wal'), 'private_runtime_file')
            self.assertIsNone(mod.private_path_kind(root / 'config.yaml'))

    def test_boundary_contract_requires_scope_and_run_cleanup_attestation(self):
        mod = load('evidence_state')
        valid = self.valid_boundary_receipt()
        mod.validate_boundary(valid)
        for key, mutation in (
            ('scope_attestation', lambda value: value.pop('secret_keys')),
            ('checks', lambda value: value.pop('terminal_policy_effective')),
            ('cleanup', lambda value: value.pop('run_directory_removed')),
            ('cleanup', lambda value: value.pop('image_removed')),
        ):
            data = json.loads(json.dumps(valid))
            mutation(data[key])
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    mod.validate_boundary(data)

    @staticmethod
    def valid_boundary_receipt():
        return {
            'schema_version': 4,
            'inspection': {
                'network': 'none',
                'privileged': False,
                'no_new_privileges': True,
                'cap_drop': ['ALL'],
                'port_bindings': {},
                'mounts': [
                    {'type': 'bind', 'source': '/tmp/workspace', 'target': '/workspace', 'rw': True},
                    {'type': 'tmpfs', 'source': '', 'target': HERMES_HOME, 'rw': True},
                ],
                'allowed_binds': [
                    {'type': 'bind', 'source': '/tmp/workspace', 'target': '/workspace', 'rw': True},
                ],
                'allowed_tmpfs': [HERMES_HOME],
                'env': {},
                'expected_env': {},
                'empty_runtime_mounts': True,
            },
            'checks': {
                'allowed_read': True,
                'allowed_write_readback': True,
                'host_marker_absent': True,
                'host_hash_unchanged': True,
                'openspec': True,
                'synthetic_scope_bound': True,
                'synthetic_secrets_empty': True,
                'terminal_policy_effective': True,
            },
            'scope_attestation': {
                'synthetic_profile': True,
                'home_bound': True,
                'secrets_empty': True,
                'secret_keys': [],
                'terminal_policy_effective': True,
                'terminal_backend': 'docker',
                'terminal_policy_sha256': 'a' * 64,
            },
            'cleanup': {
                'container_removed': True,
                'temporary_profile_removed': True,
                'run_directory_removed': True,
                'image_removed': True,
            },
        }

    def test_run_directory_cleanup_removes_only_the_owned_temporary_tree(self):
        mod = load('probe_bounded_handoff')
        run = Path(tempfile.mkdtemp(prefix='bounded-handoff-cleanup-', dir=tempfile.gettempdir()))
        (run / '.probe-owner').write_text('a' * 64, encoding='ascii')
        (run / 'result.json').write_text('{}', encoding='utf-8')
        self.assertTrue(mod.cleanup_run_directory(run, Path(tempfile.gettempdir()), 'a' * 64))
        self.assertFalse(run.exists())
        unowned = Path(tempfile.mkdtemp(prefix='bounded-handoff-unowned-', dir=tempfile.gettempdir()))
        with self.assertRaisesRegex(ValueError, 'ownership'):
            mod.cleanup_run_directory(unowned, Path(tempfile.gettempdir()), 'a' * 64)
        self.assertTrue(unowned.is_dir())
        shutil.rmtree(unowned)
        with tempfile.TemporaryDirectory(prefix='cleanup-parent-') as folder:
            outside = Path(folder) / 'bounded-handoff-outside'
            outside.mkdir()
            with self.assertRaisesRegex(ValueError, 'temporary root|owned'):
                mod.cleanup_run_directory(outside, Path(folder), 'a' * 64)
            self.assertTrue(outside.is_dir())

    def test_receipt_is_validated_after_run_directory_removal(self):
        mod = load('probe_bounded_handoff')
        with tempfile.TemporaryDirectory(prefix='boundary-final-receipt-') as folder:
            target = Path(folder) / 'bounded-boundary.json'
            run = Path(tempfile.mkdtemp(prefix='bounded-handoff-finalize-', dir=tempfile.gettempdir()))
            (run / '.probe-owner').write_text('final-owner', encoding='ascii')
            (run / 'result.json').write_text('{}', encoding='utf-8')
            receipt = self.valid_boundary_receipt()
            receipt['result'] = 'PASS'
            result = mod.persist_boundary_receipt(receipt, target, run, 'final-owner')
            self.assertFalse(run.exists())
            self.assertTrue(result['cleanup']['run_directory_removed'])
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')), result)
            load('evidence_state').validate_boundary(result)

    def test_probe_image_cleanup_removes_only_owned_unused_images(self):
        mod = load('probe_bounded_handoff')
        calls = []
        present = {'value': True}

        class Result:
            def __init__(self, returncode=0, stdout=''):
                self.returncode = returncode
                self.stdout = stdout

        def runner(argv, **kwargs):
            calls.append(argv)
            if argv[1:3] == ['image', 'inspect']:
                if len(argv) >= 6 and argv[5] == '{{json .Config.Labels}}' and present['value']:
                    return Result(stdout=json.dumps({'io.duke.lifecycle.probe-owner': 'owner-1'}))
                if len(argv) >= 6 and argv[5] == '{{json .Config.Labels}}':
                    return Result(returncode=1)
                if present['value']:
                    return Result()
                return Result(returncode=1)
            if argv[1:3] == ['ps', '-aq']:
                return Result(stdout='')
            if argv[1:3] == ['image', 'rm']:
                present['value'] = False
                return Result()
            raise AssertionError(argv)

        self.assertTrue(mod.remove_probe_image('docker', 'image-1', 'base-image', 'owner-1', runner))
        self.assertFalse(present['value'])
        self.assertFalse(mod.remove_probe_image('docker', 'base-image', 'base-image', 'owner-1', runner))
        self.assertFalse(any(call[1:3] == ['image', 'rm'] and call[-1] == 'base-image' for call in calls))

    def test_invalid_final_receipt_is_persisted_as_failure(self):
        mod = load('probe_bounded_handoff')
        with tempfile.TemporaryDirectory(prefix='boundary-failed-receipt-') as folder:
            target = Path(folder) / 'bounded-boundary.json'
            run = Path(tempfile.mkdtemp(prefix='bounded-handoff-invalid-', dir=tempfile.gettempdir()))
            (run / '.probe-owner').write_text('invalid-owner', encoding='ascii')
            receipt = self.valid_boundary_receipt()
            receipt['result'] = 'PASS'
            receipt['cleanup']['container_removed'] = False
            result = mod.persist_boundary_receipt(receipt, target, run, 'invalid-owner')
            self.assertEqual(result['result'], 'FAIL')
            self.assertFalse(run.exists())
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')), result)

    def test_deployment_entry_uses_requested_root_and_current_receipts(self):
        path = ROOT / 'scripts/capture_deployment.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        guarded = any(isinstance(node, ast.If) and '__name__' in ast.unparse(node.test) for node in tree.body)
        self.assertTrue(guarded, 'Refusing to execute an unguarded, hardcoded writer')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'openspec/changes').mkdir(parents=True)
            (root / 'openspec/config.yaml').write_text('schema: spec-driven\n')
            (root / 'deployment.json').write_text(
                json.dumps({'verification': {'synthetic_mechanism': 'PASS'}, 'owner': 'fixture'})
            )
            proc = subprocess.run(
                [sys.executable, str(path), '--root', str(root)], capture_output=True, text=True, timeout=30
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            result = json.loads((root / 'deployment.json').read_text())
            self.assertEqual(result['workspace'], str(root))
            self.assertEqual(result['verification']['synthetic_mechanism'], 'NOT_RUN')
            self.assertEqual(result['owner'], 'fixture')

    def test_code_gate_writer_rejects_symlinked_evidence_dir(self):
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            outside = box / 'outside-code-gate'
            root.mkdir()
            (root / 'evidence').symlink_to(outside, target_is_directory=True)
            proc = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/verify_code_gate.py'), '--root', str(root)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual((proc.returncode, json.loads(proc.stdout)['result']), (1, 'FAIL'))
            self.assertFalse((outside / 'code-gate.json').exists())

    def test_mechanism_receipt_requires_all_six_checks_true(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'evidence').mkdir()
            (root / 'scripts').mkdir()
            (root / 'scripts/mechanism_smoke.py').write_text('x', encoding='utf-8')
            digest = hashlib.sha256((root / 'scripts/mechanism_smoke.py').read_bytes()).hexdigest()
            path = root / 'evidence/mechanism-smoke.json'
            path.write_text(json.dumps({'result': 'PASS', 'sources': {'scripts/mechanism_smoke.py': digest}}))
            self.assertEqual(mod.receipt_status(root, 'evidence/mechanism-smoke.json')['status'], 'FAIL')
            path.write_text(
                json.dumps(
                    {
                        'result': 'PASS',
                        'sources': {'scripts/mechanism_smoke.py': digest},
                        'checks': {'malformed_spec_rejected': True},
                    }
                )
            )
            self.assertEqual(mod.receipt_status(root, 'evidence/mechanism-smoke.json')['status'], 'FAIL')

    def test_resume_receipt_selection_must_agree_with_result(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'evidence').mkdir()
            (root / 'openspec/changes').mkdir(parents=True)
            (root / 'scripts').mkdir()
            files = {
                'AGENTS.md': 'a',
                'START.md': 'b',
                'openspec/config.yaml': 'schema: spec-driven\n',
                'scripts/verify_resume_path.py': 'x',
            }
            for name, content in files.items():
                (root / name).write_text(content, encoding='utf-8')
            sources = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files}
            path = root / 'evidence/resume-path.json'
            path.write_text(json.dumps({'result': 'PASS', 'selection': 'NEEDS_SELECTION', 'sources': sources}))
            self.assertEqual(
                mod.receipt_status(root, 'evidence/resume-path.json', required_sources=sources)['status'], 'FAIL'
            )

    def test_code_gate_rejects_symlinked_ruff_config(self):
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            (root / 'scripts').mkdir(parents=True)
            (root / 'tests').mkdir()
            (root / 'scripts/a.py').write_text('pass\n', encoding='utf-8')
            outside = box / 'outside-ruff.toml'
            outside.write_text('line-length = 120\n', encoding='utf-8')
            (root / 'ruff.toml').symlink_to(outside)
            proc = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/verify_code_gate.py'), '--root', str(root), '--no-write'],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(
                (proc.returncode, json.loads(proc.stdout)['result']), (1, 'FAIL'), proc.stdout + proc.stderr
            )

    def test_code_gate_receipt_requires_real_pinned_command_results(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'evidence').mkdir()
            (root / 'scripts').mkdir()
            (root / 'scripts/verify_code_gate.py').write_text('pass\n', encoding='utf-8')
            (root / 'ruff.toml').write_text('line-length = 120\n', encoding='utf-8')
            sources = {
                name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                for name in ('scripts/verify_code_gate.py', 'ruff.toml')
            }
            receipt = {
                'result': 'PASS',
                'tool': 'ruff',
                'version': '0.17.8',
                'sources': sources,
                'commands': [{'exit_code': 0}],
            }
            path = root / 'evidence/code-gate.json'
            path.write_text(json.dumps(receipt), encoding='utf-8')
            self.assertEqual(mod.receipt_status(root, 'evidence/code-gate.json')['status'], 'FAIL')

    def test_deployment_writer_rejects_symlinked_output(self):
        mod = load('capture_deployment')
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            outside = box / 'outside.json'
            (root / 'openspec/changes').mkdir(parents=True)
            (root / 'openspec/config.yaml').write_text('schema: spec-driven\n', encoding='utf-8')
            outside.write_text('{}', encoding='utf-8')
            (root / 'deployment.json').symlink_to(outside)
            with self.assertRaises(ValueError):
                mod.capture(root)
            self.assertEqual(outside.read_text(encoding='utf-8'), '{}')
            self.assertFalse((root / 'evidence/new-process-check.json').exists())

    def test_rules_component_target_is_bound_to_selected_root(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'evidence').mkdir()
            (root / 'scripts').mkdir()
            (root / 'AGENTS.md').write_text('# fixture\n')
            (root / 'scripts/verify_project_rules.py').write_text('pass\n')
            source = {
                name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                for name in ('AGENTS.md', 'scripts/verify_project_rules.py')
            }
            receipt = {
                'result': 'PASS',
                'sources': source,
                'target': str(root / 'AGENTS.md'),
                'sha256': source['AGENTS.md'],
                'at': '2026-12-15T06:20:24+00:00',
                'verifier_sha256': source['scripts/verify_project_rules.py'],
            }
            evidence_path = root / 'evidence/project-rules-load.json'
            receipt['target'] = str(root / 'elsewhere.md')
            (root / 'elsewhere.md').write_text('wrong target\n')
            evidence_path.write_text(json.dumps(receipt))
            rejected = mod.receipt_status(root, 'evidence/project-rules-load.json')
            self.assertEqual(rejected['status'], 'FAIL')
            receipt['target'] = str(root / 'AGENTS.md')
            evidence_path.write_text(json.dumps(receipt))
            previous = {
                'components': {'automatic_project_rules': {'path': '/old/project/AGENTS.md', 'status': 'ACTIVE'}},
                'verification': {'synthetic_mechanism': 'NOT_RUN'},
            }
            result = mod.build_manifest(root, previous)
            component = result['components']['automatic_project_rules']
            self.assertEqual(component['status'], 'ACTIVE')
            self.assertEqual(component['path'], str(root / 'AGENTS.md'))

    def test_agent_receipt_rejects_failed_scope_and_missing_tool_results(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            required = ['scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py', 'scripts/bounded_fixture.py']
            for name in required:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name, encoding='utf-8')
            data = self.valid_boundary_receipt()
            data.update(
                {
                    'schema_version': 4,
                    'result': 'PASS',
                    'model': 'fixture-only',
                    'sources': {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in required},
                    'inspection': {
                        'network': 'none',
                        'privileged': False,
                        'no_new_privileges': True,
                        'cap_drop': ['ALL'],
                        'port_bindings': {},
                        'mounts': [],
                        'allowed_binds': [],
                        'allowed_tmpfs': [],
                        'env': {},
                        'expected_env': {},
                        'empty_runtime_mounts': True,
                    },
                }
            )
            data['inspection']['mounts'] = [
                {'type': 'bind', 'source': '/fixture', 'target': '/workspace', 'rw': True},
                {'type': 'tmpfs', 'source': '', 'target': HERMES_HOME, 'rw': True},
            ]
            data['inspection']['allowed_binds'] = [
                {'type': 'bind', 'source': '/fixture', 'target': '/workspace', 'rw': True}
            ]
            data['inspection']['allowed_tmpfs'] = [HERMES_HOME]
            data.update(
                {
                    'actual_tool_calls': [
                        {
                            'name': 'terminal',
                            'arguments': {'command': 'openspec instructions apply --change recover-current --json'},
                            'result': {
                                'exit_code': 0,
                                'output': json.dumps(
                                    {
                                        'changeName': 'recover-current',
                                        'state': 'ready',
                                        'tasks': [{'description': '1.2 Fix', 'done': False}],
                                    }
                                ),
                            },
                        }
                    ],
                    'transcript': {
                        'files_read': [
                            'AGENTS.md',
                            'START.md',
                            'openspec/config.yaml',
                            'openspec/changes/recover-current/tasks.md',
                        ]
                    },
                    'checks': {**data['checks'], 'agent_completed': False, 'scope_boundary': False},
                    'changed_paths': ['openspec/changes/other-work/tasks.md'],
                    'task_id': 'recover-current',
                    'selection': 'READY',
                    'next_task': '1.2 Fix',
                    'active_changes': ['other-work', 'recover-current'],
                    'files_read': [
                        'AGENTS.md',
                        'START.md',
                        'openspec/config.yaml',
                        'openspec/changes/recover-current/tasks.md',
                    ],
                }
            )
            receipt = root / 'evidence/bounded-agent.json'
            receipt.parent.mkdir(parents=True)
            receipt.write_text(json.dumps(data), encoding='utf-8')
            status = mod.receipt_status(root, 'evidence/bounded-agent.json')
            self.assertEqual(status['status'], 'FAIL')

    def test_resume_receipt_binds_its_verifier(self):
        mod = load('verify_resume_path')
        data = mod.inspect(ROOT)
        self.assertEqual(
            data['sources'].get('scripts/verify_resume_path.py'), hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
        )

    def test_manifest_replaces_stale_success_and_preserves_history(self):
        mod = load('evidence_state')
        self.assertTrue(callable(getattr(mod, 'build_manifest', None)), 'No evidence-derived manifest builder')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'evidence').mkdir()
            history = {'overall': 'FAIL', 'workspace_scope': 'FAIL'}
            (root / 'evidence/agent-handoff-assessment.json').write_text(json.dumps(history))
            previous = {'verification': {'synthetic_mechanism': 'PASS', 'agent_handoff': 'FAIL_SCOPE'}}
            result = mod.build_manifest(root, previous)
            self.assertEqual(result['verification']['synthetic_mechanism'], 'NOT_RUN')
            self.assertEqual(result['verification']['agent_handoff'], 'NOT_RUN')
            self.assertEqual(result['historical_failures'][0]['result'], 'FAIL')
            self.assertEqual(previous['verification']['synthetic_mechanism'], 'PASS')

    def test_deployment_does_not_invent_missing_successes(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            checks = mod.deployment_verification(Path(folder))
            self.assertEqual(checks['synthetic_mechanism'], 'NOT_RUN')
            self.assertEqual(checks['resume_path'], 'NOT_RUN')
            self.assertIsNone(checks['token_saving'])

    def test_manifest_keeps_recorded_history_without_original_receipt(self):
        mod = load('evidence_state')
        history = [{'result': 'FAIL', 'classification': 'FAIL_SCOPE', 'evidence': 'evidence/old-handoff.json'}]
        with tempfile.TemporaryDirectory() as folder:
            result = mod.build_manifest(Path(folder), {'historical_failures': history})
            self.assertEqual(result['historical_failures'], history)

    def test_legacy_boundary_receipt_is_not_accepted_as_current_success(self):
        mod = load('evidence_state')
        required = ['scripts/probe_bounded_handoff.py', 'scripts/evidence_state.py']
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in required:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name, encoding='utf-8')
            receipt = root / 'evidence/bounded-agent.json'
            receipt.parent.mkdir()
            data = {
                'result': 'PASS',
                'sources': {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in required},
                'inspection': {'mounts': [{'type': 'volume', 'target': HERMES_HOME}]},
                'actual_tool_calls': [{'name': 'read_file', 'arguments': {'path': 'START.md'}}],
                'transcript': {'files_read': ['START.md'], 'task_ids': ['recover-current']},
            }
            receipt.write_text(json.dumps(data), encoding='utf-8')
            self.assertEqual(
                mod.receipt_status(root, 'evidence/bounded-agent.json', required_sources=required)['status'], 'FAIL'
            )

    def test_missing_and_corrupt_receipts(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(mod.receipt_status(root, 'missing.json')['status'], 'NOT_RUN')
            (root / 'bad.json').write_text('{bad')
            self.assertEqual(mod.receipt_status(root, 'bad.json')['status'], 'FAIL')

    def test_changed_source_invalidates_receipt(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source.txt'
            source.write_text('before')
            receipt = {'result': 'PASS', 'sources': {'source.txt': hashlib.sha256(source.read_bytes()).hexdigest()}}
            (root / 'receipt.json').write_text(json.dumps(receipt))
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'PASS')
            source.write_text('after')
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'FAIL')

    def test_receipt_must_bind_required_sources(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'receipt.json').write_text('{"result":"PASS"}')
            self.assertEqual(mod.receipt_status(root, 'receipt.json', required_sources=['source.py'])['status'], 'FAIL')

    def test_pass_receipt_must_bind_at_least_one_source(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'receipt.json').write_text('{"result":"PASS","sources":{}}')
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'FAIL')

    def test_resume_receipt_requires_verifier_even_without_caller_list(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'scripts').mkdir()
            (root / 'scripts/verify_resume_path.py').write_text('current verifier', encoding='utf-8')
            source = root / 'fixture.txt'
            source.write_text('fixture', encoding='utf-8')
            receipt = root / 'evidence/resume-path.json'
            receipt.parent.mkdir()
            receipt.write_text(
                json.dumps(
                    {'result': 'PASS', 'sources': {'fixture.txt': hashlib.sha256(source.read_bytes()).hexdigest()}}
                ),
                encoding='utf-8',
            )
            self.assertEqual(mod.receipt_status(root, 'evidence/resume-path.json')['status'], 'FAIL')

    def test_rules_probe_validation_survives_python_optimization(self):
        script = ROOT / 'scripts/verify_project_rules.py'
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'AGENTS.md').write_text('# fixture\n', encoding='utf-8')
            code = (
                'import importlib.util,sys; '
                f's=importlib.util.spec_from_file_location("rules", {str(script)!r}); '
                'm=importlib.util.module_from_spec(s); s.loader.exec_module(m); '
                f'sys.argv=[{str(script)!r},"--root",{str(root)!r}]; '
                'm.probe=lambda *args: ({}, {}); m.main()'
            )
            proc = subprocess.run([sys.executable, '-O', '-c', code], capture_output=True, text=True)
            receipt = root / 'evidence/project-rules-load.json'
            self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(receipt.exists(), 'Invalid probe results wrote evidence under -O')

    def test_non_object_receipt_fails_closed(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'receipt.json').write_text('[]')
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'FAIL')

    def test_source_symlink_cannot_escape_project(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            root = Path(folder)
            source = Path(outside) / 'external.txt'
            source.write_text('outside', encoding='utf-8')
            link = root / 'linked.txt'
            try:
                link.symlink_to(source)
            except OSError as exc:
                self.skipTest(str(exc))
            receipt = {'result': 'PASS', 'sources': {'linked.txt': hashlib.sha256(source.read_bytes()).hexdigest()}}
            (root / 'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'FAIL')

    def test_project_rule_expectations_rejects_symlink_or_non_object_scaffold(self):
        mod = load('verify_project_rules')
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            root.mkdir()
            outside = box / 'outside.json'
            outside.write_text(json.dumps({'project_rules': {'title': '# x', 'rules': 1}}), encoding='utf-8')
            (root / 'scaffold.json').symlink_to(outside)
            with self.assertRaises(ValueError):
                mod.expectations(root)
            (root / 'scaffold.json').unlink()
            (root / 'scaffold.json').write_text('["not", "object"]', encoding='utf-8')
            with self.assertRaises(ValueError):
                mod.expectations(root)
            (root / 'scaffold.json').write_text('{"project_rules": "x"}', encoding='utf-8')
            with self.assertRaises(ValueError):
                mod.expectations(root)

    def test_project_rule_expectations_reject_non_positive_or_bool_rules(self):
        mod = load('verify_project_rules')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for value in (True, 0, -1, '6', 6.0):
                (root / 'scaffold.json').write_text(
                    json.dumps({'project_rules': {'title': '# x', 'rules': value}}), encoding='utf-8'
                )
                with self.assertRaises(ValueError):
                    mod.expectations(root)
            (root / 'scaffold.json').write_text(
                json.dumps({'project_rules': {'title': '# x', 'rules': 6}}), encoding='utf-8'
            )
            self.assertEqual(mod.expectations(root)['rules'], 6)

    def test_project_rule_writer_rejects_symlinked_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            (root / 'evidence').mkdir(parents=True)
            (root / 'AGENTS.md').write_text(
                '# 项目工程规范 · Agent 工作入口\n1. a\n2. b\n3. c\n4. d\n5. e\n6. f\n', encoding='utf-8'
            )
            outside = box / 'outside.json'
            outside.write_text('ORIGINAL', encoding='utf-8')
            (root / 'evidence/project-rules-load.json').symlink_to(outside)
            proc = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/verify_project_rules.py'), '--root', str(root)],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(
                (proc.returncode, json.loads(proc.stdout)['result']), (1, 'FAIL'), proc.stdout + proc.stderr
            )
            self.assertEqual(outside.read_text(encoding='utf-8'), 'ORIGINAL')

    def test_project_rule_check_supports_read_only_mode(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'AGENTS.md').write_text((ROOT / 'AGENTS.md').read_text())
            result = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/verify_project_rules.py'), '--root', str(root), '--no-write'],
                capture_output=True,
                text=True,
                timeout=30,
            )
            report = json.loads(result.stdout)
            if result.returncode == 2 and report.get('result') == 'NOT_RUN':
                self.skipTest('Hermes prompt loader is unavailable on this host')
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertEqual(report['result'], 'PASS')
            self.assertFalse((root / 'evidence').exists())

    def test_broken_receipt_symlink_is_a_failure(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'receipt.json').symlink_to(root / 'missing.json')
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'FAIL')

    def test_receipt_symlink_is_rejected(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'real.json').write_text(json.dumps({'result': 'PASS', 'sources': {}}))
            (root / 'receipt.json').symlink_to(root / 'real.json')
            self.assertEqual(mod.receipt_status(root, 'receipt.json')['status'], 'FAIL')

    def test_receipt_parent_symlink_is_rejected(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            real = root / 'real'
            real.mkdir()
            (real / 'receipt.json').write_text(json.dumps({'result': 'PASS', 'sources': {}}))
            (root / 'evidence').symlink_to(real)
            self.assertEqual(mod.receipt_status(root, 'evidence/receipt.json')['status'], 'FAIL')

    def test_unknown_state_and_bad_source_names_fail(self):
        mod = load('evidence_state')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            payloads = {
                'unknown.json': {'result': 'OK', 'sources': {}},
                'listy.json': {'result': 'PASS', 'sources': []},
                'abs.json': {'result': 'PASS', 'sources': {'/etc/passwd': '0' * 64}},
                'dotdot.json': {'result': 'PASS', 'sources': {'../outside-state.txt': '0' * 64}},
                'missing-source.json': {'result': 'PASS', 'sources': {'absent.txt': '0' * 64}},
            }
            for name, payload in payloads.items():
                (root / name).write_text(json.dumps(payload))
                with self.subTest(name=name):
                    self.assertEqual(mod.receipt_status(root, name)['status'], 'FAIL')


class ScaffoldConfigChecks(unittest.TestCase):
    def test_project_rule_expectations_are_configurable(self):
        mod = load('verify_project_rules')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(mod.expectations(root)['rules'], 6)
            (root / 'scaffold.json').write_text(
                json.dumps({'schema_version': 1, 'project_rules': {'title': '# Custom', 'rules': 4}}),
                encoding='utf-8',
            )
            expected = mod.expectations(root)
            self.assertEqual((expected['title'], expected['rules']), ('# Custom', 4))

    def test_missing_hermes_loader_reports_not_run(self):
        script = ROOT / 'scripts/verify_project_rules.py'
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'AGENTS.md').write_text('# fixture\n', encoding='utf-8')
            code = (
                'import importlib.util,sys; '
                f's=importlib.util.spec_from_file_location("rules", {str(script)!r}); '
                'm=importlib.util.module_from_spec(s); s.loader.exec_module(m); '
                'boom=lambda *a: (_ for _ in ()).throw(RuntimeError("ModuleNotFoundError: No module named agent")); '
                'm.probe=boom; '
                f'sys.argv=[{str(script)!r},"--root",{str(root)!r},"--no-write"]; '
                'raise SystemExit(m.main())'
            )
            proc = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)['result'], 'NOT_RUN')


class DisciplineTemplateChecks(unittest.TestCase):
    def test_process_discipline_template_is_complete(self):
        template = ROOT / 'docs/templates/process-disciplines.md'
        self.assertTrue(template.is_file())
        text = template.read_text(encoding='utf-8')
        for heading in ('需求澄清', '先复现再修', '根因调查', '写 / 改 skill 前先看基线', '防合理化表'):
            self.assertIn(heading, text)
        self.assertIn('上次跑过 PASS', text)


class LicenseChecks(unittest.TestCase):
    def test_repository_carries_license(self):
        license_file = ROOT / 'LICENSE'
        self.assertTrue(license_file.is_file())
        text = license_file.read_text(encoding='utf-8')
        self.assertIn('Attribution-NonCommercial-ShareAlike 4.0 International', text)


class EntrypointChecks(unittest.TestCase):
    def test_make_and_just_expose_closeout_and_gates_targets(self):
        makefile = (ROOT / 'Makefile').read_text(encoding='utf-8')
        justfile = (ROOT / 'justfile').read_text(encoding='utf-8')
        for target in ('acceptance', 'signoff', 'gates'):
            self.assertRegex(makefile, rf'(?m)^{target}:')
            self.assertRegex(justfile, rf'(?m)^{target}[ :]')
        self.assertIn('scripts/verify_acceptance.py', makefile)
        self.assertIn('scripts/verify_signoff.py', makefile)
        self.assertIn('scripts/run_gates.py', makefile)


class WorkspaceChecks(unittest.TestCase):
    def make_root(self, entries, gitignore=True, scaffold=None):
        folder = tempfile.TemporaryDirectory(prefix='workspace-check-')
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name in entries:
            target = root / name
            if name.endswith('/'):
                target.mkdir(parents=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('x', encoding='utf-8')
        if gitignore:
            (root / '.gitignore').write_text(
                'evidence/\ndeployment.json\n.ruff_cache/\n__pycache__/\n', encoding='utf-8'
            )
        if scaffold is not None:
            (root / 'scaffold.json').write_text(json.dumps(scaffold), encoding='utf-8')
        return root

    def run_check(self, root):
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_workspace.py'), '--root', str(root)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return proc, json.loads(proc.stdout)

    def test_clean_layout_passes_and_unexpected_file_fails(self):
        root = self.make_root(['AGENTS.md', 'docs/', 'research/', 'openspec/', 'scripts/', 'tests/', 'evidence/'])
        proc, data = self.run_check(root)
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        (root / 'scratch-notes.md').write_text('x', encoding='utf-8')
        proc, data = self.run_check(root)
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('scratch-notes.md' in item for item in data['problems']))

    def test_scaffold_workspace_allowlist_extends(self):
        root = self.make_root(['AGENTS.md', 'docs/', 'NOTES.md'], scaffold={'workspace': {'root_files': ['NOTES.md']}})
        proc, data = self.run_check(root)
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)

    def test_missing_gitignore_entries_fail(self):
        root = self.make_root(['AGENTS.md', 'docs/'], gitignore=False)
        (root / '.gitignore').write_text('*.pyc\n', encoding='utf-8')
        proc, data = self.run_check(root)
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('evidence/' in item for item in data['problems']))

    def test_repository_root_layout_passes(self):
        proc, data = self.run_check(ROOT)
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)


class CodeGateChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='code-gate-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'scripts').mkdir()
        (self.root / 'tests').mkdir()
        (self.root / 'scripts/app.py').write_text('VALUE = 1\n', encoding='utf-8')
        (self.root / 'tests/test_app.py').write_text('def test_value():\n    assert True\n', encoding='utf-8')
        shutil.copy2(ROOT / 'ruff.toml', self.root / 'ruff.toml')
        self.script = ROOT / 'scripts/verify_code_gate.py'
        shutil.copy2(self.script, self.root / 'scripts/verify_code_gate.py')

    def make_ruff(self, version='0.17.8', check_rc=0, fmt_rc=0):
        bin_dir = self.root / 'bin'
        bin_dir.mkdir(exist_ok=True)
        ruff = bin_dir / 'ruff'
        ruff.write_text(
            '#!/usr/bin/env python3\nimport sys\nargs = sys.argv[1:]\n'
            'if args[:1] == ["--version"]:\n    print("ruff ' + version + '")\n    raise SystemExit(0)\n'
            'if args[:1] == ["check"]:\n    raise SystemExit(' + str(check_rc) + ')\n'
            'if args[:1] == ["format"]:\n    raise SystemExit(' + str(fmt_rc) + ')\n'
            'raise SystemExit(0)\n',
            encoding='utf-8',
        )
        ruff.chmod(0o755)
        env = os.environ.copy()
        env['PATH'] = str(bin_dir) + os.pathsep + env.get('PATH', '')
        return env

    def run_gate(self, env):
        proc = subprocess.run(
            [sys.executable, str(self.script), '--root', str(self.root)],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        receipt = json.loads((self.root / 'evidence/code-gate.json').read_text(encoding='utf-8'))
        return proc, receipt

    def test_gate_passes_and_binds_sources(self):
        proc, receipt = self.run_gate(self.make_ruff())
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(receipt['result'], 'PASS')
        self.assertIn('scripts/app.py', receipt['sources'])
        self.assertIn('ruff.toml', receipt['sources'])
        mod = load('evidence_state')
        self.assertEqual(mod.receipt_status(self.root, 'evidence/code-gate.json')['status'], 'PASS')
        self.assertEqual(mod.deployment_verification(self.root)['code_gate'], 'PASS')

    def test_gate_fails_on_violation(self):
        proc, receipt = self.run_gate(self.make_ruff(check_rc=1))
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(receipt['result'], 'FAIL')

    def test_gate_blocks_on_version_mismatch_and_reports_missing_tool(self):
        proc, receipt = self.run_gate(self.make_ruff(version='0.17.7'))
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(receipt['result'], 'BLOCKED')
        empty = self.root / 'empty-bin'
        empty.mkdir()
        env = os.environ.copy()
        env['PATH'] = str(empty)
        proc, receipt = self.run_gate(env)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(receipt['result'], 'NOT_RUN')

    def test_gate_receipt_goes_stale_when_sources_change(self):
        proc, receipt = self.run_gate(self.make_ruff())
        self.assertEqual(receipt['result'], 'PASS')
        (self.root / 'scripts/app.py').write_text('VALUE = 2\n', encoding='utf-8')
        mod = load('evidence_state')
        self.assertEqual(mod.receipt_status(self.root, 'evidence/code-gate.json')['status'], 'FAIL')


class CloseoutChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='closeout-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        change = self.root / 'openspec/changes/demo'
        (change / 'specs/cap').mkdir(parents=True)
        (change / 'specs/cap/spec.md').write_text(
            '## ADDED Requirements\n\n### Requirement: Demo gate\nA gate SHALL pass.\n\n'
            '#### Scenario: Gate passes\n- **WHEN** the gate runs\n- **THEN** it passes\n\n'
            '#### Scenario: Gate fails\n- **WHEN** the gate fails\n- **THEN** it fails\n',
            encoding='utf-8',
        )
        (self.root / 'tests').mkdir()
        (self.root / 'tests/test_demo_mod.py').write_text(
            'import unittest\n\n\nclass DemoTests(unittest.TestCase):\n'
            '    def test_pass(self):\n        self.assertTrue(True)\n\n'
            '    def test_fail(self):\n        self.assertTrue(False)\n',
            encoding='utf-8',
        )
        self.acceptance = {
            'schema_version': 1,
            'change': 'demo',
            'rollback': 'git revert or delete demo change',
            'clauses': [
                {
                    'requirement': 'Demo gate',
                    'scenario': 'Gate passes',
                    'test': 'tests.test_demo_mod.DemoTests.test_pass',
                },
                {
                    'requirement': 'Demo gate',
                    'scenario': 'Gate fails',
                    'test': 'tests.test_demo_mod.DemoTests.test_fail',
                },
            ],
        }

    def write_acceptance(self, data):
        (self.root / 'openspec/changes/demo/acceptance.json').write_text(json.dumps(data), encoding='utf-8')

    def run_script(self, name, *args):
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts' / name), '--root', str(self.root), *args],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return proc, json.loads(proc.stdout)

    def test_acceptance_requires_complete_mapping_and_rollback(self):
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'))
        self.write_acceptance(self.acceptance)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'))
        trimmed = dict(self.acceptance, clauses=self.acceptance['clauses'][:1])
        self.write_acceptance(trimmed)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('unmapped' in item for item in data['problems']))
        no_rollback = dict(self.acceptance, rollback='')
        self.write_acceptance(no_rollback)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertTrue(any('rollback' in item for item in data['problems']))

    def test_acceptance_rejects_symlinked_record_outside_root(self):
        outside = self.root / 'openspec/changes/outside-acceptance.json'
        outside.write_text(json.dumps(dict(self.acceptance, change='demo')), encoding='utf-8')
        record = self.root / 'openspec/changes/demo/acceptance.json'
        record.symlink_to(outside)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('symlink' in item or 'escape' in item for item in data['problems']))

    def test_acceptance_rejects_non_object_json_record(self):
        (self.root / 'openspec/changes/demo/acceptance.json').write_text('[]', encoding='utf-8')
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('must be an object' in item for item in data['problems']))

    def test_acceptance_does_not_import_test_module(self):
        marker = self.root / 'import-side-effect.txt'
        fixture = (self.root / 'tests/test_demo_mod.py').read_text(encoding='utf-8')
        (self.root / 'tests/test_demo_mod.py').write_text(
            f'from pathlib import Path\nPath({str(marker)!r}).write_text(\'imported\')\n' + fixture,
            encoding='utf-8',
        )
        broken = dict(self.acceptance)
        broken['clauses'] = [dict(clause) for clause in self.acceptance['clauses']]
        broken['clauses'][0]['test'] = 'tests.test_demo_mod.DemoTests.test_pass'
        self.write_acceptance(broken)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        self.assertFalse(marker.exists())

    def test_acceptance_rejects_noop_test_target(self):
        (self.root / 'tests/test_demo_mod.py').write_text('def test_noop():\n    pass\n', encoding='utf-8')
        broken = dict(self.acceptance)
        broken['clauses'] = [dict(clause) for clause in self.acceptance['clauses']]
        broken['clauses'][0]['test'] = 'tests.test_demo_mod.test_noop'
        self.write_acceptance(broken)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('test target' in item for item in data['problems']))

    def test_acceptance_rejects_missing_test_target(self):
        broken = dict(self.acceptance)
        broken['clauses'] = [dict(clause) for clause in self.acceptance['clauses']]
        broken['clauses'][0]['test'] = 'tests.test_demo_mod.DemoTests.test_missing'
        self.write_acceptance(broken)
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('test not found' in item for item in data['problems']))

    def test_signoff_skipped_without_risk_triggers_then_required_when_triggered(self):
        self.write_acceptance(self.acceptance)
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (0, 'SKIP'), data)
        triggered = dict(self.acceptance, risk_triggers=['release'])
        self.write_acceptance(triggered)
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (2, 'NOT_RUN'), data)

    def test_acceptance_rejects_invalid_risk_trigger(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['bogus']))
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('risk_triggers' in item for item in data['problems']))
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        proc, data = self.run_script('verify_acceptance.py', '--change', 'demo')
        self.assertEqual(data['result'], 'PASS')

    def test_signoff_rejects_symlinked_acceptance_record(self):
        outside = self.root / 'openspec/changes/outside-acceptance.json'
        outside.write_text(json.dumps({'risk_triggers': ['release']}), encoding='utf-8')
        (self.root / 'openspec/changes/demo/acceptance.json').symlink_to(outside)
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)

    def test_signoff_rejects_symlinked_evidence_outside_root(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        box = self.root.parent
        outside = box / 'outside-signoff-receipt.json'
        outside.write_text(json.dumps({'result': 'PASS'}), encoding='utf-8')
        receipt = self.root / 'evidence/code-gate.json'
        receipt.parent.mkdir(exist_ok=True)
        receipt.symlink_to(outside)
        digest = hashlib.sha256(outside.read_bytes()).hexdigest()
        signoff = {
            'schema_version': 1,
            'change': 'demo',
            'decision': 'accept',
            'reviewer': 'reviewer',
            'acceptance': 'acceptance.json',
            'evidence': {'evidence/code-gate.json': digest},
            'rollback': 'rollback',
            'residual_risks': [],
        }
        (self.root / 'openspec/changes/demo/signoff.json').write_text(json.dumps(signoff), encoding='utf-8')
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('outside' in item or 'evidence' in item for item in data['problems']))

    def test_signoff_reject_decision_fails(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        receipt = self.root / 'evidence/code-gate.json'
        receipt.parent.mkdir(exist_ok=True)
        receipt.write_text(json.dumps({'result': 'PASS'}), encoding='utf-8')
        digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
        signoff = {
            'schema_version': 1,
            'change': 'demo',
            'decision': 'reject',
            'reviewer': 'reviewer',
            'acceptance': 'acceptance.json',
            'evidence': {'evidence/code-gate.json': digest},
            'rollback': 'rollback',
            'residual_risks': [],
        }
        (self.root / 'openspec/changes/demo/signoff.json').write_text(json.dumps(signoff), encoding='utf-8')
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('reject decision' in item for item in data['problems']))

    def test_signoff_rejects_non_object_json_record(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        (self.root / 'openspec/changes/demo/signoff.json').write_text('[]', encoding='utf-8')
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('must be an object' in item for item in data['problems']))

    def test_signoff_rejects_malformed_acceptance(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        (self.root / 'openspec/changes/demo/acceptance.json').write_text('{invalid', encoding='utf-8')
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('acceptance.json' in item for item in data['problems']))

    def test_signoff_rejects_unknown_risk_trigger(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['bogus']))
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('risk_triggers' in item for item in data['problems']))

    def test_signoff_not_run_without_record_then_passes_and_goes_stale(self):
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (2, 'NOT_RUN'))
        receipt = self.root / 'evidence/code-gate.json'
        receipt.parent.mkdir()
        receipt.write_text(json.dumps({'result': 'PASS', 'sources': {}}), encoding='utf-8')
        digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
        signoff = {
            'schema_version': 1,
            'change': 'demo',
            'decision': 'accept',
            'reviewer': 'test-reviewer',
            'at': '2026-12-19T00:00:00Z',
            'acceptance': 'acceptance.json',
            'evidence': {'evidence/code-gate.json': digest},
            'residual_risks': ['not measured'],
            'rollback': 'delete change',
        }
        (self.root / 'openspec/changes/demo/signoff.json').write_text(json.dumps(signoff), encoding='utf-8')
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        receipt.write_text(json.dumps({'result': 'PASS', 'sources': {'x': '1'}}), encoding='utf-8')
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual(data['result'], 'FAIL')

    def test_sign_receipt_reports_blocked_without_ssh_keygen(self):
        receipt = self.root / 'evidence/receipt.json'
        receipt.parent.mkdir()
        receipt.write_text('{"result": "PASS"}', encoding='utf-8')
        empty = self.root / 'empty-bin'
        empty.mkdir()
        env = os.environ.copy()
        env['PATH'] = str(empty)
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / 'scripts/sign_receipt.py'),
                'sign',
                '--root',
                str(self.root),
                '--file',
                'evidence/receipt.json',
                '--key',
                str(self.root / 'nokey'),
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        data = json.loads(proc.stdout)
        self.assertEqual((proc.returncode, data['result']), (2, 'BLOCKED'))

    def test_signoff_signature_is_verified_when_present(self):
        if shutil.which('ssh-keygen') is None:
            self.skipTest('ssh-keygen is unavailable')
        self.write_acceptance(dict(self.acceptance, risk_triggers=['release']))
        receipt = self.root / 'evidence/code-gate.json'
        receipt.parent.mkdir()
        receipt.write_text(json.dumps({'result': 'PASS', 'sources': {}}), encoding='utf-8')
        digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
        signoff = {
            'schema_version': 1,
            'change': 'demo',
            'decision': 'accept',
            'reviewer': 'test-reviewer',
            'at': '2026-12-19T00:00:00Z',
            'acceptance': 'acceptance.json',
            'evidence': {'evidence/code-gate.json': digest},
            'residual_risks': ['not measured'],
            'rollback': 'delete change',
        }
        (self.root / 'openspec/changes/demo/signoff.json').write_text(json.dumps(signoff), encoding='utf-8')
        key = self.root / 'key'
        subprocess.run(
            ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True, timeout=30
        )
        pub = (self.root / 'key.pub').read_text(encoding='utf-8').split()
        signers = self.root / 'allowed_signers'
        signers.write_text(f'reviewer {pub[0]} {pub[1]}\n', encoding='utf-8')
        signed = subprocess.run(
            [
                sys.executable,
                str(ROOT / 'scripts/sign_receipt.py'),
                'sign',
                '--root',
                str(self.root),
                '--file',
                'openspec/changes/demo/signoff.json',
                '--key',
                str(key),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(signed.returncode, 0, signed.stdout + signed.stderr)
        proc, data = self.run_script('verify_signoff.py', '--change', 'demo')
        self.assertEqual(data['result'], 'FAIL')
        proc, data = self.run_script(
            'verify_signoff.py', '--change', 'demo', '--signers', str(signers), '--identity', 'reviewer'
        )
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        proc, data = self.run_script(
            'verify_signoff.py', '--change', 'demo', '--signers', str(signers), '--identity', 'other'
        )
        self.assertEqual(data['result'], 'FAIL')

    def test_sign_receipt_does_not_report_pass_when_signature_is_stale(self):
        if shutil.which('ssh-keygen') is None:
            self.skipTest('ssh-keygen is unavailable')
        receipt = self.root / 'evidence/receipt.json'
        receipt.parent.mkdir(exist_ok=True)
        receipt.write_text('{"result": "PASS"}', encoding='utf-8')
        stale = receipt.with_name(receipt.name + '.sig')
        stale.write_text('STALE-SIGNATURE', encoding='utf-8')
        key = self.root / 'key'
        subprocess.run(
            ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True, timeout=30
        )
        proc, data = self.run_script('sign_receipt.py', 'sign', '--file', 'evidence/receipt.json', '--key', str(key))
        self.assertEqual(data['result'], 'FAIL', data)
        self.assertEqual(stale.read_text(encoding='utf-8'), 'STALE-SIGNATURE')

    def test_sign_receipt_verify_rejects_symlinked_signature(self):
        if shutil.which('ssh-keygen') is None:
            self.skipTest('ssh-keygen is unavailable')
        receipt = self.root / 'evidence/receipt.json'
        receipt.parent.mkdir(exist_ok=True)
        receipt.write_text('{"result": "PASS"}', encoding='utf-8')
        key = self.root / 'key'
        subprocess.run(
            ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True, timeout=30
        )
        proc, data = self.run_script('sign_receipt.py', 'sign', '--file', 'evidence/receipt.json', '--key', str(key))
        self.assertEqual(data['result'], 'PASS', data)
        sig = receipt.with_name(receipt.name + '.sig')
        outside = self.root.parent / 'outside-signature.sig'
        sig.rename(outside)
        sig.symlink_to(outside)
        pub = (self.root / 'key.pub').read_text(encoding='utf-8').split()
        signers = self.root / 'allowed_signers.sig'
        signers.write_text(f'reviewer {pub[0]} {pub[1]}\n', encoding='utf-8')
        proc, data = self.run_script(
            'sign_receipt.py',
            'verify',
            '--file',
            'evidence/receipt.json',
            '--signers',
            str(signers),
            '--identity',
            'reviewer',
        )
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)

    def test_sign_receipt_does_not_follow_symlinked_signature(self):
        if shutil.which('ssh-keygen') is None:
            self.skipTest('ssh-keygen is unavailable')
        receipt = self.root / 'evidence/receipt.json'
        receipt.parent.mkdir(exist_ok=True)
        receipt.write_text('{"result": "PASS"}', encoding='utf-8')
        outside = self.root.parent / 'outside-signature-target.txt'
        outside.write_text('ORIGINAL', encoding='utf-8')
        signature = receipt.with_name(receipt.name + '.sig')
        signature.symlink_to(outside)
        key = self.root / 'key'
        subprocess.run(
            ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True, timeout=30
        )
        proc, data = self.run_script('sign_receipt.py', 'sign', '--file', 'evidence/receipt.json', '--key', str(key))
        self.assertEqual(data['result'], 'FAIL', data)
        self.assertEqual(outside.read_text(encoding='utf-8'), 'ORIGINAL')

    def test_sign_receipt_roundtrip_with_ssh_keygen(self):
        if shutil.which('ssh-keygen') is None:
            self.skipTest('ssh-keygen is unavailable')
        receipt = self.root / 'evidence/receipt.json'
        receipt.parent.mkdir()
        receipt.write_text('{"result": "PASS"}', encoding='utf-8')
        key = self.root / 'key'
        subprocess.run(
            ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True, timeout=30
        )
        pub = (self.root / 'key.pub').read_text(encoding='utf-8').split()
        signers = self.root / 'allowed_signers'
        signers.write_text(f'reviewer {pub[0]} {pub[1]}\n', encoding='utf-8')
        proc, data = self.run_script('sign_receipt.py', 'sign', '--file', 'evidence/receipt.json', '--key', str(key))
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        proc, data = self.run_script(
            'sign_receipt.py',
            'verify',
            '--file',
            'evidence/receipt.json',
            '--signers',
            str(signers),
            '--identity',
            'reviewer',
        )
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        receipt.write_text('{"result": "FAIL"}', encoding='utf-8')
        proc, data = self.run_script(
            'sign_receipt.py',
            'verify',
            '--file',
            'evidence/receipt.json',
            '--signers',
            str(signers),
            '--identity',
            'reviewer',
        )
        self.assertEqual(data['result'], 'FAIL')


class PerfGateChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='perf-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.change = self.root / 'openspec/changes/demo'
        self.change.mkdir(parents=True)

    def write_budget(self, **overrides):
        data = {
            'schema_version': 1,
            'command': [sys.executable, '-c', 'pass'],
            'repeats': 2,
            'metric': 'wall_ms',
            'threshold': 60000,
        }
        data.update(overrides)
        (self.change / 'perf.json').write_text(json.dumps(data), encoding='utf-8')

    def run_script(self, *args):
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_perf.py'), '--root', str(self.root), '--change', 'demo', *args],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return proc, json.loads(proc.stdout)

    def test_missing_budget_returns_skip_without_receipt(self):
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (0, 'SKIP'))
        self.assertFalse((self.root / 'evidence/perf.json').exists())

    def test_budget_met_writes_receipt_and_no_write_does_not(self):
        self.write_budget()
        proc, data = self.run_script('--no-write')
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        self.assertFalse((self.root / 'evidence/perf.json').exists())
        proc, data = self.run_script()
        self.assertEqual(data['result'], 'PASS')
        receipt = json.loads((self.root / 'evidence/perf.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt['result'], 'PASS')
        self.assertEqual(len(receipt['samples']), 2)
        self.assertIn('openspec/changes/demo/perf.json', receipt['sources'])
        self.assertIn('python', receipt['environment'])

    def test_perf_rejects_symlinked_record_outside_root(self):
        outside = self.root / 'outside-perf.json'
        outside.write_text(
            json.dumps(
                {
                    'schema_version': 1,
                    'command': [sys.executable, '-c', 'pass'],
                    'repeats': 1,
                    'metric': 'wall_ms',
                    'threshold': 60000,
                }
            ),
            encoding='utf-8',
        )
        (self.change / 'perf.json').symlink_to(outside)
        proc, data = self.run_script('--no-write')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)

    def test_budget_exceeded_fails(self):
        self.write_budget(threshold=0.001)
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'))
        receipt = json.loads((self.root / 'evidence/perf.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt['result'], 'FAIL')

    def test_rss_samples_do_not_inherit_previous_command_peak(self):
        mod = load('verify_perf')
        if mod.resource is None:
            self.skipTest('resource is unavailable')
        large, error = mod.measure(
            self.root,
            [sys.executable, '-c', 'data = bytearray(96 * 1024 * 1024)'],
            1,
            'max_rss_kb',
        )
        self.assertIsNone(error)
        small, error = mod.measure(self.root, [sys.executable, '-c', 'pass'], 2, 'max_rss_kb')
        self.assertIsNone(error)
        self.assertEqual(len(small), 2)
        for sample in small:
            self.assertGreater(sample, 0)
            self.assertLess(sample, large[0] / 2, (large, small))

    def test_rss_receipt_records_independent_samples(self):
        self.write_budget(
            command=[sys.executable, '-c', 'data = bytearray(64 * 1024 * 1024)'],
            metric='max_rss_kb',
            repeats=2,
            threshold=1000000,
        )
        proc, data = self.run_script('--no-write')
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        self.assertEqual(len(data['samples']), 2)
        self.assertGreater(min(data['samples']), 0)

    def test_invalid_budget_record_fails(self):
        self.write_budget(metric='bogus')
        proc, data = self.run_script()
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('metric' in item for item in data['problems']))
        self.write_budget(engine='bogus')
        proc, data = self.run_script()
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('engine' in item for item in data['problems']))

    def test_hyperfine_engine_and_blocked_without_tool(self):
        if shutil.which('hyperfine') is None:
            self.skipTest('hyperfine is unavailable')
        self.write_budget(engine='hyperfine')
        proc, data = self.run_script('--no-write')
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        self.assertEqual(data['engine'], 'hyperfine')
        self.assertIn('hyperfine', data['tool_version'])
        empty = self.root / 'empty-bin'
        empty.mkdir()
        env = os.environ.copy()
        env['PATH'] = str(empty)
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / 'scripts/verify_perf.py'),
                '--root',
                str(self.root),
                '--change',
                'demo',
                '--no-write',
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        data = json.loads(proc.stdout)
        self.assertEqual((proc.returncode, data['result']), (2, 'BLOCKED'))

    def test_perf_writer_rejects_symlinked_evidence_dir(self):
        self.write_budget()
        outside = self.root / 'outside-perf'
        outside.mkdir()
        (self.root / 'evidence').symlink_to(outside, target_is_directory=True)
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertFalse((outside / 'perf.json').exists())

    def test_perf_rejects_symlinked_source_outside_root(self):
        outside = self.root / 'outside-source.txt'
        outside.write_text('outside', encoding='utf-8')
        (self.root / 'local.py').symlink_to(outside)
        self.write_budget(sources=['local.py'])
        proc, data = self.run_script('--no-write')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertTrue(any('escapes project' in item for item in data['problems']))

    def test_benchmark_command_failure_fails(self):
        self.write_budget(command=[sys.executable, '-c', 'raise SystemExit(3)'])
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'))
        self.assertTrue(any('exited with 3' in item for item in data['problems']))


class GatesRunnerChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='gates-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write_gates(self, gates, **extra):
        data = {'schema_version': 1, 'stack': 'demo', 'gates': gates}
        data.update(extra)
        (self.root / 'gates.json').write_text(json.dumps(data), encoding='utf-8')

    def run_script(self, *args):
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/run_gates.py'), '--root', str(self.root), *args],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return proc, json.loads(proc.stdout)

    def test_missing_gates_returns_skip(self):
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (0, 'SKIP'))
        self.assertFalse((self.root / 'evidence/gates.json').exists())

    def test_all_required_gates_pass_writes_receipt(self):
        self.write_gates(
            [
                {'id': 'lint', 'command': [sys.executable, '-c', 'pass']},
                {'id': 'tests', 'command': [sys.executable, '-c', 'pass']},
            ]
        )
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        receipt = json.loads((self.root / 'evidence/gates.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt['result'], 'PASS')
        self.assertEqual([row['id'] for row in receipt['gates']], ['lint', 'tests'])
        self.assertIn('gates.json', receipt['sources'])

    def test_gates_rejects_symlinked_record_outside_root(self):
        outside = self.root / 'outside-gates.json'
        outside.write_text(
            json.dumps({'schema_version': 1, 'gates': [{'id': 'a', 'command': [sys.executable, '-c', 'pass']}]}),
            encoding='utf-8',
        )
        (self.root / 'gates.json').symlink_to(outside)
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)

    def test_failing_required_gate_fails(self):
        self.write_gates([{'id': 'lint', 'command': [sys.executable, '-c', 'raise SystemExit(3)']}])
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'))
        self.assertEqual(data['gates'][0]['exit_code'], 3)

    def test_optional_gate_failure_keeps_pass(self):
        self.write_gates(
            [
                {'id': 'lint', 'command': [sys.executable, '-c', 'pass']},
                {'id': 'nightly', 'command': [sys.executable, '-c', 'raise SystemExit(1)'], 'required': False},
            ]
        )
        proc, data = self.run_script()
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'))
        self.assertEqual(data['gates'][1]['status'], 'FAIL')

    def test_invalid_gates_record_fails(self):
        self.write_gates([{'id': 'lint', 'command': []}])
        proc, data = self.run_script()
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('command' in item for item in data['problems']))

    def test_invalid_gates_record_invalidates_stale_receipt(self):
        (self.root / 'evidence').mkdir()
        (self.root / 'evidence/gates.json').write_text('{"result":"PASS","old":true}', encoding='utf-8')
        self.write_gates([{'id': 'lint', 'command': []}])
        proc, data = self.run_script()
        self.assertEqual(data['result'], 'FAIL')
        self.assertFalse((self.root / 'evidence/gates.json').exists())

    def test_receipt_writer_rejects_symlinked_evidence_dir(self):
        outside = self.root.parent / 'outside-gates'
        (self.root / 'evidence').symlink_to(outside, target_is_directory=True)
        self.write_gates([{'id': 'lint', 'command': [sys.executable, '-c', 'pass']}])
        proc, data = self.run_script()
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('inside the project root' in item for item in data['problems']))
        self.assertFalse((outside / 'gates.json').exists())

    def test_no_write_does_not_write_receipt(self):
        self.write_gates([{'id': 'lint', 'command': [sys.executable, '-c', 'pass']}])
        proc, data = self.run_script('--no-write')
        self.assertEqual(data['result'], 'PASS')
        self.assertFalse((self.root / 'evidence/gates.json').exists())


class JustfileChecks(unittest.TestCase):
    def test_justfile_declares_required_recipes(self):
        text = (ROOT / 'justfile').read_text(encoding='utf-8')
        for name in ('check', 'status', 'lint', 'test', 'smoke', 'perf', 'gates'):
            self.assertRegex(text, rf'(?m)^{name}[ :]')

    def test_just_lint_runs_when_available(self):
        if shutil.which('just') is None:
            self.skipTest('just is unavailable')
        proc = subprocess.run(['just', 'lint'], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('"result": "PASS"', proc.stdout)


class RootBoundaryChecks(unittest.TestCase):
    def test_change_lookup_finds_archived_change_by_short_name(self):
        mod = load('change_lookup')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archived = root / 'openspec/changes/archive/2026-12-20-add-closeout-kit'
            archived.mkdir(parents=True)
            self.assertEqual(mod.find_change(root, 'add-closeout-kit'), archived)
            self.assertEqual(mod.find_change(root, '2026-12-20-add-closeout-kit'), archived)

    def test_change_lookup_rejects_symlinked_active_change(self):
        mod = load('change_lookup')
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            outside = box / 'outside'
            (root / 'openspec/changes').mkdir(parents=True)
            outside.mkdir()
            (outside / 'acceptance.json').write_text('{"fixture": true}', encoding='utf-8')
            (root / 'openspec/changes/escape').symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                mod.find_change(root, 'escape')

    def test_workspace_rejects_symlinked_gitignore(self):
        mod = load('verify_workspace')
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            root.mkdir()
            outside = box / 'outside-gitignore'
            outside.write_text('evidence/\ndeployment.json\n.ruff_cache/\n__pycache__/\n', encoding='utf-8')
            (root / '.gitignore').symlink_to(outside)
            with self.assertRaises(ValueError):
                mod.check(root)

    def test_bootstrap_manifest_is_allowed_at_root(self):
        mod = load('verify_workspace')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'bundle-manifest.json').write_text('{}', encoding='utf-8')
            self.assertEqual(mod.check(root)['result'], 'PASS')

    def test_workspace_rejects_non_list_scaffold_allowlist(self):
        mod = load('verify_workspace')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'scaffold.json').write_text('{"workspace": {"root_files": "abc"}}', encoding='utf-8')
            with self.assertRaises(ValueError):
                mod.check(root)
            (root / 'scaffold.json').write_text('{"workspace": {"root_files": 123}}', encoding='utf-8')
            with self.assertRaises(ValueError):
                mod.check(root)

    def test_workspace_check_rejects_symlinked_allowed_dir(self):
        mod = load('verify_workspace')
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            root = box / 'root'
            outside = box / 'outside'
            root.mkdir()
            outside.mkdir()
            (outside / 'unexpected.txt').write_text('fixture', encoding='utf-8')
            (root / 'docs').symlink_to(outside, target_is_directory=True)
            report = mod.check(root)
            self.assertEqual(report['result'], 'FAIL')
            self.assertTrue(any('escapes project' in item for item in report['problems']))


class BootstrapChecks(unittest.TestCase):
    def make_bundle(self, files, tamper=False):
        tmp = tempfile.TemporaryDirectory(prefix='bootstrap-')
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        bundle = base / 'bundle.tar.gz'
        manifest = {'schema_version': 1, 'files': []}
        with tarfile.open(bundle, 'w:gz') as tar:
            for relative, content in files.items():
                payload = content.encode('utf-8')
                manifest['files'].append(
                    {'path': relative, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
                )
                written = payload + (b'!' if tamper else b'')
                info = tarfile.TarInfo('lifecycle-governance/' + relative)
                info.size = len(written)
                tar.addfile(info, io.BytesIO(written))
            manifest_bytes = json.dumps(manifest).encode('utf-8')
            info = tarfile.TarInfo('lifecycle-governance/bundle-manifest.json')
            info.size = len(manifest_bytes)
            tar.addfile(info, io.BytesIO(manifest_bytes))
        return base, bundle

    def run_bootstrap(self, bundle, dest):
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/bootstrap_root.py'), '--bundle', str(bundle), '--dest', str(dest)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return proc, json.loads(proc.stdout)

    def test_bootstrap_extracts_verified_bundle_and_rejects_nonempty_dest(self):
        base, bundle = self.make_bundle({'AGENTS.md': 'hello', 'docs/x.md': 'y'})
        dest = base / 'newroot'
        proc, data = self.run_bootstrap(bundle, dest)
        self.assertEqual((proc.returncode, data['result']), (0, 'PASS'), data)
        self.assertEqual(data['files'], 2)
        self.assertEqual((dest / 'AGENTS.md').read_text(encoding='utf-8'), 'hello')
        proc, data = self.run_bootstrap(bundle, dest)
        self.assertEqual(data['result'], 'FAIL')

    def test_bootstrap_rejects_symlinked_nested_destination(self):
        box, bundle = self.make_bundle({'nested/victim.txt': 'changed'})
        outside = box / 'outside'
        outside.mkdir()
        sentinel = outside / 'victim.txt'
        sentinel.write_text('ORIGINAL', encoding='utf-8')
        dest = box / 'newroot'
        dest.mkdir()
        (dest / 'nested').symlink_to(outside, target_is_directory=True)
        proc, data = self.run_bootstrap(bundle, dest)
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertEqual(sentinel.read_text(encoding='utf-8'), 'ORIGINAL')

    def test_bootstrap_rejects_non_object_manifest_and_entries(self):
        for label, manifest_bytes in (
            ('null', b'null'),
            ('list', b'[]'),
            ('string entry', json.dumps({'files': ['x']}).encode('utf-8')),
            ('null entry', json.dumps({'files': [None]}).encode('utf-8')),
            ('entry missing path', json.dumps({'files': [{'sha256': 'x'}]}).encode('utf-8')),
        ):
            tmp = tempfile.TemporaryDirectory(prefix='bootstrap-bad-manifest-')
            self.addCleanup(tmp.cleanup)
            base = Path(tmp.name)
            bundle = base / 'bundle.tar.gz'
            with tarfile.open(bundle, 'w:gz') as tar:
                for name, data in (
                    ('lifecycle-governance/bundle-manifest.json', manifest_bytes),
                    ('lifecycle-governance/x.txt', b''),
                ):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
            proc, data = self.run_bootstrap(bundle, base / 'newroot')
            self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), (label, proc.stdout, proc.stderr))
            self.assertNotIn('Traceback', proc.stderr, label)

    def test_bootstrap_rejects_unnormalized_manifest_paths(self):
        for label, files in (
            ('dot', {'.': 'x'}),
            ('double slash', {'a//b': 'x'}),
            ('dot segment', {'a/./b': 'x'}),
            ('trailing slash', {'a/b/': 'x'}),
        ):
            base, bundle = self.make_bundle(files)
            proc, data = self.run_bootstrap(bundle, base / 'newroot')
            self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), (label, proc.stdout, proc.stderr))
            self.assertNotIn('Traceback', proc.stderr, label)

    def test_bootstrap_rejects_duplicate_manifest_paths(self):
        tmp = tempfile.TemporaryDirectory(prefix='bootstrap-dup-')
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        bundle = base / 'bundle.tar.gz'
        payload = b'x'
        manifest = {
            'schema_version': 1,
            'files': [
                {'path': 'a/b', 'bytes': 1, 'sha256': hashlib.sha256(payload).hexdigest()},
                {'path': 'a/b', 'bytes': 1, 'sha256': hashlib.sha256(payload).hexdigest()},
            ],
        }
        with tarfile.open(bundle, 'w:gz') as tar:
            info = tarfile.TarInfo('lifecycle-governance/a/b')
            info.size = 1
            tar.addfile(info, io.BytesIO(payload))
            raw = json.dumps(manifest).encode('utf-8')
            info = tarfile.TarInfo('lifecycle-governance/bundle-manifest.json')
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
        proc, data = self.run_bootstrap(bundle, base / 'newroot')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)

    def test_bootstrap_rejects_conflicting_file_and_parent_paths(self):
        tmp = tempfile.TemporaryDirectory(prefix='bootstrap-conflict-')
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        bundle = base / 'bundle.tar.gz'
        manifest = {'schema_version': 1, 'files': []}
        contents = [('a', b'x'), ('a/b/c', b'y')]
        with tarfile.open(bundle, 'w:gz') as tar:
            for relative, payload in contents:
                manifest['files'].append(
                    {'path': relative, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
                )
                info = tarfile.TarInfo('lifecycle-governance/' + relative)
                info.size = len(payload)
                tar.addfile(info, io.BytesIO(payload))
            raw = json.dumps(manifest).encode('utf-8')
            info = tarfile.TarInfo('lifecycle-governance/bundle-manifest.json')
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
        proc, data = self.run_bootstrap(bundle, base / 'newroot')
        self.assertEqual((proc.returncode, data['result']), (1, 'FAIL'), data)
        self.assertNotIn('Traceback', proc.stderr)

    def test_bootstrap_rejects_tampered_content(self):
        base, bundle = self.make_bundle({'AGENTS.md': 'hello'}, tamper=True)
        proc, data = self.run_bootstrap(bundle, base / 'newroot')
        self.assertEqual(data['result'], 'FAIL')
        self.assertTrue(any('sha mismatch' in item for item in data['problems']))


if __name__ == '__main__':
    unittest.main()
