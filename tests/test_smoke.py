"""Exercise the smoke writer from a relocated project root."""

from pathlib import Path
import ast
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/mechanism_smoke.py'


class SmokePortability(unittest.TestCase):
    def test_smoke_writes_selected_root_and_binds_verifier(self):
        tree = ast.parse(SCRIPT.read_text(encoding='utf-8'))
        fixed = [
            n.value
            for n in ast.walk(tree)
            if isinstance(n, ast.Constant)
            and isinstance(n.value, str)
            and n.value.startswith(('<workspace>/', '/hermes/'))
        ]
        self.assertFalse(fixed, 'Refusing to execute a smoke writer with a fixed host target')
        with tempfile.TemporaryDirectory(prefix='portable-smoke-') as folder:
            root = Path(folder)
            copied = root / 'scripts/mechanism_smoke.py'
            copied.parent.mkdir()
            shutil.copy2(SCRIPT, copied)
            proc = subprocess.run([sys.executable, str(copied)], cwd=root, text=True, capture_output=True, timeout=90)
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads((root / 'evidence/mechanism-smoke.json').read_text(encoding='utf-8'))
            self.assertEqual(data['result'], 'PASS')
            self.assertEqual(
                data['sources']['scripts/mechanism_smoke.py'], hashlib.sha256(copied.read_bytes()).hexdigest()
            )
            self.assertEqual(len(data['checks']), 6)
            self.assertTrue(all(data['checks'].values()))


if __name__ == '__main__':
    unittest.main()
