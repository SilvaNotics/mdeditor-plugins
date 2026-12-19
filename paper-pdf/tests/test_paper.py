from contextlib import closing
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import unicodedata
from unittest.mock import patch

ROOT = Path(os.environ.get('MDEDITOR_PAPER_PDF_ROOT', Path(__file__).resolve().parents[1]))


class PaperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.source = self.dir / '中文 sample.md'
        self.pdf = self.dir / 'output.pdf'
        self.source.write_text(r'''---
title: 中文排版 · Research paper
authors: [Alice, 王明]
abstract: Abstract text
keywords: [PDF, 中文]
---

# Methods

The inline formula $x^2 + y^2$ has readable math.

$$
\frac{1}{2}
$$

| Metric | Value |
| --- | ---: |
| Score | 95 |

A reference[^q].

[^q]: An endnote.

![Remote image](http://127.0.0.1:1/a.png)

''' + '\n\n'.join(f'Paragraph {i:03d}. ' + 'Research text with selectable characters. ' * 13 for i in range(42)), encoding='utf-8')

    def call(self, operation, source_dir=None, **extra):
        request = {'apiVersion': 1, 'action': 'export', 'operation': operation,
                   'input': {'name': self.source.name, 'path': str(self.source),
                             'sourceDir': str(source_dir or self.dir)},
                   'options': {}, **extra}
        result = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(ROOT / 'entry.py')],
                                input=json.dumps(request) + '\n', text=True, encoding='utf-8',
                                capture_output=True, timeout=100)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        message = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(message['type'], 'result', message)
        return message['data']

    def test_title_settings_and_chinese_math_paragraph_print_to_pdf(self):
        import pypdfium2 as pdfium
        from pypdfium2 import raw

        self.source.write_text(r"""# 微分中值定理习题

## 一、中值定理

由 $0<f(x)<1$ 得 $$F(0)=f(0)>0,\qquad F(1)=f(1)-1<0.$$函数连续，存在 $\xi\in(0,1)$。

把方程左端看成某个函数的导数，令 $F(x)=a_0x+\frac{a_1}{2}x^2+\cdots+\frac{a_n}{n+1}x^{n+1}$。
""", encoding='utf-8')
        self.call('run', output=str(self.pdf), options={
            'title': 'Title first\nTitle second', 'titleSize': 31,
            'titleAlignment': 'end', 'titleWeight': 'regular', 'language': 'zh-Hans',
        })
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page, closing(page.get_textpage()) as text:
            contents = text.get_text_bounded()
            self.assertIn('函数连续，存在', ''.join(contents.split()))
            self.assertIn('ξ', unicodedata.normalize('NFKC', contents))
            self.assertNotIn('$', contents)
            self.assertNotIn(r'\xi', contents)
            self.assertIn('Title first\r\nTitle second', contents)
            titles = [i for i in range(text.count_chars()) if raw.FPDFText_GetUnicode(text.raw, i) == ord('T')]
            self.assertEqual(len(titles), 2)
            for index in titles:
                box = text.get_charbox(index)
                matrix = raw.FS_MATRIX()
                self.assertTrue(raw.FPDFText_GetMatrix(text.raw, index, ctypes.byref(matrix)))
                # Chromium prints in CSS px with a page transform of 0.75 pt / px.
                size = raw.FPDFText_GetFontSize(text.raw, index) * matrix.a
                self.assertGreater(box[0], page.get_width() / 2)
                self.assertAlmostEqual(size, 31, delta=.5)
            self.assertGreater(text.get_charbox(titles[0])[1], text.get_charbox(titles[1])[1] + 25)
        self.assertRegex(self.pdf.read_bytes(), rb'/BaseFont /[^\s/]*STIXTwoMath')

    def test_run_uses_system_browser_without_managed_chromium(self):
        self.source.write_text('# System browser\n\nPDF export without a managed browser download.', encoding='utf-8')
        browsers = self.dir / 'empty-browsers'
        browsers.mkdir()
        with patch.dict(os.environ, {'PLAYWRIGHT_BROWSERS_PATH': str(browsers)}):
            self.call('run', output=str(self.pdf))
        self.assertTrue(self.pdf.is_file())
        self.assertGreater(self.pdf.stat().st_size, 1000)

    def test_launch_browser_tries_system_edge_then_chrome(self):
        from importlib.util import module_from_spec, spec_from_file_location
        from playwright.sync_api import Error as PlaywrightError

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        attempts = []

        class Chromium:
            def launch(self, **options):
                attempts.append(options['channel'])
                if options['channel'] != 'chrome':
                    raise PlaywrightError('not installed')
                return 'browser'

        class Playwright:
            chromium = Chromium()

        self.assertEqual(paper.launch_browser(Playwright()), 'browser')
        self.assertEqual(attempts, ['msedge', 'chrome'])

        class Missing:
            def launch(self, **options):
                raise PlaywrightError('missing')

        class NoBrowser:
            chromium = Missing()

        with self.assertRaisesRegex(RuntimeError, 'Microsoft Edge or Google Chrome'):
            paper.launch_browser(NoBrowser())

    def test_warning_budget_matches_the_plugin_protocol(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        from mdeditor_paper_pdf import pdf
        warnings = ['Skipped image'] * 50
        pdf.add_warning(warnings, 'One more warning')
        self.assertEqual(len(warnings), 50)
        room = ['Skipped image'] * 49
        pdf.add_warning(room, 'One more warning')
        self.assertEqual(room[-1], 'One more warning')

    def test_simsun_title_styles_change_printed_glyphs(self):
        from PIL import ImageChops
        import pypdfium2 as pdfium

        title = '局部曲率约束下的传感器序列重建'
        self.source.write_text(f'# {title}\n\n这是本文的研究方法。', encoding='utf-8')
        images = {}
        for weight, italic in (('regular', False), ('bold', False), ('regular', True), ('bold', True)):
            self.call('run', output=str(self.pdf), options={
                'titleFont': 'serif', 'titleSize': 28, 'titleWeight': weight, 'titleItalic': italic,
                'layout': 'ieee', 'language': 'zh-Hans',
            })
            if (weight, italic) == ('regular', False) and b'SimSun' not in self.pdf.read_bytes():
                self.skipTest('SimSun is unavailable')
            with (pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page,
                  closing(page.get_textpage()) as text, closing(page.render(scale=2)) as bitmap):
                self.assertIn(title, text.get_text_bounded())
                images[weight, italic] = bitmap.to_pil().convert('L').crop((95, 117, 1120, 188))
        for weight in ('regular', 'bold'):
            changed = ImageChops.difference(images[weight, False], images[weight, True])
            self.assertIsNotNone(changed.getbbox(), f'{weight} title should slant')
        regular_ink = sum(images['regular', False].histogram()[:128])
        bold_ink = sum(images['bold', False].histogram()[:128])
        self.assertGreater(bold_ink, 1.1 * regular_ink)

    def test_inline_markdown_and_title_slant_survive_print_layout(self):
        from importlib.util import module_from_spec, spec_from_file_location
        from playwright.sync_api import sync_playwright

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('''# **定理**与 *Proof*

正文 **粗体 Bold**、*斜体 Italic*、***粗斜体 Both*** 和 ***`x`***。

- [Reference](https://example.org)
- ~~Revised~~
''', encoding='utf-8')
        request = {'input': {'name': self.source.name, 'path': str(self.source)},
                   'options': {'titleWeight': 'regular'}}
        with sync_playwright() as pw, paper.launch_browser(pw) as browser:
            page = browser.new_page()
            page.emulate_media(media='print')
            page.set_content(paper.html_document(request)[0])
            self.assertEqual(page.locator('header h1').inner_text(), '定理与 Proof')
            self.assertEqual(page.locator('header h1 strong').inner_text(), '定理')
            self.assertEqual(page.locator('header h1 em').inner_text(), 'Proof')
            self.assertEqual(page.locator('main li a').inner_text(), 'Reference')
            self.assertEqual(page.locator('main li s').inner_text(), 'Revised')
            for selector, weight, slant in (
                ('main p strong', '700', 'normal'),
                ('main p em', '400', 'italic'),
                ('main p em strong', '700', 'italic'),
                ('main p code', '700', 'italic'),
            ):
                self.assertEqual(page.locator(selector).first.evaluate(
                    'n => [getComputedStyle(n).fontWeight, getComputedStyle(n).fontStyle]'), [weight, slant])
            request['options'] = {'title': 'Vector **methods**\n<script>literal</script>',
                                  'subtitle': 'A *controlled* comparison',
                                  'titleWeight': 'bold', 'titleItalic': True}
            page.set_content(paper.html_document(request)[0])
            heading = page.locator('header h1')
            self.assertEqual(heading.inner_text(), 'Vector methods\n<script>literal</script>')
            self.assertEqual(heading.locator('script').count(), 0)
            self.assertEqual(page.locator('header .subtitle em').inner_text(), 'controlled')
            self.assertLess(page.locator('header .subtitle').evaluate('n => parseFloat(getComputedStyle(n).fontSize)'),
                            heading.evaluate('n => parseFloat(getComputedStyle(n).fontSize)'))
            self.assertEqual(heading.evaluate(
                'n => [getComputedStyle(n).fontWeight, getComputedStyle(n).fontStyle]'), ['700', 'italic'])

    def test_display_math_interrupts_prose_without_eating_adjacent_lines(self):
        from importlib.util import module_from_spec, spec_from_file_location
        from playwright.sync_api import sync_playwright

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text(r'''# 微分中值定理习题

## 一、中值定理

令 $F(x)=f(x)-x$。由 $0<f(x)<1$ 得
$$F(0)>0,\qquad F(1)<0.$$
于是 $F$ 在区间上有零点。
$$F'(x)
=f'(x)-1.$$
连续公式如下。
$$a=1$$
$$b=2$$
其中 $a+b=3$，且 $$a+b=3$$ 也可行内显示。

> 证明 $f$ 连续。
> $$f(x)=x$$
> 因此结论成立。

- 同理有
  $$g(x)=x$$
  故结论成立。

```markdown
$$literal$$
```
''', encoding='utf-8')
        request = {'input': {'name': self.source.name, 'path': str(self.source)}, 'options': {}}
        with sync_playwright() as pw, paper.launch_browser(pw) as browser:
            page = browser.new_page()
            page.emulate_media(media='print')
            page.set_content(paper.html_document(request)[0])
            self.assertEqual(page.locator('main .math.block > math[display="block"]').count(), 6)
            self.assertEqual(page.locator('main > .math.block + p').count(), 3)
            self.assertEqual(page.locator('blockquote .math.block, li .math.block').count(), 2)
            self.assertEqual(page.locator('pre').inner_text().strip(), '$$literal$$')
            self.assertIn('于是', page.locator('main > p').nth(1).inner_text())
            self.assertEqual(page.locator('main .math.inline > math[display="inline"]').count(), 6)
            self.assertIn('SimHei', page.locator('header h1').evaluate('n => getComputedStyle(n).fontFamily'))
            self.assertIn('SimSun', page.locator('main > p').first.evaluate('n => getComputedStyle(n).fontFamily'))
            self.assertEqual(page.locator('main').evaluate('n => getComputedStyle(n).textAlign'), 'start')
            self.assertEqual(page.locator('header').evaluate('n => getComputedStyle(n).borderBottomStyle'), 'solid')
            self.assertEqual(page.locator('main > p:has(+ .math.block)').first.evaluate(
                'n => getComputedStyle(n).breakAfter'), 'avoid')

    def test_ieee_near_column_width_equation_stays_centered_in_column(self):
        import pypdfium2 as pdfium

        self.source.write_text(r"""# Measurement precision

$$111=\sqrt{\frac{1}{|M|}\sum_{i\in M}(x_i-z_i)^2},\qquad B=\left|\max_i x_i-\max_i z_i\right|+999$$

""" + ('Measurement errors were recorded at each sample point.\n\n' * 30), encoding='utf-8')
        self.call('run', output=str(self.pdf), options={'layout': 'ieee'})
        with (pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page,
              closing(page.get_textpage()) as text):
            def marker_box(marker):
                with closing(text.search(marker)) as search:
                    match = search.get_next()
                self.assertIsNotNone(match, marker)
                start, count = match
                return text.get_charbox(start)[0], text.get_charbox(start + count - 1)[2]

            left, _ = marker_box('111')
            _, right = marker_box('999')
            # First column is between the 18 mm page margin and the 6 mm gutter.
            column_left = 18 * 72 / 25.4
            column_right = page.get_width() / 2 - 3 * 72 / 25.4
            self.assertGreaterEqual(left, column_left - 1)
            self.assertLessEqual(right, column_right + 1)
            self.assertAlmostEqual((left + right) / 2, (column_left + column_right) / 2, delta=2)

    def test_subtitle_is_optional_and_keeps_inline_typography(self):
        self.source.write_text('---\ntitle: Experimental paper\nsubtitle: A *controlled* comparison\n---\n\n## Methods\n', encoding='utf-8')
        self.assertEqual(self.call('prepare')['defaults']['subtitle'], 'A *controlled* comparison')

    def test_prepare_infers_document_language_without_using_app_locale(self):
        for source, language in (
            ('English paper with formula $x=0$.', 'en'),
            ('这是含有行内公式 $x=0$ 的中文正文。', 'zh-Hans'),
            ('日本語の本文です。', 'ja'),
            ('한국어 논문의 본문입니다.', 'ko'),
            ('هذا نص البحث باللغة العربية.', 'ar'),
            ('Это текст научной статьи.', 'ru'),
            ('---\nlang: zh-TW\n---\n這是論文的內文。', 'zh-Hant'),
        ):
            with self.subTest(language=language):
                self.source.write_text(source, encoding='utf-8')
                self.assertEqual(self.call('prepare', locale='zh')['defaults']['language'], language)

    def test_front_matter_provides_defaults_without_touching_input(self):
        before = self.source.read_bytes()
        values = self.call('prepare')['defaults']
        self.assertEqual(values['title'], '中文排版 · Research paper')
        self.assertEqual(values['authors'], 'Alice, 王明')
        self.assertEqual(self.source.read_bytes(), before)

    def test_long_chained_equation_is_split_into_aligned_rows(self):
        from importlib.util import module_from_spec, spec_from_file_location
        from playwright.sync_api import sync_playwright

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        import sys
        sys.path.insert(0, str(ROOT / 'src'))
        from mdeditor_paper_pdf.markdown import align_long_equation
        grouped = (r"f(x)=\begin{cases}x^2 & x\ge0\\-x & x<0\end{cases},\quad A=\begin{pmatrix}1&0\\0&1\end{pmatrix},\quad "
                   + ' + '.join(f'x_{{{i}}}' for i in range(12)))
        self.assertGreater(len(grouped), 110)
        self.assertEqual(align_long_equation(grouped), grouped)
        self.source.write_text(r"""# 曲率计算

$$
3\rho\frac{d^2\rho}{ds^2}-\left(\frac{d\rho}{ds}\right)^2
=3\cdot\frac12(4x+1)^{3/2}\cdot\frac{6}{\sqrt{4x+1}}-36x
=9(4x+1)-36x=9
$$
""", encoding='utf-8')
        request = {'input': {'name': self.source.name, 'path': str(self.source)},
                   'options': {'layout': 'ieee'}}
        with sync_playwright() as pw, paper.launch_browser(pw) as browser:
            page = browser.new_page()
            page.emulate_media(media='print')
            page.set_content(paper.html_document(request)[0])
            equation = page.locator('main .math.block > math')
            self.assertEqual(equation.locator('mtable mtr').count(), 3)
            self.assertLess(equation.evaluate('n => n.getBoundingClientRect().width'), 330)
            paper.fit_formulas(page)
            self.assertEqual(page.locator('.math.block').evaluate('n => n.style.columnSpan'), '')

    def test_wide_math_keeps_opening_content_on_first_page(self):
        import pypdfium2 as pdfium

        polynomial = ' + '.join(fr'a_{{{i}}}x^{{{i}}}' for i in range(16)) + '=98765'
        derivations = '\n\n'.join(
            f'### Derivation {i + 1}\n\nA wide equation follows.\n\n$$\n{polynomial}\n$$'
            for i in range(24)
        )
        self.source.write_text('# Wide formula layout\n\n## Methods\n\n'
                               + 'Opening body text must stay on page one.\n\n' + derivations,
                               encoding='utf-8')
        result = self.call('run', output=str(self.pdf), options={'layout': 'ieee', 'paper': 'A4'})
        self.assertTrue(any('substantial reduction' in warning for warning in result['warnings']))
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page, closing(page.get_textpage()) as text:
            contents = text.get_text_bounded()
            self.assertIn('Methods', contents)
            self.assertIn('Opening body text', contents)

    def test_complex_proof_prints_in_both_layouts(self):
        import pypdfium2 as pdfium
        from pypdfium2 import raw

        polynomial = ' + '.join(fr'a_{{{i}}}x^{{{i}}}' for i in range(16))
        self.source.write_text(r'''# 复杂数学命题排版

## 定理一 · 多行推导

$$
\begin{aligned}
H(x)&=x+\frac{x^2}{4}\\
&=x\left(1+\frac{x}{4}\right).
\end{aligned}
$$

$$
f(x)=\begin{cases}x^2 & \text{当 }x\ge0\\-x & \text{当 }x<0\end{cases},\quad
A=\begin{pmatrix}1&\frac{1}{2}\\0&1\end{pmatrix}
$$

$$
''' + polynomial + r'''=98765
$$

''' + ('这是用来检查跨页位置的数学证明段落。\n\n' * 82) + r'''## 定理二 · 极限

$$
\lim_{n\to\infty}\int_0^1\frac{1}{1+x^n}\,dx=1
$$

证毕。''', encoding='utf-8')
        for layout in ('article', 'ieee'):
            with self.subTest(layout=layout):
                self.call('run', output=str(self.pdf), options={'layout': layout, 'pageNumbers': 'off'})
                with pdfium.PdfDocument(self.pdf) as pdf:
                    self.assertGreater(len(pdf), 1)
                    with closing(pdf[0]) as page, closing(page.get_textpage()) as text:
                        contents = text.get_text_bounded()
                        self.assertNotIn('&', contents)
                        self.assertIn('≥', contents)
                        self.assertEqual(contents.count('当'), 2)
                        equals = [text.get_charbox(i) for i in range(text.count_chars())
                                  if raw.FPDFText_GetUnicode(text.raw, i) == ord('=')]
                        self.assertGreaterEqual(len(equals), 5)
                        self.assertAlmostEqual(equals[0][0], equals[1][0], delta=1)
                        self.assertGreater(equals[0][1], equals[1][1] + 6)
                        with closing(text.search('98765')) as search:
                            match = search.get_next()
                        self.assertIsNotNone(match, contents[:450])
                        start, length = match
                        beginning = text.get_charbox(start)
                        end = text.get_charbox(start + length - 1)
                        self.assertLess(end[2], page.get_width() - 48)
                        if layout == 'ieee':
                            half_gutter = 3 * 72 / 25.4
                            if beginning[0] < page.get_width() / 2:
                                self.assertLessEqual(end[2], page.get_width() / 2 - half_gutter + 1)
                            else:
                                self.assertGreaterEqual(beginning[0], page.get_width() / 2 + half_gutter - 1)
                    with closing(pdf[len(pdf) - 1]) as page, closing(page.get_textpage()) as text:
                        final = ''.join(text.get_text_bounded().split())
                        self.assertIn('定理二', final)
                        self.assertIn('∫', final)
                        self.assertIn('证毕', final)

    def test_paged_pdf_has_real_text_margins_and_png(self):
        import pypdfium2 as pdfium
        data = self.call('run', output=str(self.pdf), options={
            'layout': 'ieee', 'header': 'Lab header', 'footer': 'Draft', 'pageNumbers': 'roman'})
        self.assertGreater(data['pages'], 1)
        self.assertTrue(any('Remote image' in message for message in data['warnings']))
        with pdfium.PdfDocument(self.pdf) as pdf:
            self.assertEqual(len(pdf), data['pages'])
            with closing(pdf[0]) as page, closing(page.get_textpage()) as text:
                first = text.get_text_bounded()
                self.assertIn('Research paper', first)
                self.assertIn('中文排版', first.replace(' ', ''))
                self.assertIn('Lab header', first)
                self.assertIn('Draft', first)
                self.assertRegex(first, r'\bi\b')
                self.assertAlmostEqual(page.get_width(), 612, delta=2)
                body = [(text.get_charbox(i)[0], text.get_charbox(i)[1]) for i in range(text.count_chars())
                        if text.get_text_range(i, 1, errors='ignore') == 'P']
                self.assertTrue(any(x < 140 and 80 < y < 610 for x, y in body))
                self.assertTrue(any(x > 280 and 80 < y < 610 for x, y in body))
        image = self.dir / 'page.png'
        self.call('preview', artifact=str(self.pdf), page=2, output=str(image))
        self.assertEqual(image.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')

    def test_layout_uses_resolved_professional_preset_values(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('# Thesis\n\nBody.', encoding='utf-8')
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source)},
            'options': {'layout': 'thesis', 'language': 'zh-Hans'},
        })[0]
        self.assertIn('class="thesis numbered"', html)
        self.assertIn('@page { size: A4; margin: 25mm 25mm 25mm 30mm; }', html)
        self.assertIn('body { font-size: 12pt; line-height: 1.5; }', html)
        self.assertIn('text-indent: 2em;', html)

    def test_affiliations_and_corresponding_author_render_in_header(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('# Paper\n\nBody.', encoding='utf-8')
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source)},
            'options': {
                'affiliations': 'Department of Computer Science\nExample University',
                'corresponding': 'author@example.org',
            },
        })[0]
        self.assertIn('<p class="affiliations">', html)
        self.assertIn('Department of Computer Science', html)
        self.assertIn('<p class="corresponding">', html)
        self.assertIn('author@example.org', html)

    def test_header_center_page_number_combines_with_running_header(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('# Paper\n\nBody.', encoding='utf-8')
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source)},
            'options': {
                'pageNumbers': 'decimal', 'pageNumberPosition': 'header-center',
                'header': 'Journal',
            },
        })[0]
        rule = next(line for line in html.splitlines() if line.startswith('@top-center'))
        self.assertIn('\\4a ', rule)
        self.assertIn('counter(page, decimal)', rule)
        self.assertNotIn('@bottom-right', html)

    def test_every_page_number_position_and_column_controls_emit_css(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('# Paper\n\nBody.', encoding='utf-8')
        for position, box in (
            ('footer-right', 'bottom-right'),
            ('footer-center', 'bottom-center'),
            ('header-right', 'top-right'),
            ('header-center', 'top-center'),
        ):
            with self.subTest(position=position):
                html = paper.html_document({
                    'input': {'name': self.source.name, 'path': str(self.source)},
                    'options': {
                        'pageNumbers': 'decimal',
                        'pageNumberPosition': position,
                    },
                })[0]
                self.assertIn(f'@{box} {{ content: counter(page, decimal)', html)
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source)},
            'options': {
                'layout': 'ieee', 'columnGap': 9, 'columnRule': True,
            },
        })[0]
        self.assertIn('class="ieee column-rule"', html)
        self.assertIn('.ieee main { column-gap: 9mm; }', html)
        self.assertIn('.ieee.column-rule main { column-rule: .5pt solid #999; }', html)

    def test_numbered_headings_emit_hierarchical_css_counters(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('# Title\n\n## Methods\n\n### Detail\n\nBody.', encoding='utf-8')
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source)},
            'options': {'layout': 'thesis', 'language': 'en', 'numberHeadings': True},
        })[0]
        self.assertIn('.numbered main h1 { counter-reset: h2; counter-increment: h1; }', html)
        self.assertIn('.numbered main h2 { counter-reset: h3; counter-increment: h2; }', html)
        self.assertIn('content: counter(h1) ". ";', html)
        self.assertIn('content: counter(h1) "." counter(h2) ". ";', html)

    def test_all_presets_export_with_their_expected_page_size(self):
        import pypdfium2 as pdfium

        self.source.write_text('# Preset\n\nBody text with $x=1$.', encoding='utf-8')
        expected = {'article': 595, 'ieee': 612, 'thesis': 595, 'manuscript': 595}
        for layout, width in expected.items():
            with self.subTest(layout=layout):
                result = self.call('run', output=str(self.pdf), options={
                    'layout': layout, 'language': 'en', 'pageNumbers': 'off',
                })
                self.assertGreaterEqual(result['pages'], 1)
                with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page:
                    self.assertAlmostEqual(page.get_width(), width, delta=2)

    def test_mixed_markdown_syntax_and_professional_options_export(self):
        from PIL import Image
        import pypdfium2 as pdfium

        for name, format in (
            ('figure.png', 'PNG'), ('photo.jpg', 'JPEG'),
            ('diagram.gif', 'GIF'), ('plot.webp', 'WEBP'),
        ):
            Image.new('RGB', (24, 16), (185, 90, 60)).save(self.dir / name, format=format)
        self.source.write_text(r'''# Syntax coverage

## Inline composition

Text with **bold**, *italic*, ***both***, ~~removed~~, `inline code`,
[a link](https://example.org), escaped \*asterisks\*, and <span>literal HTML</span>.

## Lists and quotes

- First item
  - Nested item
  - [ ] Task-looking text
1. Ordered one
2. Ordered two

> Outer quotation with **formatting**.
>
> > Nested quotation.

## Table

| Left | Center | Right |
| :--- | :----: | ----: |
| A | B | 10 |
| C | D | 20 |

## Code and math

```python
print("fenced code")
```

Inline $\alpha+\beta$ and display:

$$
\begin{aligned}
x &= y + z\\
&= 2z
\end{aligned}
$$

## Notes

One reference[^one], then the same reference again[^one].

[^one]: Endnote text with *emphasis*.

## Images

![PNG](figure.png)
*PNG caption*

![JPEG](photo.jpg)
*JPEG caption*

![GIF](diagram.gif)
*GIF caption*

![WEBP](plot.webp)
*WEBP caption*
''', encoding='utf-8')
        result = self.call('run', output=str(self.pdf), options={
            'layout': 'thesis',
            'language': 'en',
            'title': 'Composition **paper**',
            'affiliations': 'Department of Testing\nExample University',
            'corresponding': 'author@example.org',
            'marginTop': 24,
            'marginRight': 22,
            'marginBottom': 26,
            'marginLeft': 28,
            'bodySize': '11',
            'lineSpacing': '1.3',
            'paragraphSpacing': 'large',
            'firstLineIndent': '1em',
            'bodyAlignment': 'justify',
            'headingAlignment': 'center',
            'numberHeadings': True,
            'header': 'Composition test',
            'footer': 'Review copy',
            'pageNumbers': 'decimal',
            'pageNumberPosition': 'header-center',
        })
        self.assertFalse([warning for warning in result['warnings'] if 'Skipped image' in warning])
        with pdfium.PdfDocument(self.pdf) as pdf:
            self.assertGreater(len(pdf), 1)
            with closing(pdf[0]) as page:
                self.assertAlmostEqual(page.get_width(), 595, delta=2)
            contents = []
            for index in range(len(pdf)):
                with closing(pdf[index]) as page, closing(page.get_textpage()) as text:
                    contents.append(text.get_text_bounded())
        joined = ' '.join('\n'.join(contents).split())
        for expected in (
            'bold', 'italic', 'removed', 'inline code', 'a link',
            '<span>literal HTML</span>', 'Nested item', 'Ordered two', 'Nested quotation',
            'fenced code', 'Endnote text', 'PNG caption', 'JPEG caption',
            'GIF caption', 'WEBP caption', 'Department of Testing', 'author@example.org',
        ):
            self.assertIn(expected, joined)
        self.assertNotIn('0.1.', joined)
        self.assertIn('1. Inline composition', joined)
        self.assertNotIn('Skipped image', ' '.join(result['warnings']))

    def test_untrusted_metadata_cannot_inject_print_markup_or_css(self):
        from html.parser import HTMLParser
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf', ROOT / 'entry.py')
        paper = module_from_spec(spec)
        spec.loader.exec_module(paper)
        self.source.write_text('# Safe title\n\nBody.', encoding='utf-8')
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source)},
            'options': {
                'affiliations': '</p><script>alert(1)</script>',
                'corresponding': '"><img src=x onerror=alert(2)>',
                'header': '"); @bottom-left { color: red } body { display: none }',
                'footer': 'url(javascript:alert(3))',
            },
        })[0]
        class Tags(HTMLParser):
            def __init__(self):
                super().__init__()
                self.names = set()

            def handle_starttag(self, tag, attrs):
                self.names.add(tag.lower())

        tags = Tags()
        tags.feed(html)
        self.assertNotIn('<script', html.lower())
        self.assertNotIn('script', tags.names)
        self.assertNotIn('img', tags.names)
        self.assertNotIn('@bottom-left { color: red', html)
        self.assertNotIn('display: none', html)

    def paper_module(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location('paper_pdf_contract', ROOT / 'entry.py')
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_parent_relative_absolute_remote_and_data_url_images_are_embedded(self):
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        from io import BytesIO
        import threading
        from urllib.parse import quote

        from PIL import Image
        import pypdfium2 as pdfium
        from contextlib import closing

        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(self.dir)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        remote = self.dir / 'remote.png'
        Image.new('RGB', (20, 10), (200, 40, 160)).save(remote, format='PNG')
        chapter = self.dir / 'notes' / 'chapter'
        attachments = self.dir / 'notes' / 'attachments' / '图 片(1)'
        chapter.mkdir(parents=True)
        attachments.mkdir(parents=True)
        Image.new('RGB', (32, 18), (180, 80, 40)).save(attachments / '01.png', format='PNG')
        absolute = self.dir / 'absolute image.png'
        Image.new('RGB', (24, 12), (40, 120, 180)).save(absolute, format='PNG')
        embedded = BytesIO()
        Image.new('RGB', (8, 8), (20, 180, 80)).save(embedded, format='PNG')
        import base64
        data = 'data:image/png;base64,' + base64.b64encode(embedded.getvalue()).decode('ascii')
        relative_url = quote('../attachments/图 片(1)/01.png')
        absolute_url = quote(absolute.as_posix(), safe='/:')
        self.source = chapter / 'note.md'
        port = server.server_address[1]
        remote_url = f'http://127.0.0.1:{port}/remote.png'
        self.source.write_text(
            '# Images\n\n'
            f'![邻接]({relative_url})\n\n'
            f'![绝对]({absolute_url})\n\n'
            f'![远程]({remote_url})\n\n'
            f'![内嵌]({data})\n', encoding='utf-8')
        html = self.paper_module().html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': str(chapter)},
            'options': {'layout': 'thesis', 'language': 'zh-Hans'},
        })[0]
        self.assertEqual(html.count('<img src="data:image/png;base64,'), 4)
        self.assertNotIn('Skip', html)
        result = self.call('run', source_dir=chapter, output=str(self.pdf), options={
            'layout': 'thesis', 'language': 'zh-Hans'})
        self.assertFalse([warning for warning in result['warnings'] if 'Skipped image' in warning])
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page:
            images = [image for image in page.get_objects() if image.type == 3]
            self.assertGreaterEqual(len(images), 4)

    @unittest.skipIf(os.name != 'nt', 'Windows verbatim path coverage')
    def test_windows_verbatim_source_directory_embeds_parent_relative_images(self):
        from PIL import Image
        import pypdfium2 as pdfium
        from contextlib import closing
        from urllib.parse import quote

        chapter = self.dir / '笔记' / 'chapter'
        attachments = self.dir / '笔记' / 'attachments' / '图 片(1)'
        chapter.mkdir(parents=True)
        attachments.mkdir(parents=True)
        Image.new('RGB', (32, 18), (180, 80, 40)).save(attachments / '01.png', format='PNG')
        self.source = chapter / 'note.md'
        relative = quote('../attachments/图 片(1)/01.png')
        self.source.write_text(f'# Images\n\n![父级相对图片]({relative})\n', encoding='utf-8')
        # Documents.path() on Windows is canonicalised and starts with \\?\.
        verbatim = '\\\\?\\' + str(chapter)
        html, warnings = self.paper_module().html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': verbatim},
            'options': {'layout': 'ieee'},
        })
        self.assertFalse(warnings)
        self.assertIn('<img src="data:image/png;base64,', html)
        result = self.call('run', source_dir=verbatim, output=str(self.pdf), options={'layout': 'ieee'})
        self.assertFalse(result['warnings'])
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page:
            images = [image for image in page.get_objects() if image.type == 3]
            self.assertEqual(len(images), 1)

    def test_verbatim_path_normalization_handles_drive_unc_and_posix_paths(self):
        sys.path.insert(0, str(ROOT / 'src'))
        from mdeditor_paper_pdf.images import _windows_plain_path, plain_path

        drive = '\\\\?\\e:\\笔记\\图 片\\note.md'
        self.assertEqual(_windows_plain_path(drive), 'e:\\笔记\\图 片\\note.md')
        self.assertEqual(
            _windows_plain_path('\\\\?\\uNc\\server\\share\\笔记\\note.md'),
            '\\\\server\\share\\笔记\\note.md')
        volume = '\\\\?\\Volume{01234567-89ab-cdef-0123-456789abcdef}\\note.md'
        self.assertEqual(_windows_plain_path(volume), volume)
        self.assertEqual(_windows_plain_path('/home/笔记/图 片/note.md'),
                         '/home/笔记/图 片/note.md')
        expected = 'e:\\笔记\\图 片\\note.md' if os.name == 'nt' else drive
        self.assertEqual(plain_path(drive), expected)
        self.assertEqual(plain_path('/home/笔记/图 片/note.md'), '/home/笔记/图 片/note.md')

    def test_network_share_paths_are_not_pre_rejected(self):
        sys.path.insert(0, str(ROOT / 'src'))
        from mdeditor_paper_pdf.images import local_path

        self.assertTrue(local_path(None, '//server/share/figure.png').is_absolute())

    @unittest.skipIf(os.name == 'nt', 'POSIX symlink coverage')
    def test_relative_image_through_a_symlink_is_embedded(self):
        from PIL import Image

        notes = self.dir / 'notes'
        attachments = notes / 'attachments'
        attachments.mkdir(parents=True)
        target = self.dir / 'linked.png'
        Image.new('RGB', (8, 8), (220, 20, 20)).save(target)
        link = attachments / 'link.png'
        link.symlink_to(target)
        self.source = notes / 'note.md'
        self.source.write_text('# Images\n\n![linked](attachments/link.png)\n', encoding='utf-8')
        html, warnings = self.paper_module().html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': str(notes)},
            'options': {'layout': 'article'},
        })
        self.assertFalse(warnings)
        self.assertIn('<img src="data:image/png;base64,', html)
        self.assertIn('alt="linked"', html)

    def test_highlights_and_bare_links_render_and_link_annotations_export(self):
        import pypdfium2 as pdfium
        from contextlib import closing

        self.source.write_text(
            '# 链接与高亮\n\n'
            '正文 ==重点==、==**粗体**== 与 `==代码==`、'
            '[链接](https://example.org/md) 和 https://example.org/bare，以及 '
            '[==链接内==](https://example.org/label)。\n\n'
            '| 列 | 链接 |\n| --- | --- |\n| ==表内== | www.example.org |\n\n'
            '正文[^a]。\n\n[^a]: 注 ==高亮== 与 https://example.org/note\n', encoding='utf-8')
        paper = self.paper_module()
        html = paper.html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': str(self.dir)},
            'options': {'layout': 'thesis', 'language': 'zh-Hans'},
        })[0]
        self.assertIn('<mark>重点</mark>', html)
        self.assertIn('<mark><strong>粗体</strong></mark>', html)
        self.assertIn('<code>==代码==</code>', html)
        self.assertIn('>==链接内==</a>', html)
        self.assertIn('<a href="https://example.org/bare">https://example.org/bare</a>，以及', html)
        self.assertIn('<a href="https://www.example.org">www.example.org</a>', html)
        self.assertIn('.thesis { --paper-mark: #f6e6a2; }', html)
        result = self.call('run', output=str(self.pdf), options={
            'layout': 'thesis', 'language': 'zh-Hans'})
        self.assertFalse(result['warnings'])
        raw = self.pdf.read_bytes()
        for url in ('https://example.org/md', 'https://example.org/bare',
                    'https://example.org/label', 'https://example.org/note'):
            self.assertIn(f'/URI ({url})'.encode(), raw)
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page, \
                closing(page.get_textpage()) as text:
            contents = ' '.join(text.get_text_bounded().split())
        self.assertIn('重点', contents)
        self.assertIn('粗体', contents)
        self.assertNotIn('==重点==', contents)
        self.assertNotIn('==粗体==', contents)
        self.assertIn('==代码==', contents)
        self.assertIn('==链接内', contents)

    def test_thesis_first_line_indent_stays_out_of_inline_math_and_punctuation(self):
        from playwright.sync_api import sync_playwright

        self.source.write_text(
            '# 定理\n\n'
            '**解** ==重点== 当 $x>0$ 时，$\\frac{f(x)-f(0)}{x-0}=x\\to 0$；'
            '当 $x<0$ 时，$\\frac{f(x)-f(0)}{x-0}=-1\\to -1$。左右导数不相等，'
            '故 $f(x)$ 在 $x=0$ 处不可导。\n\n'
            '> 引用 $x=0$。\n\n'
            '- 列表 $x=0$。\n\n'
            '[^a]: 脚注 $x=0$。\n\n'
            '正文[^a]。\n', encoding='utf-8')
        html = self.paper_module().html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': str(self.dir)},
            'options': {'layout': 'thesis', 'language': 'zh-Hans'},
        })[0]
        self.assertIn('<span class="keep-punctuation">', html)
        self.assertIn('.math.inline, .math.block, math { text-indent: 0; }', html)
        with sync_playwright() as pw, pw.chromium.launch(channel='msedge') as browser:
            page = browser.new_page()
            page.emulate_media(media='print')
            page.set_content(html)
            metrics = page.evaluate("""() => {
                const p = document.querySelector('main > p');
                const math = p.querySelector('.math.inline');
                const mr = math.getBoundingClientRect();
                const nr = math.querySelector('math').getBoundingClientRect();
                const mark = document.querySelector('mark');
                return {
                    pIndent: getComputedStyle(p).textIndent,
                    mathIndent: getComputedStyle(math).textIndent,
                    extraWidth: mr.width - nr.width,
                    quoteIndent: getComputedStyle(document.querySelector('blockquote p')).textIndent,
                    footnoteIndent: getComputedStyle(document.querySelector('.footnotes p')).textIndent,
                    markBackground: mark ? getComputedStyle(mark).backgroundColor : '',
                };
            }""")
            self.assertEqual(metrics['pIndent'], '32px')
            self.assertEqual(metrics['mathIndent'], '0px')
            self.assertLess(abs(metrics['extraWidth']), 0.5)
            self.assertEqual(metrics['quoteIndent'], '0px')
            self.assertEqual(metrics['footnoteIndent'], '0px')
            self.assertEqual(metrics['markBackground'], 'rgb(246, 230, 162)')
        result = self.call('run', output=str(self.pdf), options={
            'layout': 'thesis', 'language': 'zh-Hans'})
        self.assertFalse([warning for warning in result['warnings'] if 'Skipped image' in warning])
        import pypdfium2 as pdfium
        from contextlib import closing
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page, \
                closing(page.get_textpage()) as text:
            lines = text.get_text_bounded().splitlines()
        self.assertFalse([line for line in lines if line.startswith(('。', '，', '；', '：'))], lines)


    def test_keep_punctuation_wraps_only_the_element_immediately_before_it(self):
        from html.parser import HTMLParser

        self.source.write_text(
            '# 排版\n\n'
            '这个函数在 $[0,2]$ 上只有 $x=1$ 一个间断点，函数值被单独提成 $f(1)=1$，于是右侧当 '
            '$x\\to 1^+$ 时趋于 $2$，这个 $2$ 是所有逼近值趋近的目标，却因为 $x=1$ 处被强行取了 '
            '$1$ 而取不到——最大值不存在；左侧分支当 $x\\to 0^+$ 时趋于 $1$、当 $x\\to 1^-$ 时趋于 '
            '$0$，下确界 $0$ 同样取不到。两条曲线各自都规规矩矩，可一旦在 $x=1$ 处断一下，'
            '**最值定理与有界性定理赖以成立的"连续"就没了**，尽管这函数其实有界（$0<f(x)\\le 2$）。\n\n'
            '这一行的 `code`，与 `code`、下一处。\n', encoding='utf-8')
        html = self.paper_module().html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': str(self.dir)},
            'options': {'layout': 'thesis', 'language': 'zh-Hans'},
        })[0]

        class Keeps(HTMLParser):
            def __init__(self):
                super().__init__()
                self.depth = 0
                self.current = None
                self.keeps = []

            def handle_starttag(self, tag, attrs):
                if self.current is None:
                    if tag == 'span' and 'keep-punctuation' in dict(attrs).get('class', '').split():
                        self.current = {'math': 0, 'code': 0, 'text': []}
                        self.depth = 1
                        self.embedded = 0
                    return
                if tag == 'span':
                    self.depth += 1
                elif tag == 'math':
                    self.current['math'] += 1
                    self.embedded += 1
                elif tag == 'code':
                    self.current['code'] += 1
                    self.embedded += 1

            def handle_endtag(self, tag):
                if self.current is None:
                    return
                if tag == 'math':
                    self.embedded -= 1
                elif tag == 'code':
                    self.embedded -= 1
                elif tag == 'span':
                    self.depth -= 1
                    if self.depth == 0:
                        self.keeps.append(self.current)
                        self.current = None

            def handle_data(self, data):
                if self.current is not None and not self.embedded:
                    self.current['text'].append(data)

        parser = Keeps()
        parser.feed(html)
        self.assertGreaterEqual(len(parser.keeps), 4)
        for keep in parser.keeps:
            with self.subTest(keep=keep):
                self.assertEqual(keep['math'] + keep['code'], 1)
                self.assertLessEqual(set(''.join(keep['text'])), set('，。；：！？、）】》」』'))

    def test_cases_row_spacing_lengths_print_as_rows_not_literal_text(self):
        import pypdfium2 as pdfium

        self.source.write_text(
            '# 分段函数\n\n'
            '取\n\n'
            '$$f(x) = \\begin{cases} -x + 1, & 0 \\le x < 1, \\\\[2pt] 1, & x = 1, '
            '\\\\[4pt] -x + 3, & 1 < x \\le 2. \\end{cases}$$\n', encoding='utf-8')
        html = self.paper_module().html_document({
            'input': {'name': self.source.name, 'path': str(self.source), 'sourceDir': str(self.dir)},
            'options': {'layout': 'thesis', 'language': 'zh-Hans'},
        })[0]
        math_html = html[html.index('<math'):html.index('</math>') + len('</math>')]
        self.assertNotIn('2pt', math_html)
        self.assertNotIn('4pt', math_html)
        self.assertEqual(math_html.count('<mtr>'), 3)
        self.call('run', output=str(self.pdf), options={'layout': 'thesis', 'language': 'zh-Hans'})
        with pdfium.PdfDocument(self.pdf) as pdf, closing(pdf[0]) as page, \
                closing(page.get_textpage()) as text:
            contents = ' '.join(text.get_text_bounded().split())
        self.assertNotIn('2pt', contents)
        self.assertNotIn('4pt', contents)
        normalized = unicodedata.normalize('NFKC', contents).replace(' ', '')
        for expected in ('−x+1', 'x=1', '−x+3'):
            self.assertIn(expected, normalized)


if __name__ == '__main__':
    unittest.main()
