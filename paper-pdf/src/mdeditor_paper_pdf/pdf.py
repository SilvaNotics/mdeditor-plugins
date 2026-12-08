"""Chromium printing, equation fitting and PDF-page previews."""

from contextlib import closing
import re

from .layout import FONT_ORIGIN, FONTS, html_document, paper_size
from .protocol import send


def serve_asset(route):
    prefix = f'{FONT_ORIGIN}/font-files/'
    url = route.request.url.split('?', 1)[0]
    name = url.removeprefix(prefix)
    if not url.startswith(prefix) or not re.fullmatch(r'[a-f0-9]{64}\.woff2', name):
        return route.abort()
    path = FONTS / 'font-files' / name
    if not path.is_file():
        return route.abort()
    route.fulfill(content_type='font/woff2', path=str(path))

def fit_formulas(page):
    # Chromium can drop the first page when multicolumn content is resized after layout.
    # For columns, change font size and rebuild the document before printing.
    return page.evaluate('''() => {
        const minimumReadableScale = 0.8;
        const fitMargin = 2;
        const multiColumn = document.documentElement.classList.contains('ieee');
        const contentWidth = formula => formula.firstElementChild.getBoundingClientRect().width;
        let reduced = 0;
        for (const formula of document.querySelectorAll('.math > math')) {
            const container = formula.closest('.math.block, p, li, td, th, h1, h2, h3, h4, h5, h6');
            if (!container) continue;
            const style = getComputedStyle(container);
            const available = container.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
            const width = contentWidth(formula);
            if (available <= fitMargin || width <= available - fitMargin) continue;
            const scale = (available - fitMargin) / width;
            if (scale < minimumReadableScale) reduced++;
            if (multiColumn) {
                formula.style.fontSize = `${parseFloat(getComputedStyle(formula).fontSize) * scale}px`;
                continue;
            }
            formula.style.transform = `scale(${scale})`;
            formula.style.transformOrigin = 'center center';
        }
        return reduced;
    }''')


def render_pdf(request):
    from playwright.sync_api import sync_playwright
    import pypdfium2 as pdfium

    html, warnings = html_document(request)
    # Match the printable width in CSS pixels (18 mm margins on each side in print.css).
    paper_width = 215.9 if paper_size(request['options']) == 'Letter' else 210
    viewport_width = int((paper_width - 36) * 96 / 25.4)
    send('progress', percent=25)
    with sync_playwright() as playwright:
        with playwright.chromium.launch(channel='chromium', timeout=25000, args=['--disable-background-networking']) as browser:
            context = browser.new_context(offline=True, java_script_enabled=False, service_workers='block',
                                          viewport={'width': viewport_width, 'height': 900})
            context.route('**/*', serve_asset)
            page = context.new_page()
            page.emulate_media(media='print')
            page.set_content(html, wait_until='load', timeout=25000)
            page.evaluate('document.fonts.ready')
            if '<math ' in html:
                reduced = fit_formulas(page)
                if request['options'].get('layout') == 'ieee':
                    # Rebuild the fitted HTML before printing so Chromium starts
                    # pagination with the final MathML dimensions.
                    fitted = page.content()
                    page.set_content(fitted, wait_until='load', timeout=25000)
                    page.evaluate('document.fonts.ready')
                if reduced:
                    warnings.append('Some display equations need substantial reduction to fit the selected text-column width. Split them into multiple lines for easier reading.')
            send('progress', percent=60)
            page.pdf(path=request['output'], prefer_css_page_size=True, print_background=True, outline=True, tagged=True)
    with pdfium.PdfDocument(request['output']) as document:
        return {'pages': len(document), 'warnings': warnings}


def preview(request):
    import pypdfium2 as pdfium

    with pdfium.PdfDocument(request['artifact']) as document, closing(document[request['page'] - 1]) as page:
        scale = min(2, 1700 / max(page.get_width(), page.get_height()))
        with closing(page.render(scale=scale)) as bitmap:
            bitmap.to_pil().save(request['output'], format='PNG')
    return {}
