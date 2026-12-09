import json
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from zipfile import ZipFile

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parent


class PackageLayoutTests(unittest.TestCase):
    def test_versions_are_synchronized_for_release(self):
        manifest = json.loads((PLUGIN / 'manifest.json').read_text(encoding='utf-8'))
        with (PLUGIN / 'pyproject.toml').open('rb') as stream:
            project = tomllib.load(stream)['project']
        self.assertEqual(manifest['version'], '0.2.2')
        self.assertEqual(project['version'], manifest['version'])

    def test_font_binaries_are_generated_assets_not_source_files(self):
        self.assertFalse(list((PLUGIN / 'fonts' / 'font-files').glob('*.woff2')))
        self.assertFalse((PLUGIN / 'STIXTwoMath.woff2').exists())
        self.assertTrue((PLUGIN / 'fonts' / 'assets.lock.json').is_file())

    def test_redundant_cjk_sans_families_are_removed(self):
        for name in ('NotoSansSC.css', 'NotoSansTC.css', 'NotoSansJP.css', 'NotoSansKR.css'):
            self.assertFalse((PLUGIN / 'fonts' / name).exists(), name)
        references = set()
        for stylesheet in (PLUGIN / 'fonts').glob('*.css'):
            references.update(re.findall(
                r'url\(font-files/([a-f0-9]{64}\.woff2)\)',
                stylesheet.read_text(encoding='utf-8')))
        assets = json.loads((PLUGIN / 'fonts' / 'assets.lock.json').read_text(encoding='utf-8'))
        self.assertEqual(
            set(assets) - {'STIXTwoMath.woff2'},
            {reference.removesuffix('.woff2') for reference in references},
        )

    def test_build_outputs_a_self_contained_plugin_archive(self):
        self.assertTrue((PLUGIN / 'pyproject.toml').is_file())
        self.assertTrue((PLUGIN / 'src').is_dir())
        self.assertFalse((PLUGIN / 'requirements.txt').exists())
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            result = subprocess.run(
                [sys.executable, '-I', str(REPO / 'tools' / 'build-plugin.py'), 'paper-pdf', '--output', str(output)],
                cwd=REPO, text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            archive = output / 'io.mdeditor.paper-pdf-0.2.2.zip'
            self.assertTrue(archive.is_file())
            self.assertLess(archive.stat().st_size, 18 * 1024 * 1024)
            with ZipFile(archive) as bundle:
                names = set(bundle.namelist())
                self.assertIn('entry.py', names)
                self.assertIn('manifest.json', names)
                self.assertIn('pyproject.toml', names)
                self.assertIn('requirements.lock', names)
                self.assertIn('fonts/assets.lock.json', names)
                self.assertIn('src/mdeditor_paper_pdf/layout.py', names)
                self.assertIn('fonts/assets.lock.json', names)
                self.assertTrue(any(name == 'fonts/font-files' or name.startswith('fonts/font-files/') for name in names))
                font_names = {
                    name.removeprefix('fonts/font-files/').removesuffix('.woff2')
                    for name in names if name.startswith('fonts/font-files/') and name.endswith('.woff2')
                }
                assets = json.loads(bundle.read('fonts/assets.lock.json'))
                self.assertEqual(font_names, set(assets) - {'STIXTwoMath.woff2'})
                self.assertNotIn('tests/test_paper.py', names)
                self.assertFalse(any('.egg-info/' in name for name in names))
                self.assertFalse(any('/.venv/' in f or f.startswith('.venv/') for f in names))
                self.assertFalse(any('__pycache__' in f for f in names))
                manifest = json.loads(bundle.read('manifest.json'))
                self.assertEqual(manifest['version'], '0.2.2')
                self.assertIn(b'playwright==1.65.3', bundle.read('requirements.lock'))
                for key, asset in assets.items():
                    filename = 'STIXTwoMath.woff2' if key == 'STIXTwoMath.woff2' else f'fonts/font-files/{key}.woff2'
                    self.assertEqual(hashlib.sha256(bundle.read(filename)).hexdigest(), asset['sha256'], filename)


if __name__ == '__main__':
    unittest.main()
