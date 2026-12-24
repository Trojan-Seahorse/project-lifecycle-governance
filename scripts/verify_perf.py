"""Measure a declared performance budget for one change and write a perf receipt."""

from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import shlex
import shutil
import statistics
import subprocess
import tempfile
import time
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from change_lookup import find_change  # noqa: E402

try:
    import resource
except ImportError:  # Windows has no resource module
    resource = None

ROOT = Path(__file__).resolve().parents[1]
METRICS = ('wall_ms', 'max_rss_kb')
ENGINES = ('internal', 'hyperfine')


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(root, change_dir, data):
    problems = []
    if data.get('schema_version') != 1:
        problems.append('schema_version must be 1')
    command = data.get('command')
    if not isinstance(command, list) or not command or any(not isinstance(item, str) for item in command):
        problems.append('command must be a non-empty list of strings')
    repeats = data.get('repeats', 1)
    if isinstance(repeats, bool) or not isinstance(repeats, int) or not 1 <= repeats <= 20:
        problems.append('repeats must be an integer between 1 and 20')
    metric = data.get('metric', 'wall_ms')
    if metric not in METRICS:
        problems.append('metric must be one of: ' + ', '.join(METRICS))
    threshold = data.get('threshold')
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or threshold <= 0:
        problems.append('threshold must be a positive number')
    engine = data.get('engine', 'internal')
    if engine not in ENGINES:
        problems.append('engine must be one of: ' + ', '.join(ENGINES))
    sources = {}
    perf_path = change_dir / 'perf.json'
    sources[str(perf_path.relative_to(root))] = file_digest(perf_path)
    extra = data.get('sources', [])
    if not isinstance(extra, list) or any(not isinstance(item, str) for item in extra):
        problems.append('sources must be a list of relative paths')
        extra = []
    for relative in extra:
        candidate = Path(relative)
        if candidate.is_absolute() or '..' in candidate.parts:
            problems.append(f'source escapes project: {relative}')
            continue
        target = root / relative
        if target.is_symlink() or (target.exists() and not target.resolve(strict=True).is_relative_to(root)):
            problems.append(f'source escapes project: {relative}')
            continue
        if not target.is_file():
            problems.append(f'source is missing: {relative}')
            continue
        sources[relative] = file_digest(target)
    return problems, sources


def environment():
    load = list(os.getloadavg()) if hasattr(os, 'getloadavg') else None
    return {
        'python': platform.python_version(),
        'platform': platform.platform(),
        'machine': platform.machine(),
        'cpu_count': os.cpu_count(),
        'loadavg': load,
    }


def measure(root, command, repeats, metric):
    samples = []
    for _ in range(repeats):
        started = time.perf_counter()
        if metric == 'max_rss_kb':
            if resource is None:
                return None, 'max_rss_kb is unavailable on this platform'
            # RUSAGE_CHILDREN.ru_maxrss is a cumulative high-water mark across all
            # waited-for children, not the peak of this command. Spawn a dedicated
            # wrapper child and wait4 it to obtain this run's independent rusage.
            read_fd, write_fd = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(read_fd)
                try:
                    proc = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=600)
                    detail = (proc.stderr or proc.stdout or '').strip()[-400:]
                    os.write(write_fd, json.dumps({'returncode': proc.returncode, 'detail': detail}).encode('utf-8'))
                    os.close(write_fd)
                    os._exit(0)
                except BaseException:
                    os._exit(127)
            os.close(write_fd)
            chunks = []
            while True:
                chunk = os.read(read_fd, 4096)
                if not chunk:
                    break
                chunks.append(chunk)
            os.close(read_fd)
            _, status, usage = os.wait4(pid, 0)
            elapsed_ms = (time.perf_counter() - started) * 1000
            payload = b''.join(chunks)
            try:
                result = json.loads(payload.decode('utf-8'))
            except (UnicodeDecodeError, ValueError):
                detail = payload.decode('utf-8', 'replace').strip()[-400:]
                return None, f'measurement subprocess failed: {detail}'
            if os.WIFSIGNALED(status) or os.WEXITSTATUS(status) != 0:
                code = -os.WTERMSIG(status) if os.WIFSIGNALED(status) else os.WEXITSTATUS(status)
                return None, f'command exited with {code}: measurement subprocess failed'
            if result['returncode'] != 0:
                return None, f"command exited with {result['returncode']}: {result['detail']}"
            samples.append(usage.ru_maxrss)
        else:
            proc = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=600)
            elapsed_ms = (time.perf_counter() - started) * 1000
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or '').strip()[-400:]
                return None, f'command exited with {proc.returncode}: {detail}'
            samples.append(round(elapsed_ms, 3))
    return samples, None


