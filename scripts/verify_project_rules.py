"""Verify the approved project's AGENTS.md through Hermes' real prompt loader.

No model call is made. This checks discovery, scanning, full rendering and scope
in fresh Python processes, not whether an LLM follows the rules on every task.
"""

from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import sys
import argparse
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
PROBE = '''
import json
import sys
from pathlib import Path
from agent.context_file_sources import list_context_file_sources
from agent.prompt_builder import build_context_files_prompt
root = Path.cwd()
target = Path(sys.argv[1]).resolve()
text = target.read_text(encoding='utf-8')
sources = list_context_file_sources(cwd=str(root), skip_soul=True)
prompt = build_context_files_prompt(cwd=str(root), skip_soul=True)
lines = [line for line in text.splitlines() if line[:1].isdigit() and '. ' in line]
print(json.dumps({
    'cwd': str(root),
    'target_sources': [dict(path=s['path'], status=s['status'], loaded=s['loaded'])
                       for s in sources if Path(s['path']) == target],
    'full_text_in_prompt': text.strip() in prompt,
    'rules_in_prompt': sum(line in prompt for line in lines),
    'rules_total': len(lines),
    'prompt_contains_target_heading': (sys.argv[2] if len(sys.argv) > 2 else '') in prompt,
}, ensure_ascii=False))
'''


DEFAULT_EXPECTATIONS = {'title': '# 项目工程规范 · Agent 工作入口', 'rules': 6}


def expectations(root):
    expected = dict(DEFAULT_EXPECTATIONS)
    path = Path(root) / 'scaffold.json'
    if path.is_symlink() or (
        path.exists() and not path.resolve(strict=True).is_relative_to(Path(root).resolve(strict=True))
    ):
        raise ValueError('scaffold.json must be a regular file inside the project root')
    if path.is_file():
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('scaffold.json must be a JSON object')
        section = data.get('project_rules')
        if section is not None and not isinstance(section, dict):
            raise ValueError('scaffold.json project_rules must be an object')
        if isinstance(section, dict):
            for key in ('title', 'rules'):
                if key in section:
                    expected[key] = section[key]
    if (
        not isinstance(expected['title'], str)
        or not expected['title'].strip()
        or type(expected['rules']) is not int
        or expected['rules'] < 1
    ):
        raise ValueError('scaffold.json project_rules must provide a string title and a positive integer rules count')
    return expected


def probe(cwd, target, title):
    result = subprocess.run(
        [PYTHON, '-c', PROBE, str(target), title], cwd=cwd, capture_output=True, text=True, timeout=20
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def validate_probe_results(inside, outside, expected_rules=6):
    if not isinstance(inside, dict) or not isinstance(outside, dict):
        raise ValueError('Project rule prompt verification returned invalid results')
    sources = inside.get('target_sources')
    if not isinstance(sources, list) or len(sources) != 1:
        raise ValueError(f'Project rule source discovery failed: {inside}')
    if sources[0].get('status') != 'loaded':
        raise ValueError(f'Project rule source was not loaded: {inside}')
    if inside.get('full_text_in_prompt') is not True:
        raise ValueError(f'Project rules are missing from the prompt: {inside}')
    if inside.get('rules_total') != inside.get('rules_in_prompt') or inside.get('rules_total') != expected_rules:
        raise ValueError(f'Project rule prompt is incomplete: {inside}')
    if outside.get('target_sources') or outside.get('full_text_in_prompt') is not False:
        raise ValueError(f'Project rules leaked outside the workspace: {outside}')
    if outside.get('prompt_contains_target_heading') is not False:
        raise ValueError(f'Project rule heading leaked outside the workspace: {outside}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument(
        '--no-write', action='store_true', help='Run the prompt-loading check without writing an evidence receipt'
    )
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    target = (root / 'AGENTS.md').resolve(strict=True)
    expected = expectations(root)
    try:
        inside = probe(root, target, expected['title'])
        with tempfile.TemporaryDirectory(prefix='rules-negative-') as outside_dir:
            outside = probe(outside_dir, target, expected['title'])
    except RuntimeError as exc:
        if 'ModuleNotFoundError' in str(exc) or 'ImportError' in str(exc):
            print(
                json.dumps(
                    {'result': 'NOT_RUN', 'reason': 'Hermes prompt loader is unavailable on this host'},
                    ensure_ascii=False,
                )
            )
            return 2
        raise
    except (OSError, ValueError) as exc:
        print(json.dumps({'result': 'FAIL', 'problems': [str(exc)]}, ensure_ascii=False))
        return 1
    validate_probe_results(inside, outside, expected['rules'])
    report = {
        'schema_version': 1,
        'at': datetime.now(timezone.utc).isoformat(),
        'result': 'PASS',
        'target': str(target),
        'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
        'verifier_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'sources': {
            'AGENTS.md': hashlib.sha256(target.read_bytes()).hexdigest(),
            'scripts/verify_project_rules.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            **(
                {'scaffold.json': hashlib.sha256((root / 'scaffold.json').read_bytes()).hexdigest()}
                if (root / 'scaffold.json').is_file()
                else {}
            ),
        },
        'inside': inside,
        'outside': outside,
        'verification': 'Fresh-process Hermes project-context discovery and prompt rendering',
        'limits': [
            'Applies to new sessions whose working directory is this workspace',
            'Does not rebuild the prompt of the current conversation',
            'Does not prove model compliance, filesystem isolation or token savings',
        ],
    }
    if not args.no_write:
        try:
            evidence = root / 'evidence/project-rules-load.json'
            directory = evidence.parent
            if directory.is_symlink():
                raise ValueError('evidence must be a directory inside the project root')
            if evidence.is_symlink() or (evidence.exists() and not evidence.resolve(strict=True).is_relative_to(root)):
                raise ValueError('evidence/project-rules-load.json must be a regular file inside the project root')
            directory.mkdir(parents=True, exist_ok=True)
            evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        except (OSError, ValueError) as exc:
            print(json.dumps({'result': 'FAIL', 'problems': [str(exc)]}, ensure_ascii=False))
            return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
