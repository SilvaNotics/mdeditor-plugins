from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location('paper_options', ROOT / 'src/mdeditor_paper_pdf/options.py')
options = module_from_spec(SPEC)
SPEC.loader.exec_module(options)


class OptionTests(unittest.TestCase):
    def test_presets_resolve_layout_defaults(self):
        self.assertEqual(options.resolve_options({'layout': 'article'}, 'en')['bodySize'], '11pt')
        self.assertEqual(options.resolve_options({'layout': 'ieee'}, 'en')['paper'], 'Letter')
        self.assertEqual(options.resolve_options({'layout': 'thesis'}, 'zh-Hans')['firstLineIndent'], '2em')
        self.assertEqual(options.resolve_options({'layout': 'manuscript'}, 'en')['lineSpacing'], '2')

    def test_unknown_layout_and_out_of_range_values_fall_back(self):
        resolved = options.resolve_options({
            'layout': 'unknown', 'bodySize': '99', 'marginTop': -4,
            'pageNumberPosition': 'elsewhere',
        }, 'en')
        self.assertEqual(resolved['layout'], 'article')
        self.assertEqual(resolved['bodySize'], '11pt')
        self.assertEqual(resolved['marginTop'], '21mm')
        self.assertEqual(resolved['pageNumberPosition'], 'footer-right')

    def test_explicit_overrides_replace_preset_values(self):
        resolved = options.resolve_options({
            'layout': 'thesis', 'marginTop': 12, 'bodySize': '10',
            'lineSpacing': '1.15', 'paragraphSpacing': 'large',
            'firstLineIndent': 'none', 'numberHeadings': False,
        }, 'zh-Hans')
        self.assertEqual(resolved['marginTop'], '12mm')
        self.assertEqual(resolved['bodySize'], '10pt')
        self.assertEqual(resolved['lineSpacing'], '1.15')
        self.assertEqual(resolved['paragraphSpacing'], '.8em')
        self.assertEqual(resolved['firstLineIndent'], '0')
        self.assertFalse(resolved['numberHeadings'])

    def test_css_contains_only_normalized_values(self):
        css = options.option_css(options.resolve_options({
            'layout': 'manuscript', 'marginLeft': '30; color:red',
            'headingAlignment': 'center', 'columnRule': True,
        }, 'en'))
        self.assertIn('@page { size: A4; margin: 25mm 25mm 25mm 25mm; }', css)
        self.assertIn('body { font-size: 12pt; line-height: 2; }', css)
        self.assertNotIn('color:red', css)
        self.assertIn('main :is(h1, h2, h3, h4, h5, h6) { text-align: center; }', css)

    def test_manifest_exposes_professional_layout_fields(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
        fields = {item['id']: item for item in manifest['actions'][0]['options']}
        expected = {
            'marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'columnGap',
            'columnRule', 'bodySize', 'lineSpacing', 'paragraphSpacing',
            'firstLineIndent', 'bodyAlignment', 'headingAlignment',
            'numberHeadings', 'affiliations', 'corresponding', 'pageNumberPosition',
        }
        self.assertLessEqual(expected, fields.keys())
        self.assertIn('thesis', {item['value'] for item in fields['layout']['choices']})
        self.assertIn('manuscript', {item['value'] for item in fields['layout']['choices']})

    def test_font_css_selects_only_the_document_language(self):
        source = str(ROOT / 'src')
        before = set(sys.modules)
        sys.path.insert(0, source)
        try:
            from mdeditor_paper_pdf import layout
            zh = layout.font_css('zh-Hans')
            en = layout.font_css('en')
        finally:
            sys.path.remove(source)
            for name in set(sys.modules) - before:
                if name == 'mdeditor_paper_pdf' or name.startswith('mdeditor_paper_pdf.'):
                    del sys.modules[name]
        self.assertIn("font-family: 'Noto Serif SC'", zh)
        self.assertNotIn("font-family: 'Noto Serif JP'", zh)
        self.assertNotIn("font-family: 'Noto Sans SC'", zh)
        self.assertIn("font-family: 'STIX Two Text'", en)
        self.assertNotIn("font-family: 'Noto Serif SC'", en)


if __name__ == '__main__':
    unittest.main()
