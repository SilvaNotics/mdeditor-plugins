"""Journal typography, title options and print HTML."""

import base64
import re
from html import escape
from pathlib import Path

from .images import images
from .markdown import language_tag, markdown
from .options import option_css, resolve_options

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / 'fonts'
FONT_ORIGIN = 'https://paper-fonts.invalid'


FONT_FILES = {
    'base': ('STIXTwoTextAll.css', 'NotoSans.css'),
    'zh-Hans': ('NotoSerifSC.css',),
    'zh-Hant': ('NotoSerifTC.css',),
    'ja': ('NotoSerifJP.css',),
    'ko': ('NotoSerifKR.css',),
    'ar': ('NotoNaskhArabicAll.css', 'NotoSansArabic.css'),
}


# Only the element immediately before the punctuation may be kept together. A lazy
# `.*?</span>` spans across any earlier math/code element that is not directly followed by
# punctuation and wraps whole paragraphs in a nowrap span, which overlaps printed lines.
INLINE_PUNCTUATION = re.compile(
    r'(?P<element><span class="math inline"><math\b[^>]*>(?:(?!</math>).)*</math></span>'
    r'|<code>(?:(?!</code>).)*</code>)'
    r'(?P<mark>[，。；：！？、）】》」』]+)',
    re.S)
FOOTNOTE_BACKREF = re.compile(
    r'<a href="#fnref[^"]*" class="footnote-backref">.*?</a>')


def keep_punctuation(html):
    """Keep CJK closing punctuation attached to the inline element before it."""
    html = FOOTNOTE_BACKREF.sub('', html)
    return INLINE_PUNCTUATION.sub(
        r'<span class="keep-punctuation">\g<element>\g<mark></span>', html)

def font_css(language):
    names = (*FONT_FILES['base'], *FONT_FILES.get(language, ()))
    css = '\n'.join((FONTS / name).read_text(encoding='utf-8') for name in names)
    return css.replace('url(font-files/', f'url({FONT_ORIGIN}/font-files/')

def css_string(text):
    # Escape each codepoint so a string can never close its CSS rule or the HTML style element.
    return '"' + ''.join(f'\\{ord(c):x} ' for c in text) + '"'


def paper_size(options):
    size = options.get('paper')
    if size in ('A4', 'Letter'):
        return size
    return 'Letter' if options.get('layout') == 'ieee' else 'A4'


