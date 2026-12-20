"""导出有固定内容清单的源码包，不复制宿主部署状态或运行收据。"""

from pathlib import Path
import argparse
import hashlib
import io
import json
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'lifecycle-governance'


def export_bundle(root, output):
    root = Path(root).resolve(strict=True)
    output = Path(output).resolve()
    required = (
        'AGENTS.md',
        'README.md',
        'LICENSE',
        'START.md',
        'Makefile',
        'justfile',
        'gates.json',
        'scaffold.json',
        'PORTABLE.md',
        'openspec/config.yaml',
        'ruff.toml',
    )
    paths = {root / name for name in required}
    for directory, pattern in (
        ('scripts', '*.py'),
        ('tests', '*.py'),
        ('openspec/specs', '*.md'),
        ('openspec/changes', '*.md'),
        ('openspec/changes', '*.yaml'),
        ('docs', '*.md'),
        ('docs/templates', '*.md'),
        ('docs/templates', '*.json'),
    ):
        paths.update((root / directory).rglob(pattern))
    files = {}
    for path in sorted(paths):
        resolved = path.resolve(strict=True)
        if path.is_symlink() or not resolved.is_relative_to(root) or not path.is_file():
            raise ValueError(f'非项目内普通文件: {path.name}')
        relative = path.relative_to(root).as_posix()
        if '__pycache__' in path.parts:
            continue
        files[relative] = path.read_bytes()
    manifest = {
        'schema_version': 1,
        'scope': '源码与规格；非安装器，不携带宿主运行状态',
        'openspec_version': '2.4.1',
        'excluded': ['deployment.json', 'evidence/', 'credentials', 'databases', 'caches', '.ruff_cache'],
        'files': [
            {'path': name, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
            for name, content in sorted(files.items())
        ],
    }
    files['bundle-manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output, 'w:gz') as archive:
        for name, content in sorted(files.items()):
            info = tarfile.TarInfo(f'{PREFIX}/{name}')
            info.size = len(content)
            info.mode = 0o644
            info.mtime = 0
            archive.addfile(info, io.BytesIO(content))
    return {
        'result': 'PASS',
        'output': str(output),
        'files': len(manifest['files']),
        'sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = export_bundle(args.root, args.output)
    except (OSError, ValueError, tarfile.TarError) as exc:
        print(json.dumps({'result': 'FAIL', 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
