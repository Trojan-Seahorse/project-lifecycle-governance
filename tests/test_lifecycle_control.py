# Behavior tests for the read-only lifecycle control entry.
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/lifecycle_status.py'


class LifecycleControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='lifecycle-control-')
        self.root = Path(self.temp.name)
        (self.root / 'openspec/changes').mkdir(parents=True)
        (self.root / 'openspec/config.yaml').write_text('schema: spec-driven\n', encoding='utf-8')
        (self.root / 'AGENTS.md').write_text((ROOT / 'AGENTS.md').read_text(encoding='utf-8'), encoding='utf-8')
        for relative in (
            'Makefile',
            'ruff.toml',
            'scripts/lifecycle_status.py',
            'scripts/verify_resume_path.py',
            'scripts/evidence_state.py',
            'scripts/verify_project_rules.py',
            'scripts/mechanism_smoke.py',
            'scripts/verify_code_gate.py',
            'scripts/verify_acceptance.py',
            'scripts/verify_signoff.py',
            'scripts/change_lookup.py',
        ):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((ROOT / relative).read_text(encoding='utf-8'), encoding='utf-8')
        (self.root / 'START.md').write_text(
            '项目全生命周期阶段：试点建设与验证\n入口：make status\nLifecycle entry fixture\n', encoding='utf-8'
        )
        (self.root / 'tests').mkdir()
        for name in ('test_lifecycle', 'test_smoke', 'test_lifecycle_control'):
            (self.root / 'tests' / f'{name}.py').write_text(
                'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n',
                encoding='utf-8',
            )
        (self.root / 'openspec/specs/demo').mkdir(parents=True)
        (self.root / 'openspec/specs/demo/spec.md').write_text(
            '## Purpose\nFixture spec for lifecycle control tests, long enough for strict validation.\n\n'
            '## Requirements\n### Requirement: Demo\nThe fixture SHALL work.\n\n'
            '#### Scenario: Works\n- **WHEN** the fixture runs\n- **THEN** it works\n',
            encoding='utf-8',
        )
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.fixtures = self.root / 'cli.json'
        self._write_cli()
        executable = self.bin / 'openspec'
        executable.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, sys\n'
            'from pathlib import Path\n'
            'args = sys.argv[1:]\n'
            'fixtures = json.loads(Path(os.environ["OPENSPEC_FIXTURES"]).read_text())\n'
            'if args[:2] == ["list", "--json"]:\n'
            '    print(json.dumps(fixtures["list"]))\n'
            'elif args[:2] == ["instructions", "apply"]:\n'
            '    name = args[args.index("--change") + 1]\n'
            '    if name not in fixtures["apply"]:\n'
            '        print(json.dumps({"error": "unknown change"}))\n'
            '        raise SystemExit(1)\n'
            '    print(json.dumps(fixtures["apply"][name]))\n'
            'else:\n'
            '    print(json.dumps({"ok": True}))\n',
            encoding='utf-8',
        )
        executable.chmod(0o755)
        self.env = os.environ.copy()
        self.env['PATH'] = str(self.bin) + os.pathsep + self.env.get('PATH', '')
        self.env['OPENSPEC_FIXTURES'] = str(self.fixtures)

    def tearDown(self):
        self.temp.cleanup()

    def _add_change(self, name, tasks):
        folder = self.root / 'openspec/changes' / name
        folder.mkdir()
        (folder / '.openspec.yaml').write_text('schema: spec-driven\nskip_specs: true\n', encoding='utf-8')
        content = ''.join(f"- [{'x' if done else ' '}] {task_id} {desc}\n" for task_id, desc, done in tasks)
        task_path = folder / 'tasks.md'
        task_path.write_text(content, encoding='utf-8')
        (folder / 'proposal.md').write_text('# Proposal\n', encoding='utf-8')
        (folder / 'design.md').write_text('# Design\n', encoding='utf-8')
        return folder, task_path, content.splitlines()

    def _write_cli(self, changes=None):
        changes = changes or []
        listed = []
        applied = {}
        for name, tasks in changes:
            folder, task_path, lines = self._add_change(name, tasks)
            task_rows = []
            complete = 0
            for line_no, line in enumerate(lines, 1):
                marker, rest = line.split(']', 1)
                done = marker.endswith('x')
                task_id, description = rest.strip().split(' ', 1)
                complete += int(done)
                task_rows.append(
                    {
                        'id': task_id,
                        'description': task_id + ' ' + description,
                        'done': done,
                        'line': line_no,
                        'sourcePath': str(task_path),
                    }
                )
            total = len(task_rows)
            listed.append(
                {
                    'name': name,
                    'completedTasks': complete,
                    'totalTasks': total,
                    'status': 'completed' if complete == total else 'in-progress',
                }
            )
            applied[name] = {
                'root': {'path': str(self.root)},
                'changeDir': str(folder),
                'state': 'all_done' if complete == total else 'ready',
                'taskTrackingConfigured': True,
                'tasks': task_rows,
                'progress': {'total': total, 'complete': complete, 'remaining': total - complete},
                'contextFiles': {'tasks': [str(task_path)]},
            }
        self.fixtures.write_text(
            json.dumps(
                {
                    'list': {'root': {'path': str(self.root)}, 'changes': listed},
                    'apply': applied,
                }
            ),
            encoding='utf-8',
        )

    def run_entry(self, *args, timeout=120):
        return subprocess.run(
            [sys.executable, str(SCRIPT), '--root', str(self.root), '--json', *args],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=timeout,
        )

    def test_idle_is_read_only(self):
        before = sorted(str(path.relative_to(self.root)) for path in self.root.rglob('*'))
        result = self.run_entry()
        after = sorted(str(path.relative_to(self.root)) for path in self.root.rglob('*'))
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['selection'], data['result']), (0, 'IDLE', 'NOT_RUN'))
        self.assertEqual(before, after)
        self.assertIsNone(data['closeout'])

    def test_verify_maps_exit_code_two_not_run(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        (self.root / 'scripts/verify_project_rules.py').write_text(
            'import json\nprint(json.dumps({"result": "NOT_RUN"}))\nraise SystemExit(2)\n', encoding='utf-8'
        )
        result = self.run_entry('--change', 'one-change', '--verify')
        data = json.loads(result.stdout)
        self.assertEqual(data['verification']['project_rule_loading']['status'], 'NOT_RUN')
        self.assertNotEqual(data['result'], 'PASS')

    def test_multiple_changes_require_explicit_selection(self):
        self._write_cli(
            [
                ('first-change', [('1.1', 'First task', False)]),
                ('second-change', [('1.1', 'Second task', False)]),
            ]
        )
        result = self.run_entry()
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['selection'], data['result']), (2, 'NEEDS_SELECTION', 'BLOCKED'))
        self.assertEqual(len(data['choices']), 2)
        self.assertIsNone(data['selected_change'])

    def test_ready_change_shows_next_task_and_unrun_verification(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', True), ('1.2', 'Verify', False)])])
        result = self.run_entry('--change', 'one-change')
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['selection']), (0, 'READY'))
        self.assertEqual(data['next_task']['description'], '1.2 Verify')
        self.assertEqual(data['lifecycle_stage'], '实施中')
        self.assertTrue(data['verification'])
        self.assertTrue(all(row['status'] == 'NOT_RUN' for row in data['verification'].values()))

    def test_task_progress_conflict_is_a_failure(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        fixture = json.loads(self.fixtures.read_text(encoding='utf-8'))
        fixture['apply']['one-change']['progress']['complete'] = 99
        self.fixtures.write_text(json.dumps(fixture), encoding='utf-8')
        result = self.run_entry('--change', 'one-change')
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['result']), (1, 'FAIL'))

    def test_blocked_change_is_reported_without_selection(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        fixture = json.loads(self.fixtures.read_text(encoding='utf-8'))
        fixture['apply']['one-change']['state'] = 'blocked'
        self.fixtures.write_text(json.dumps(fixture), encoding='utf-8')
        result = self.run_entry('--change', 'one-change')
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['result']), (2, 'BLOCKED'))

    def test_missing_project_stage_is_blocked(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        (self.root / 'START.md').write_text('入口：make status\n', encoding='utf-8')
        result = self.run_entry('--change', 'one-change')
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['result']), (2, 'BLOCKED'))
        self.assertEqual(data['selection'], 'READY')

    def test_last_bound_evidence_is_read_but_not_promoted_to_current_pass(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        result = self.run_entry('--change', 'one-change')
        data = json.loads(result.stdout)
        self.assertEqual(data['last_bound_evidence']['resume_path']['status'], 'NOT_RUN')
        self.assertEqual(data['result'], 'NOT_RUN')
        evidence_dir = self.root / 'evidence'
        evidence_dir.mkdir(exist_ok=True)
        receipt = evidence_dir / 'resume-path.json'
        receipt.write_text(
            json.dumps(
                {
                    'result': 'PASS',
                    'sources': {
                        'AGENTS.md': '0' * 64,
                        'START.md': '0' * 64,
                        'openspec/config.yaml': '0' * 64,
                        'scripts/verify_resume_path.py': '0' * 64,
                    },
                }
            ),
            encoding='utf-8',
        )
        result = self.run_entry('--change', 'one-change')
        data = json.loads(result.stdout)
        self.assertEqual(data['last_bound_evidence']['resume_path']['status'], 'FAIL')
        self.assertEqual(data['result'], 'NOT_RUN')

    def test_all_done_waits_for_verification_and_archive(self):
        self._write_cli([('done-change', [('1.1', 'Complete', True)])])
        result = self.run_entry()
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['selection']), (0, 'ALL_DONE'))
        self.assertEqual(data['lifecycle_stage'], '待验证或待归档')
        self.assertNotEqual(data['delivery_status'], 'PASS')

    def test_receipt_is_bound_to_sources_and_change_is_detected(self):
        self._write_cli([('one-change', [('1.1', 'Verify', False)])])
        receipt = 'evidence/lifecycle-control.json'
        written = self.run_entry('--change', 'one-change', '--receipt', receipt)
        self.assertEqual(written.returncode, 0, written.stderr + written.stdout)
        checked = self.run_entry('--change', 'one-change', '--read-receipt', receipt)
        data = json.loads(checked.stdout)
        self.assertEqual(data['receipt']['status'], 'NOT_RUN')
        stored = json.loads((self.root / receipt).read_text(encoding='utf-8'))
        self.assertTrue(stored['run_id'])
        self.assertIn('command', stored)
        self.assertIn('exit_code', stored)
        (self.root / 'START.md').write_text('changed source\n', encoding='utf-8')
        stale = self.run_entry('--change', 'one-change', '--read-receipt', receipt)
        self.assertEqual(json.loads(stale.stdout)['receipt']['status'], 'FAIL')
        self.assertEqual(json.loads(stale.stdout)['result'], 'FAIL')

    def test_receipt_cannot_escape_root(self):
        outside = self.root.parent / 'outside-receipt.json'
        result = self.run_entry('--receipt', str(outside))
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['result']), (1, 'FAIL'))
        self.assertFalse(outside.exists())

    def test_invalid_root_is_a_failure(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--root', str(self.root / 'missing'), '--json'],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=60,
        )
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['result']), (1, 'FAIL'))

    def test_explicit_verification_runs_read_only_checks(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        before = sorted(str(path.relative_to(self.root)) for path in self.root.rglob('*'))
        result = self.run_entry('--change', 'one-change', '--verify')
        data = json.loads(result.stdout)
        after = sorted(str(path.relative_to(self.root)) for path in self.root.rglob('*'))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(data['result'], 'PASS')
        self.assertTrue(
            all(
                data['verification'][key]['status'] == 'PASS'
                for key in ('openspec_doctor', 'strict_spec_validation', 'project_rule_loading')
            ),
            json.dumps(data['verification'], ensure_ascii=False),
        )
        self.assertEqual(data['verification']['mechanism_smoke']['status'], 'NOT_RUN')
        self.assertEqual(before, after)

    def test_verify_fails_when_code_gate_fails(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        (self.root / 'scripts/broken.py').write_text('import os\n', encoding='utf-8')
        result = self.run_entry('--change', 'one-change', '--verify')
        data = json.loads(result.stdout)
        self.assertEqual(data['verification']['code_gate']['status'], 'FAIL')
        self.assertEqual(data['result'], 'FAIL')
        self.assertNotEqual(result.returncode, 0)

    def test_verify_runs_unit_tests_and_blocks_when_suite_missing(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        result = self.run_entry('--change', 'one-change', '--verify')
        data = json.loads(result.stdout)
        self.assertEqual(data['verification']['unit_tests']['status'], 'PASS')
        self.assertEqual(data['result'], 'PASS')
        (self.root / 'tests/test_lifecycle.py').write_text('raise SystemExit(1)\n', encoding='utf-8')
        failed = self.run_entry('--change', 'one-change', '--verify')
        data = json.loads(failed.stdout)
        self.assertEqual(data['verification']['unit_tests']['status'], 'FAIL')
        self.assertEqual(data['result'], 'FAIL')

    def test_delivery_status_reads_deployment_manifest_and_stays_conservative(self):
        self._write_cli([])
        result = self.run_entry()
        data = json.loads(result.stdout)
        self.assertEqual(data['delivery_status'], 'NOT_RUN')
        manifest = {
            'schema_version': 2,
            'workspace': str(self.root),
            'verification': {
                'new_process': 'PASS',
                'synthetic_mechanism': 'PASS',
                'project_rules_prompt_loading': 'PASS',
                'resume_path': 'PASS',
                'bounded_tools': 'PASS',
                'bounded_agent_handoff': 'PASS',
                'code_gate': 'PASS',
                'real_task_effectiveness': 'NOT_RUN',
            },
            'business_adoption': 'NOT_RUN',
        }
        (self.root / 'deployment.json').write_text(json.dumps(manifest), encoding='utf-8')
        data = json.loads(self.run_entry().stdout)
        self.assertEqual(data['delivery_status'], 'FAIL')
        self.assertEqual(data['business_adoption'], 'NOT_RUN')

    def test_cost_fields_are_null_when_unmeasured(self):
        self._write_cli([])
        data = json.loads(self.run_entry().stdout)
        self.assertIsNone(data['token_saving'])
        self.assertIsNone(data['cost_saving'])
        self.assertEqual(data['real_task_effectiveness'], 'NOT_RUN')

    def test_default_query_exposes_closeout_summary(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        result = self.run_entry('--change', 'one-change')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        closeout = data['closeout']
        self.assertEqual(closeout['change'], 'one-change')
        self.assertIn(closeout['acceptance'], ('PASS', 'FAIL'))
        self.assertIn(closeout['signoff'], ('PASS', 'FAIL', 'SKIP', 'NOT_RUN'))
        self.assertFalse(closeout['perf_declared'])
        self.assertFalse(closeout['acceptance_file'])
        self.assertIn('scripts/verify_acceptance.py', data['sources'])

    def test_default_query_exposes_all_verification_slots(self):
        self._write_cli([])
        data = json.loads(self.run_entry().stdout)
        expected = {
            'openspec_doctor',
            'strict_spec_validation',
            'project_rule_loading',
            'mechanism_smoke',
            'code_gate',
            'unit_tests',
        }
        self.assertTrue(expected.issubset(set(data['verification'])), sorted(data['verification']))
        self.assertTrue(all(row['status'] == 'NOT_RUN' for row in data['verification'].values()))

    def test_verify_human_output_is_compact_and_per_check(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--root', str(self.root), '--change', 'one-change', '--verify'],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('openspec_doctor：PASS', result.stdout)
        self.assertIn('strict_spec_validation：PASS', result.stdout)
        self.assertIn('project_rule_loading：PASS', result.stdout)
        self.assertNotIn('stdout', result.stdout)
        self.assertNotIn('"root"', result.stdout)

    def test_make_check_requires_change_selection_for_multiple_changes(self):
        fake_bin = self.root / 'make-bin'
        fake_bin.mkdir()
        openspec = fake_bin / 'openspec'
        openspec.write_text(
            '#!/usr/bin/env python3\n'
            'import json, sys\n'
            'if sys.argv[1:3] == ["list", "--json"]:\n'
            ' print(json.dumps({"changes":[{"name":"first"},{"name":"second"}]}))\n'
            'else: print(json.dumps({"ok":True}))\n',
            encoding='utf-8',
        )
        openspec.chmod(0o755)
        (self.root / 'scripts/verify_resume_path.py').write_text(
            '"""Stub that records the arguments it received."""\n\n'
            'import os\nimport sys\nfrom pathlib import Path\n\n'
            'Path(os.environ["VERIFY_MARKER"]).write_text(" ".join(sys.argv[1:]))\n',
            encoding='utf-8',
        )
        marker = self.root / 'selected.txt'
        env = self.env.copy()
        env['PATH'] = str(fake_bin) + os.pathsep + env['PATH']
        env['VERIFY_MARKER'] = str(marker)
        missing = subprocess.run(['make', 'check'], cwd=self.root, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)
        self.assertIn('Multiple active changes; pass CHANGE=<change-name>', missing.stderr)
        self.assertFalse(marker.exists())
        selected = subprocess.run(
            ['make', 'check', 'CHANGE=second'], cwd=self.root, env=env, capture_output=True, text=True, timeout=60
        )
        self.assertEqual(selected.returncode, 0, selected.stdout + selected.stderr)
        self.assertIn('--change second', marker.read_text(encoding='utf-8'))

    def test_human_output_shows_next_step(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--root', str(self.root)],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('变更状态：IDLE', result.stdout)
        self.assertIn('合成演练', result.stdout)
        self.assertIn('make status ARGS="--verify --smoke"', result.stdout)

    def test_make_status_json_stdout_is_parseable(self):
        env = self.env.copy()
        for name in ('MAKELEVEL', 'MAKEFLAGS', 'MFLAGS'):
            env.pop(name, None)  # 父 make 的递归标记会让子 make 往 stdout 打印目录行
        result = subprocess.run(
            ['make', 'status', 'ARGS=--json'], cwd=self.root, env=env, capture_output=True, text=True, timeout=30
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data['selection'], 'IDLE')

    def test_smoke_is_explicit_and_passes_selected_root(self):
        self._write_cli([('one-change', [('1.1', 'Inspect', False)])])
        # The synthetic smoke drives the real OpenSpec CLI, not the fake list/apply shim.
        env = self.env.copy()
        env['PATH'] = os.environ.get('PATH', '')
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                '--root',
                str(self.root),
                '--json',
                '--change',
                'one-change',
                '--verify',
                '--smoke',
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
        )
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('--root', data['verification']['mechanism_smoke']['command'])
        self.assertEqual(data['verification']['mechanism_smoke']['status'], 'PASS')

    def test_unknown_change_is_a_failure(self):
        result = self.run_entry('--change', 'missing-change')
        data = json.loads(result.stdout)
        self.assertEqual((result.returncode, data['result']), (1, 'FAIL'))


if __name__ == '__main__':
    unittest.main()
