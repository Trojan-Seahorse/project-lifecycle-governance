"""Check that every change scenario maps to an existing test and that a rollback is recorded."""

from pathlib import Path
import argparse
import ast
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from change_lookup import find_change  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RISK_TRIGGERS = ('irreversible', 'release', 'security', 'external_cost', 'unknown')
REQUIREMENT = re.compile(r'^### Requirement:\s*(.+?)\s*$', re.M)
SCENARIO = re.compile(r'^#### Scenario:\s*(.+?)\s*$', re.M)


def parse_scenarios(change_dir):
    pairs = []
    for spec in sorted((change_dir / 'specs').rglob('*.md')):
        text = spec.read_text(encoding='utf-8')
        requirements = list(REQUIREMENT.finditer(text))
        for index, match in enumerate(requirements):
            requirement = match.group(1)
            end = requirements[index + 1].start() if index + 1 < len(requirements) else len(text)
            block = text[match.end() : end]
            for scenario in SCENARIO.findall(block):
                pairs.append((requirement, scenario))
    return pairs


def _has_assertion(node):
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            func = child.func
            name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else '')
            if name.startswith('assert') or name.startswith('fail'):
                return True
        if isinstance(child, ast.Assert):
            return True
        if isinstance(child, ast.Raise):
            return True
    return False


def _check_test_body(root, test_id, target):
    parts = test_id.split('.')
    module_file = root / ('.'.join(parts[:2]).replace('.', '/') + '.py')
    if (
        not module_file.is_file()
        or module_file.is_symlink()
        or not module_file.resolve(strict=True).is_relative_to(root)
    ):
        return True, None
    try:
        tree = ast.parse(module_file.read_text(encoding='utf-8'))
    except (OSError, SyntaxError) as exc:
        return False, f'test module is unreadable: {exc}'
    name = parts[-1]
    if len(parts) >= 4:
        cls = next((node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == parts[2]), None)
        node = (
            next((item for item in cls.body if isinstance(item, ast.FunctionDef) and item.name == name), None)
            if cls
            else None
        )
    else:
        node = next((item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == name), None)
    if node is None:
        return True, None
    if not name.startswith('test_'):
        return False, 'target is not a test_ function'
    if not _has_assertion(node):
        return False, 'test target has no assertions'
    return True, None


def resolve_test(root, test_id):
    """Resolve a test target statically; never import test modules during a check."""
    if not test_id.startswith('tests.'):
        return False, 'test id must start with tests.'
    parts = test_id.split('.')
    if len(parts) < 3 or parts[1].startswith('_') or '..' in parts:
        return False, 'invalid test id'
    module_file = root / ('.'.join(parts[:2]).replace('.', '/') + '.py')
    if not module_file.is_file():
        return False, 'module is not importable'
    if module_file.is_symlink() or not module_file.resolve(strict=True).is_relative_to(root):
        return False, 'test module escapes project'
    try:
        tree = ast.parse(module_file.read_text(encoding='utf-8'))
    except (OSError, SyntaxError) as exc:
        return False, f'test module is unreadable: {exc}'
    defined = set()
    cls = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        if isinstance(node, ast.ClassDef) and node.name == parts[2]:
            cls = node
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    defined.add(target.id)
    if parts[2] not in defined:
        return False, 'target is not defined in test module'
    if len(parts) == 4 and cls is not None:
        methods = {item.name for item in cls.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}
        if parts[3] not in methods:
            return False, 'target is not defined in test class'
    return _check_test_body(root, test_id, None)


def check(root, change):
    root = Path(root).resolve(strict=True)
    try:
        change_dir = find_change(root, change)
    except ValueError as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [str(exc)]}
    scenarios = parse_scenarios(change_dir)
    problems = []
    if not scenarios:
        problems.append('delta spec has no scenarios')
    acceptance_path = change_dir / 'acceptance.json'
    if acceptance_path.is_symlink() or (
        acceptance_path.exists() and not acceptance_path.resolve(strict=True).is_relative_to(root)
    ):
        return {'result': 'FAIL', 'change': change, 'problems': ['acceptance.json symlink escapes project']}
    if not acceptance_path.is_file():
        return {'result': 'FAIL', 'change': change, 'problems': ['acceptance.json is missing']}
    try:
        data = json.loads(acceptance_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [f'acceptance.json is unreadable: {exc}']}
    if not isinstance(data, dict):
        return {'result': 'FAIL', 'change': change, 'problems': ['acceptance.json must be an object']}
    if data.get('schema_version') != 1:
        problems.append('schema_version must be 1')
    if data.get('change') != change:
        problems.append('change name differs')
    rollback = data.get('rollback')
    if not isinstance(rollback, str) or not rollback.strip():
        problems.append('rollback is missing')
    if 'risk_triggers' in data:
        triggers = data.get('risk_triggers')
        if not isinstance(triggers, list) or any(item not in RISK_TRIGGERS for item in triggers):
            problems.append('risk_triggers must be a list of: ' + ', '.join(RISK_TRIGGERS))
    clauses = data.get('clauses')
    if not isinstance(clauses, list) or not clauses:
        problems.append('clauses must be a non-empty list')
        clauses = []
    known = set(scenarios)
    mapped = set()
    for index, clause in enumerate(clauses):
        if not isinstance(clause, dict):
            problems.append(f'clause {index} is not an object')
            continue
        requirement, scenario = clause.get('requirement'), clause.get('scenario')
        test_id = clause.get('test')
        if not all(isinstance(value, str) and value for value in (requirement, scenario, test_id)):
            problems.append(f'clause {index} lacks requirement/scenario/test')
            continue
        key = (requirement, scenario)
        if key not in known:
            problems.append(f'unknown scenario: {requirement} / {scenario}')
            continue
        mapped.add(key)
        ok, error = resolve_test(root, test_id)
        if not ok:
            problems.append(f'test not found for {scenario}: {test_id} ({error})')
    for requirement, scenario in scenarios:
        if (requirement, scenario) not in mapped:
            problems.append(f'unmapped scenario: {requirement} / {scenario}')
    return {
        'result': 'PASS' if not problems else 'FAIL',
        'change': change,
        'scenarios': len(scenarios),
        'mapped': len(mapped),
        'problems': problems,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--change', required=True)
    args = parser.parse_args()
    try:
        report = check(args.root, args.change)
    except (OSError, ValueError) as exc:
        print(json.dumps({'result': 'FAIL', 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