def html_document(request):
    md, tokens, env, defaults = markdown(request)
    options = defaults | request['options']
    source = request['input'].get('sourceDir')
    warnings = []
    images(md, Path(source) if source else None, warnings)
    body = keep_punctuation(md.renderer.render(tokens, md.options, env))
    lang = language_tag(options.get('language')) or defaults['language']
    resolved = resolve_options(options, lang)
    layout = resolved['layout']
    size = resolved['paper']
    first_heading = next((int(token.tag[1]) for token in tokens if token.type == 'heading_open'), 1)
    numbering_css = ''
    if resolved['numberHeadings'] and first_heading > 1:
        numbering_css = '\n'.join(
            f'.numbered main h{level}::before {{ content: '
            + ' "." '.join(f'counter(h{counter})' for counter in range(first_heading, level + 1))
            + ' ". "; }'
            for level in range(first_heading, 7)
        )
    counter = {'decimal': 'decimal', 'roman': 'lower-roman', 'Roman': 'upper-roman'}.get(options.get('pageNumbers', 'decimal'))
    margin = ['@page {', f'size: {size};']
    position = resolved['pageNumberPosition']
    header_value = options.get('header', '').replace('\r', ' ').replace('\n', ' ')
    if counter and position == 'header-center' and header_value:
        margin.append(f'@top-center {{ content: {css_string(header_value[:180])} " · " counter(page, {counter}); font-size: 8pt }}')
    else:
        if header_value:
            margin.append(f'@top-center {{ content: {css_string(header_value[:180])}; font-size: 8pt }}')
        if counter:
            box = {
                'footer-right': 'bottom-right', 'footer-center': 'bottom-center',
                'header-right': 'top-right', 'header-center': 'top-center',
            }[position]
            margin.append(f'@{box} {{ content: counter(page, {counter}); font-size: 8pt }}')
    for key, box in [('footer', 'bottom-left')]:
        value = options.get(key, '').replace('\r', ' ').replace('\n', ' ')
        if value:
            margin.append(f'@{box} {{ content: {css_string(value[:180])}; font-size: 8pt }}')
    margin.append('}')
    title = options.get('title', '')
    title_html = md.renderInline(title) if title else ''
    subtitle = options.get('subtitle', '')
    subtitle_html = md.renderInline(subtitle) if subtitle else ''
    authors = escape(options.get('authors', ''))
    affiliations = escape(options.get('affiliations', ''))
    corresponding = escape(options.get('corresponding', ''))
    abstract = escape(options.get('abstract', ''))
    keywords = escape(options.get('keywords', ''))
    direction = 'rtl' if lang == 'ar' else 'ltr'
    abstract_label, keywords_label = {
        'zh-Hans': ('摘要', '关键词'), 'zh-Hant': ('摘要', '關鍵詞'), 'ja': ('要旨', 'キーワード'),
        'ko': ('초록', '주제어'), 'ru': ('Аннотация', 'Ключевые слова'), 'ar': ('الملخص', 'الكلمات المفتاحية'),
    }.get(lang, ('Abstract', 'Keywords'))
    title_size = options.get('titleSize')
    if type(title_size) is not int or not 1 <= title_size <= 72:
        title_size = 24 if layout == 'ieee' else (20 if lang.startswith('zh-') else 23)
    title_alignment = options.get('titleAlignment')
    if title_alignment not in ('start', 'center', 'end'):
        title_alignment = 'center'
    title_weight = {'regular': 400, 'bold': 700}.get(options.get('titleWeight'), 400 if layout == 'ieee' else 700)
    title_slant = 'italic' if options.get('titleItalic') is True else 'normal'
    title_font = options.get('titleFont')
    if title_font not in ('serif', 'sans'):
        title_font = 'heading'
    title_css = (f'header :is(h1, .subtitle) {{ text-align: {title_alignment}; }} '
                 f'header h1 {{ font-size: {title_size}pt; font-weight: {title_weight}; '
                 f'font-style: {title_slant}; font-family: var(--{title_font}); }}')
    author_html = f'<p class="authors">{authors}</p>' if authors else ''
    affiliations_html = f'<p class="affiliations">{affiliations}</p>' if affiliations else ''
    corresponding_html = f'<p class="corresponding">{corresponding}</p>' if corresponding else ''
    abstract_html = f'<p class="abstract"><strong>{abstract_label}.</strong> {abstract}</p>' if abstract else ''
    keywords_html = f'<p class="keywords"><strong>{keywords_label}.</strong> {keywords}</p>' if keywords else ''
    style = '\n'.join(((ROOT / 'print.css').read_text(encoding='utf-8'), font_css(lang),
                       option_css(resolved), numbering_css, title_css, *margin))
    if any('<math ' in part for part in (body, title_html, subtitle_html)):
        font = base64.b64encode((ROOT / 'STIXTwoMath.woff2').read_bytes()).decode('ascii')
        style += ("\n@font-face { font-family: 'Paper Math'; "
                  f"src: url(data:font/woff2;base64,{font}) format('woff2'); }}")
    paper_details = ''.join((f'<h1>{title_html}</h1>' if title else '',
                             f'<p class="subtitle">{subtitle_html}</p>' if subtitle else '',
                             author_html, affiliations_html, corresponding_html,
                             abstract_html, keywords_html))
    header = f'<header>{paper_details}</header>' if paper_details else ''
    classes = ' '.join(part for part in (
        layout, 'numbered' if resolved['numberHeadings'] else '',
        'column-rule' if resolved['columnRule'] else '',
    ) if part)
    return f'''<!doctype html><html lang="{lang}" dir="{direction}" class="{classes}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data: https://paper-fonts.invalid; base-uri 'none'; form-action 'none'">
<title>{escape(title)}</title><style>{style}</style></head>
<body>{header}
<main>{body}</main></body></html>''', warnings