def measure_hyperfine(root, command, repeats, metric):
    executable = shutil.which('hyperfine')
    if executable is None:
        return {'blocked': 'hyperfine is not installed'}
    proc_version = subprocess.run([executable, '--version'], capture_output=True, text=True, timeout=30)
    version_text = (proc_version.stdout or '').strip().splitlines()[0] if proc_version.stdout else 'unknown'
    command_string = ' '.join(shlex.quote(part) for part in command)
    with tempfile.TemporaryDirectory(prefix='perf-hf-') as tmp:
        export = Path(tmp) / 'hyperfine.json'
        proc = subprocess.run(
            [executable, '--runs', str(repeats), '--export-json', str(export), '--style', 'none', command_string],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=900,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or '').strip()[-400:]
            return {'failure': f'hyperfine exited with {proc.returncode}: {detail}', 'tool_version': version_text}
        try:
            payload = json.loads(export.read_text(encoding='utf-8'))
            result = payload['results'][0]
            summary = result['summary']
            if metric == 'max_rss_kb':
                samples = [round(item['memory_peak_resident']['value'] / 1024, 3) for item in result['measurements']]
                median = summary['memory_peak_resident']['median'] / 1024
            else:
                samples = [round(item['time_wall_clock']['value'] * 1000, 3) for item in result['measurements']]
                median = summary['time_wall_clock']['median'] * 1000
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            return {'failure': f'hyperfine output is unreadable: {exc}', 'tool_version': version_text}
    return {'samples': samples, 'median': round(median, 3), 'tool_version': version_text}


def check(root, change, write=True):
    root = Path(root).resolve(strict=True)
    try:
        change_dir = find_change(root, change)
    except ValueError as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [str(exc)]}
    perf_path = change_dir / 'perf.json'
    if perf_path.is_symlink() or (perf_path.exists() and not perf_path.resolve(strict=True).is_relative_to(root)):
        return {'result': 'FAIL', 'change': change, 'problems': ['perf.json symlink escapes project']}
    if not perf_path.is_file():
        return {'result': 'SKIP', 'change': change, 'problems': ['No perf.json; performance budget not declared']}
    try:
        data = json.loads(perf_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return {'result': 'FAIL', 'change': change, 'problems': [f'perf.json is unreadable: {exc}']}
    if not isinstance(data, dict):
        return {'result': 'FAIL', 'change': change, 'problems': ['perf.json must be an object']}
    problems, sources = validate(root, change_dir, data)
    if problems:
        return {'result': 'FAIL', 'change': change, 'problems': problems}
    command = data['command']
    repeats = data.get('repeats', 1)
    metric = data.get('metric', 'wall_ms')
    threshold = data['threshold']
    engine = data.get('engine', 'internal')
    tool_version = None
    if engine == 'hyperfine':
        measured = measure_hyperfine(root, command, repeats, metric)
        if measured.get('blocked'):
            return {'result': 'BLOCKED', 'change': change, 'problems': [measured['blocked']]}
        tool_version = measured.get('tool_version')
        samples = measured.get('samples')
        median = measured.get('median')
        failure = measured.get('failure')
    else:
        samples, failure = measure(root, command, repeats, metric)
        median = None
    report = {
        'schema_version': 1,
        'kind': 'perf-gate',
        'change': change,
        'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'metric': metric,
        'threshold': threshold,
        'repeats': repeats,
        'engine': engine,
        'command': command,
        'sources': sources,
        'environment': environment(),
        'limits': [
            'Single-host wall-clock measurement; not comparable across machines',
            'Measurement only; no automatic optimization is performed',
        ],
    }
    if engine == 'hyperfine':
        report['tool_version'] = tool_version
        report['limits'].append(
            'hyperfine engine: command string is shell-quoted with shlex (POSIX); verified on Linux only'
        )
    if failure is not None:
        report.update({'result': 'FAIL', 'problems': [failure], 'samples': [], 'median': None})
    else:
        if median is None:
            median = round(float(statistics.median(samples)), 3)
        report.update(
            {
                'result': 'PASS' if median <= threshold else 'FAIL',
                'samples': samples,
                'median': median,
                'problems': [] if median <= threshold else [f'median {median} exceeds threshold {threshold}'],
            }
        )
    if write:
        receipt = root / 'evidence' / 'perf.json'
        evidence = receipt.parent
        if evidence.is_symlink() or (evidence.exists() and not evidence.resolve(strict=True).is_relative_to(root)):
            raise ValueError('evidence must be a directory inside the project root')
        if receipt.is_symlink():
            raise ValueError('evidence/perf.json must be a regular file inside the project root')
        evidence.mkdir(exist_ok=True)
        receipt.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--change', required=True)
    parser.add_argument('--no-write', action='store_true')
    args = parser.parse_args()
    try:
        report = check(args.root, args.change, write=not args.no_write)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(json.dumps({'result': 'FAIL', 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False))
    if report['result'] in ('PASS', 'SKIP'):
        return 0
    return 2 if report['result'] in ('BLOCKED', 'NOT_RUN') else 1


if __name__ == '__main__':
    raise SystemExit(main())
