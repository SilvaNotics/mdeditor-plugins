"""Markdown, front matter, language detection and MathML conversion."""

from html import escape
from itertools import chain
from pathlib import Path
import re

LANGUAGE_TAGS = {tag.lower(): tag for tag in ('en', 'zh-Hans', 'zh-Hant', 'ja', 'ko', 'ru', 'ar')}
LANGUAGE_TAGS.update({'zh': 'zh-Hans', 'zh-cn': 'zh-Hans', 'zh-sg': 'zh-Hans',
                      'zh-tw': 'zh-Hant', 'zh-hk': 'zh-Hant', 'zh-mo': 'zh-Hant'})
SCRIPT = re.compile(r'(?P<ja>[\u3041-\u30fa\uff66-\uff9d])|(?P<ko>[\u1100-\u11ff\uac00-\ud7a3])'
                    r'|(?P<ar>[\u0620-\u064a\u066e-\u06d3])|(?P<ru>[\u0400-\u052f])'
                    r'|(?P<han>[\u3400-\u4dbf\u4e00-\u9fff])|(?P<en>[a-zA-Z]+)')


def metadata_text(value):
    if isinstance(value, list):
        return ', '.join(str(item) for item in value if isinstance(item, str))[:32768]
    return value[:32768] if isinstance(value, str) else ''


def language_tag(value):
    if not isinstance(value, str):
        return None
    tag = value.strip().lower().replace('_', '-')
    return LANGUAGE_TAGS.get(tag) or LANGUAGE_TAGS.get(tag.split('-')[0])


def document_language(tokens, defaults):
    counts = dict.fromkeys(SCRIPT.groupindex, 0)
    prose = (child.content for token in tokens for child in token.children or () if child.type == 'text')
    for text in chain(defaults.values(), prose):
        for match in SCRIPT.finditer(text):
            if group := match.lastgroup:
                counts[group] += 1
    # Kana and Hangul disambiguate Han characters in Japanese and Korean prose.
    if counts['han'] and (counts['ja'] or counts['ko']):
        counts['ja' if counts['ja'] >= counts['ko'] else 'ko'] += counts['han']
        counts['han'] = 0
    language = max(counts, key=counts.__getitem__)
    return ('zh-Hans' if language == 'han' else language) if counts[language] else 'en'


def markdown(request):
    from markdown_it import MarkdownIt
    from mdit_py_plugins.dollarmath import dollarmath_plugin
    from mdit_py_plugins.dollarmath.index import math_block_dollar
    from mdit_py_plugins.footnote import footnote_plugin
    import yaml

    text = Path(request['input']['path']).read_text(encoding='utf-8-sig')
    defaults = {}
    explicit_language = None
    front = re.match(r'\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)', text, re.S)
    if front:
        if len(front[1]) > 65536:
            raise ValueError('YAML front matter exceeds 64 KiB')
        info = yaml.safe_load(front[1])
        if info is not None and not isinstance(info, dict):
            raise ValueError('YAML front matter must contain a mapping')
        info = info or {}
        defaults = {key: metadata_text(info.get(key)) for key in ('title', 'subtitle', 'authors', 'abstract', 'keywords')}
        explicit_language = language_tag(info.get('lang'))
        text = text[front.end():]
    md = MarkdownIt('commonmark', {'html': False}).enable('table').enable('strikethrough')
    md.use(footnote_plugin).use(dollarmath_plugin, renderer=math, double_inline=True)
    block_math = math_block_dollar(label_normalizer=lambda label: re.sub(r'\s+', '-', label),
                                  allow_blank_lines=True)

    def display_math(state, start_line, end_line, silent):
        # This pinned dollarmath rule also emits a token in lookahead mode.
        line = state.line
        matched = block_math(state, start_line, end_line, silent)
        if matched and silent:
            state.tokens.pop()
            state.line = line
        return matched

    # A line starting with $$ opens display math even without a preceding blank line.
    md.block.ruler.at('math_block', display_math, {'alt': ['paragraph', 'reference', 'blockquote']})
    # The default double-inline renderer emits a div, which closes the surrounding paragraph.
    md.add_render_rule('math_inline_double', inline_math)
    env = {}
    tokens = md.parse(text, env)
    if not defaults.get('title') and len(tokens) >= 3 and tokens[0].type == 'heading_open' and tokens[0].tag == 'h1':
        defaults['title'] = tokens[1].content
        del tokens[:3]
    defaults['language'] = explicit_language or document_language(tokens, defaults)
    defaults['title'] = defaults.get('title') or Path(request['input']['name']).stem or 'Untitled'
    return md, tokens, env, defaults


def align_long_equation(content):
    """Wrap a long chained equality as aligned rows without splitting nested math."""
    if len(content.strip()) < 110 or any(
        command in content for command in (r'\begin{aligned}', r'\begin{align', r'\begin{split}', r'\tag{')
    ):
        return content

    positions = []
    environments = []
    braces = 0
    has_top_level_comma = False
    index = 0
    while index < len(content):
        if content[index] == '\\':
            if content.startswith('\\\\', index) and braces == 0 and not environments:
                return content
            environment = re.match(r'\\(begin|end)\s*\{([^{}]+)\}', content[index:])
            if environment:
                action, name = environment.groups()
                if action == 'begin':
                    environments.append(name)
                elif environments and environments[-1] == name:
                    environments.pop()
                else:
                    return content
                index += len(environment.group())
                continue
            index += 2 if index + 1 < len(content) else 1
            while index < len(content) and content[index - 1].isalpha() and content[index].isalpha():
                index += 1
            continue
        char = content[index]
        if char == '{':
            braces += 1
        elif char == '}':
            braces -= 1
            if braces < 0:
                return content
        elif char == '=' and braces == 0 and not environments:
            positions.append(index)
        elif char == ',' and braces == 0 and not environments:
            has_top_level_comma = True
        index += 1

    if braces or environments or has_top_level_comma or len(positions) < 2:
        return content
    parts = []
    start = 0
    for position in positions:
        parts.append(content[start:position].strip())
        start = position + 1
    parts.append(content[start:].strip())
    if any(not part for part in parts):
        return content
    rows = [parts[0] + ' &= ' + parts[1], *('&= ' + part for part in parts[2:])]
    return '\\begin{aligned}\n' + ' \\\\\n'.join(rows) + '\n\\end{aligned}'


def math(content, options):
    from latex2mathml.converter import convert
    try:
        if len(content) > 4096:
            raise ValueError('Formula is too large')
        if options['display_mode']:
            content = align_long_equation(content)
        # Use the converter's unnumbered alignment table for the AMS aligned environment.
        content = re.sub(r'(?<!\\)\\(begin|end)\{aligned\}', r'\\\1{align*}', content)
        return convert(content, display='block' if options['display_mode'] else 'inline')
    except (ValueError, RecursionError, IndexError, KeyError, SyntaxError, RuntimeError):
        return escape(content)
    except Exception as error:
        # latex2mathml signals unsupported input with its own exception classes.
        if type(error).__module__.startswith('latex2mathml.'):
            return escape(content)
        raise


def inline_math(_renderer, tokens, index, _options, _env):
    content = math(tokens[index].content.strip(), {'display_mode': False})
    return f'<span class="math inline">{content}</span>'
