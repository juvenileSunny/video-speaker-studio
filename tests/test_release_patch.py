"""Model-free tests for the versioned patch mechanism."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from apply_patch import apply_patch, safe_path
from build_release import allowed, write_zip


class ReleasePatchTests(unittest.TestCase):
    def make_patch(self, parent, original_version='0.1.0', target_version='0.1.1',
                   changes=None, removals=None):
        files = changes or {'VERSION': (target_version + '\n').encode(), 'app.py': b'print("new")\n'}
        manifest = {
            'format': 1, 'from_version': original_version, 'to_version': target_version,
            'files': {name: hashlib.sha256(content).hexdigest() for name, content in files.items()},
            'delete': removals or [],
        }
        path = parent / 'update.zip'
        entries = {'patch_manifest.json': json.dumps(manifest).encode()}
        entries.update({'files/' + name: content for name, content in files.items()})
        write_zip(path, entries)
        return path

    def test_applies_keeps_workspace_and_backs_up(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / 'VERSION').write_text('0.1.0\n')
            (p / 'app.py').write_text('print("old")\n')
            (p / 'workspace').mkdir()
            (p / 'workspace' / 'project.json').write_text('private local content')
            patch = self.make_patch(p)
            backup = apply_patch(patch, p)
            self.assertEqual((p / 'VERSION').read_text().strip(), '0.1.1')
            self.assertEqual((p / 'app.py').read_text(), 'print("new")\n')
            self.assertEqual((backup / 'app.py').read_text(), 'print("old")\n')
            self.assertEqual((p / 'workspace' / 'project.json').read_text(), 'private local content')

    def test_rejects_wrong_base_and_does_not_modify(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / 'VERSION').write_text('0.2.0\n')
            patch = self.make_patch(p)
            with self.assertRaises(ValueError):
                apply_patch(patch, p)
            self.assertEqual((p / 'VERSION').read_text().strip(), '0.2.0')

    def test_rejects_traversal(self):
        for path in ('../secret.txt', '/etc/passwd', 'workspace/audio.mp4', 'x\\bad.py', 'C:/temp/test.py'):
            self.assertFalse(safe_path(path), path)
        self.assertFalse(allowed('workspace/project.json'))
        self.assertFalse(allowed('../settings.py'))
        self.assertTrue(allowed('static/app.js'))

    def test_rejects_tampered_data(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / 'VERSION').write_text('0.1.0\n')
            patch = self.make_patch(p)
            entries = {}
            with ZipFile(patch, 'r') as z:
                entries = {k: z.read(k) for k in z.namelist()}
            entries['files/app.py'] = b'print("tampered")\n'
            write_zip(patch, entries)
            with self.assertRaises(ValueError):
                apply_patch(patch, p)
            self.assertEqual((p / 'VERSION').read_text().strip(), '0.1.0')


if __name__ == '__main__':
    unittest.main()
