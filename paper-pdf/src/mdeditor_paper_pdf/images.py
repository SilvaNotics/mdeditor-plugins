"""Embed bounded local raster images without loading remote resources."""

import base64
from html import escape
from io import BytesIO
import stat
from urllib.parse import unquote, urlsplit

def image_bytes(source, url):
    from PIL import Image

    parts = urlsplit(url)
    if source is None or parts.scheme or parts.netloc or parts.query or parts.fragment:
        raise ValueError('Expected a local relative image')
    name = unquote(parts.path).replace('\\', '/')
    segments = name.split('/')
    if any(part in ('', '..') or ':' in part for part in segments):
        raise ValueError('Image path is outside the source directory')
    current = source
    for part in segments:
        current /= part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Symbolic links are not read')
    if not current.is_file() or current.stat().st_size > 12 * 1024 * 1024:
        raise ValueError('Image is too large or is not a regular file')
    with Image.open(current, formats=['PNG', 'JPEG', 'GIF', 'WEBP']) as photo:
        if photo.width * photo.height > 24_000_000:
            raise ValueError('Image dimensions are too large')
        photo.thumbnail((2200, 2200))
        out = BytesIO()
        photo.convert('RGBA').save(out, format='PNG')
    return out.getvalue()


def images(md, source, warnings):
    cache = {}
    total = 0
    def render(renderer, tokens, index, _options, env):
        nonlocal total
        token = tokens[index]
        url = token.attrGet('src') or ''
        alt = renderer.renderInlineAsText(token.children or [], {}, env)
        try:
            if url not in cache:
                raw = image_bytes(source, url)
                if total + len(raw) > 24 * 1024 * 1024:
                    raise ValueError('Embedded images exceed the size limit')
                total += len(raw)
                cache[url] = base64.b64encode(raw).decode('ascii')
            return f'<img src="data:image/png;base64,{cache[url]}" alt="{escape(alt)}">'
        except (OSError, ValueError) as error:
            if len(warnings) < 50:
                warnings.append(f'Skipped image {alt[:120] or url[:120]}: {error}')
            return f'<span>[{escape(alt or "Image")}]</span>'
    md.add_render_rule('image', render)
