"""Read current OpenSpec tasks without creating another task authority."""

from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import re
import subprocess
import sys


def read_cli(root, args):
    result = subprocess.run(['openspec', *args], cwd=root, text=True, capture_output=True, timeout=20)
    if result.returncode:
        raise RuntimeError(f'OpenSpec failed: {args}: {result.stderr}')
    return json.loads(result.stdout)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_file(value, parent):
    path = Path(value).resolve(strict=True)
    require(path.is_file() and path.is_relative_to(parent), f'File outside allowed source: {value}')
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(root, change=None, cli=read_cli):
    root = Path(root).resolve(strict=True)
    rules = checked_file(root / 'AGENTS.md', root)
    start = checked_file(root / 'START.md', root)
    config = checked_file(root / 'openspec/config.yaml', root)
    require('START.md' in rules.read_text() and 'openspec list --json' in rules.read_text(), 'Entry route missing')
    listed = cli(root, ['list', '--json'])
    require(Path(listed['root']['path']).resolve() == root, 'Unexpected OpenSpec root')
    changes_root = (root / 'openspec/changes').resolve(strict=True)
    require(changes_root.is_relative_to(root), 'Changes root escapes project')
    disk_names = set()
    for entry in changes_root.iterdir():
        if not entry.is_dir() or entry.name == 'archive':
            continue
        resolved = entry.resolve(strict=True)
        require(resolved.is_relative_to(changes_root), f'Change directory escapes project: {entry.name}')
        if (resolved / '.openspec.yaml').is_file():
            disk_names.add(entry.name)
    summaries = []
    source_files = {rules, start, config}
    verifier = Path(__file__).resolve()
    if verifier.is_relative_to(root):
        source_files.add(verifier)
    names = [item['name'] for item in listed['changes']]
    require(len(names) == len(set(names)), 'Duplicate change names')
    require(
        set(names) == disk_names,
        f'OpenSpec list and active change directories disagree: listed={sorted(names)}, directories={sorted(disk_names)}',
    )
    for item in listed['changes']:
        require(
            type(item['completedTasks']) is int and type(item['totalTasks']) is int,
            'Invalid list progress integer types',
        )
        require(0 <= item['completedTasks'] <= item['totalTasks'], 'Invalid list progress values')
    listed_progress = {item['name']: (item['completedTasks'], item['totalTasks']) for item in listed['changes']}
    require(all(name in listed_progress for name in names), 'List progress missing a change')
    require(change is None or change in names, f'Requested change not active: {change}')
    for name in names:
        require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name), f'Invalid change name: {name}')
        change_root = (changes_root / name).resolve(strict=True)
        require(change_root.is_dir() and change_root.is_relative_to(changes_root), 'Change escapes project')
        data = cli(root, ['instructions', 'apply', '--change', name, '--json'])
        require(Path(data['root']['path']).resolve() == root, 'Unexpected apply root')
        require(Path(data['changeDir']).resolve() == change_root, 'Unexpected change directory')
        require(data['state'] in ('ready', 'all_done'), f'Change is blocked: {name}')
        unavailable = data.get('unavailableTrackingFiles', [])
        require(
            isinstance(unavailable, list) and not unavailable, f'OpenSpec task tracking files are unavailable: {name}'
        )
        for paths in data['contextFiles'].values():
            for value in paths:
                source_files.add(checked_file(value, change_root))
        task_sources = [checked_file(value, change_root) for value in data['contextFiles'].get('tasks', [])]
        require(bool(task_sources), f'No task tracking source files: {name}')
        tasks = data['tasks']
        require(data.get('taskTrackingConfigured') is True and bool(tasks), f'No tracked tasks: {name}')
        progress_data = data['progress']
        require(
            isinstance(progress_data, dict)
            and all(type(progress_data.get(key)) is int for key in ('total', 'complete', 'remaining')),
            f'Invalid progress integer types: {name}',
        )
        require(
            progress_data['total'] >= 0
            and progress_data['complete'] >= 0
            and progress_data['remaining'] >= 0
            and progress_data['complete'] + progress_data['remaining'] == progress_data['total'],
            f'Invalid progress values: {name}',
        )
        cli_complete, cli_total = listed_progress[name]
        require(
            cli_total == len(tasks) and cli_complete == sum(task['done'] is True for task in tasks),
            f'Task coverage disagrees with list progress: {name}',
        )
        require(len({t['id'] for t in tasks}) == len(tasks), 'Duplicate task ids')
        locations = set()
        returned_tasks = {}
        for task in tasks:
            require(type(task['done']) is bool and type(task['line']) is int, 'Invalid task state or line')
            path = checked_file(task['sourcePath'], change_root)
            source_files.add(path)
            lines = path.read_text().splitlines()
            require(1 <= task['line'] <= len(lines), 'Invalid task line')
            marker = re.fullmatch(r'\s*-\s+\[([ xX])\]\s+(.+?)\s*', lines[task['line'] - 1])
            require(marker is not None and marker[2] == task['description'], 'Task source line differs')
            require((marker[1].lower() == 'x') == task['done'], 'Task source checkbox differs')
            location = (path, task['line'])
            require(location not in locations, 'Duplicate task locations')
            locations.add(location)
            returned_tasks[location] = (task['description'], task['done'])
        source_tasks = {}
        task_pattern = re.compile(r'\s*-\s+\[([ xX])\]\s+(.+?)\s*')
        for path in task_sources:
            for line_number, line in enumerate(path.read_text().splitlines(), 1):
                marker = task_pattern.fullmatch(line)
                if marker:
                    source_tasks[(path, line_number)] = (marker[2], marker[1].lower() == 'x')
        require(returned_tasks == source_tasks, f'OpenSpec tasks do not cover every source task: {name}')
        remaining = [task for task in tasks if not task['done']]
        progress = {'total': len(tasks), 'complete': len(tasks) - len(remaining), 'remaining': len(remaining)}
        require(data['progress'] == progress, 'Progress disagrees with tasks')
        require((data['state'] == 'all_done') == (not remaining), 'Apply state disagrees with tasks')
        next_task = remaining[0] if remaining else None
        summaries.append({'change': name, 'progress': progress, 'state': data['state'], 'next_task': next_task})
    selected = change or (names[0] if len(names) == 1 else None)
    current = next((row for row in summaries if row['change'] == selected), None)
    selection = (
        'IDLE'
        if not names
        else 'NEEDS_SELECTION'
        if current is None
        else 'ALL_DONE'
        if current['next_task'] is None
        else 'READY'
    )
    evidence = {
        'schema_version': 2,
        'at': datetime.now(timezone.utc).isoformat(),
        'result': 'BLOCKED' if selection == 'NEEDS_SELECTION' else 'PASS',
        'method': 'Approved AGENTS -> START -> real OpenSpec list/apply in fresh CLI processes',
        'workspace': str(root),
        'rules_sha256': digest(rules),
        'verifier_sha256': digest(Path(__file__).resolve()),
        'sources': {str(path.relative_to(root)): digest(path) for path in sorted(source_files)},
        'selection': selection,
        'selected_change': selected,
        'next_task': current['next_task'] if current else None,
        'nonempty_recovery': 'PASS' if selection in ('READY', 'ALL_DONE') else 'NOT_RUN',
        'changes': summaries,
        'active_names': sorted(names),
        'new_task_sources_created': 0,
        'limits': [
            'Tests deterministic reading, not LLM adherence or recovery quality',
            'No automatic per-turn task-plan injection',
            'No token, cache or billed-cost savings measured',
        ],
    }
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--change', help='Select one active change when several exist')
    parser.add_argument('--output', type=Path, help='Optional evidence file inside the project')
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        evidence = inspect(root, args.change)
        target = (args.output or root / 'evidence/resume-path.json').resolve()
        require(target.is_relative_to(root), 'Output escapes project')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n')
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({'result': 'FAIL', 'workspace': str(root), 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
    if evidence['result'] == 'PASS':
        print('接手路径核验通过', file=sys.stderr)
    return 2 if evidence['selection'] == 'NEEDS_SELECTION' else 0


if __name__ == '__main__':
    raise SystemExit(main())
