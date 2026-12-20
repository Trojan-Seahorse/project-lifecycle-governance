"""Check that every change scenario maps to an existing test and that a rollback is recorded."""

from pathlib import Path
import argparse
import importlib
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


def resolve_test(root, test_id):
    if not test_id.startswith('tests.'):
        return False, 'test id must start with tests.'
    parts = test_id.split('.')
    sys.path.insert(0, str(root))
    try:
        importlib.invalidate_caches()
        for cut in range(len(parts), 0, -1):
            module_name = '.'.join(parts[:cut])
            module_file = root / (module_name.replace('.', '/') + '.py')
            if not module_file.is_file():
                continue
            try:
                # module_name is limited to files under <root>/tests (checked above)
                # nosemgrep: python.lang.security.audit.non-literal-import.non-literal-import
                module = importlib.import_module(module_name)
            except ImportError:
                continue
            target = module
            for attr in parts[cut:]:
                target = getattr(target, attr)
            if callable(target):
                return True, None
            return False, 'target is not callable'
        return False, 'module is not importable'
    except (AttributeError, ValueError) as exc:
        return False, str(exc)
    finally:
        sys.path.remove(str(root))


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
    if not acceptance_path.is_file():
        return {'result': 'FAIL', 'change': change, 'problems': ['acceptance.json is missing']}
    try:
        data = json.loads(acceptance_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [f'acceptance.json is unreadable: {exc}']}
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
