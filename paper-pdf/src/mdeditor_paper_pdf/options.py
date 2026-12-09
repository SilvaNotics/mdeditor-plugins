"""Resolve Paper PDF presets into validated print values."""

PRESETS = {
    'article': {
        'paper': 'A4', 'marginTop': 21, 'marginRight': 18, 'marginBottom': 19,
        'marginLeft': 18, 'bodySize': '11', 'lineSpacing': '1.45',
        'paragraphSpacing': 'medium', 'firstLineIndent': 'none',
        'bodyAlignment': 'auto', 'headingAlignment': 'start',
        'numberHeadings': False, 'columnGap': 6, 'columnRule': False,
        'pageNumberPosition': 'footer-right',
    },
    'ieee': {
        'paper': 'Letter', 'marginTop': 21, 'marginRight': 18, 'marginBottom': 19,
        'marginLeft': 18, 'bodySize': '10', 'lineSpacing': '1.3',
        'paragraphSpacing': 'medium', 'firstLineIndent': 'none',
        'bodyAlignment': 'justify', 'headingAlignment': 'start',
        'numberHeadings': False, 'columnGap': 6, 'columnRule': False,
        'pageNumberPosition': 'footer-right',
    },
    'thesis': {
        'paper': 'A4', 'marginTop': 25, 'marginRight': 25, 'marginBottom': 25,
        'marginLeft': 30, 'bodySize': '12', 'lineSpacing': '1.5',
        'paragraphSpacing': 'none', 'firstLineIndent': '2em',
        'bodyAlignment': 'auto', 'headingAlignment': 'start',
        'numberHeadings': True, 'columnGap': 6, 'columnRule': False,
        'pageNumberPosition': 'footer-center',
    },
    'manuscript': {
        'paper': 'A4', 'marginTop': 25, 'marginRight': 25, 'marginBottom': 25,
        'marginLeft': 25, 'bodySize': '12', 'lineSpacing': '2',
        'paragraphSpacing': 'small', 'firstLineIndent': 'none',
        'bodyAlignment': 'justify', 'headingAlignment': 'start',
        'numberHeadings': False, 'columnGap': 6, 'columnRule': False,
        'pageNumberPosition': 'footer-center',
    },
}

BODY_SIZES = {'10', '11', '12', '13'}
LINE_SPACINGS = {'single': '1', '1.15': '1.15', '1.3': '1.3', '1.5': '1.5', 'double': '2'}
PARAGRAPH_SPACING = {'none': '0', 'small': '.3em', 'medium': '.5em', 'large': '.8em'}
FIRST_LINE_INDENT = {'none': '0', '1em': '1em', '2em': '2em', '3em': '3em'}
BODY_ALIGNMENTS = {'justify', 'start'}
HEADING_ALIGNMENTS = {'start', 'center'}
PAGE_NUMBER_POSITIONS = {'footer-right', 'footer-center', 'header-right', 'header-center'}


def resolve_options(options, language):
    layout = options.get('layout') if options.get('layout') in PRESETS else 'article'
    preset = PRESETS[layout]
    values = {**preset, 'layout': layout}
    if values['bodyAlignment'] == 'auto':
        values['bodyAlignment'] = 'start' if language in {'zh-Hans', 'zh-Hant', 'ja', 'ko', 'ar'} else 'justify'
    for key in ('marginTop', 'marginRight', 'marginBottom', 'marginLeft'):
        value = options.get(key)
        values[key] = f'{value}mm' if type(value) is int and 5 <= value <= 60 else f'{preset[key]}mm'
    gap = options.get('columnGap')
    values['columnGap'] = f'{gap}mm' if type(gap) is int and 3 <= gap <= 20 else f'{preset["columnGap"]}mm'
    size = str(options.get('bodySize', ''))
    values['bodySize'] = f'{size if size in BODY_SIZES else preset["bodySize"]}pt'
    values['lineSpacing'] = LINE_SPACINGS.get(options.get('lineSpacing'), preset['lineSpacing'])
    values['paragraphSpacing'] = PARAGRAPH_SPACING.get(
        options.get('paragraphSpacing'), PARAGRAPH_SPACING[preset['paragraphSpacing']])
    values['firstLineIndent'] = FIRST_LINE_INDENT.get(
        options.get('firstLineIndent'), FIRST_LINE_INDENT[preset['firstLineIndent']])
    values['bodyAlignment'] = options.get('bodyAlignment') if options.get('bodyAlignment') in BODY_ALIGNMENTS else values['bodyAlignment']
    values['headingAlignment'] = options.get('headingAlignment') if options.get('headingAlignment') in HEADING_ALIGNMENTS else preset['headingAlignment']
    values['numberHeadings'] = options.get('numberHeadings') if type(options.get('numberHeadings')) is bool else preset['numberHeadings']
    values['columnRule'] = options.get('columnRule') if type(options.get('columnRule')) is bool else preset['columnRule']
    values['pageNumberPosition'] = options.get('pageNumberPosition') if options.get('pageNumberPosition') in PAGE_NUMBER_POSITIONS else preset['pageNumberPosition']
    return values


def option_css(options):
    margin = ' '.join(options[key] for key in ('marginTop', 'marginRight', 'marginBottom', 'marginLeft'))
    return '\n'.join((
        f'@page {{ size: {options["paper"]}; margin: {margin}; }}',
        f'body {{ font-size: {options["bodySize"]}; line-height: {options["lineSpacing"]}; }}',
        f'main {{ text-align: {options["bodyAlignment"]}; }}',
        f'main p {{ margin-block-end: {options["paragraphSpacing"]}; text-indent: {options["firstLineIndent"]}; }}',
        f'main :is(h1, h2, h3, h4, h5, h6) {{ text-align: {options["headingAlignment"]}; }}',
        f'.ieee main {{ column-gap: {options["columnGap"]}; }}',
        '.ieee.column-rule main { column-rule: .5pt solid #999; }' if options['columnRule'] else '',
    ))
