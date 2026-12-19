"""Embed bounded raster images from local files, network shares and remote URLs."""

import base64
import binascii
from html import escape
from io import BytesIO
import os
from pathlib import Path
import re
import stat
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

MAX_SOURCE_BYTES = 12 * 1024 * 1024
REMOTE_TIMEOUT = 8.0
MAX_SIDE = 2200
MAX_PIXELS = 24_000_000
DATA_URL = re.compile(
    r'data:image/(?:png|jpe?g|gif|webp|bmp|tiff);base64,([A-Za-z0-9+/=\s]+)',
    re.I)
WINDOWS_ABSOLUTE = re.compile(r'^[A-Za-z]:[\\/]')


def png_bytes(raw):
    from PIL import Image

    with Image.open(BytesIO(raw), formats=['PNG', 'JPEG', 'GIF', 'WEBP', 'BMP', 'TIFF']) as photo:
        if photo.width * photo.height > MAX_PIXELS:
            raise ValueError('Image dimensions are too large')
        photo.thumbnail((MAX_SIDE, MAX_SIDE))
        out = BytesIO()
        photo.convert('RGBA').save(out, format='PNG')
    return out.getvalue()


def remote_bytes(url):
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in ('http', 'https') or not parts.netloc:
        raise ValueError('Unsupported remote image URL')
    request = Request(url.strip(), headers={
        'User-Agent': 'MDEditor-Paper-PDF/0.2.8',
        'Accept': 'image/*,*/*;q=0.8',
    })
    with urlopen(request, timeout=REMOTE_TIMEOUT) as response:
        final = urlsplit(response.geturl())
        if final.scheme.lower() not in ('http', 'https'):
            raise ValueError('Unsupported remote image redirect')
        raw = response.read(MAX_SOURCE_BYTES + 1)
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError('Image is too large')
    return png_bytes(raw)


def _windows_plain_path(text):
    """Turn a Windows verbatim drive or UNC path into its normal spelling."""
    if text[:8].lower() == '\\\\?\\unc\\':
        return '\\\\' + text[8:]
    if text.startswith('\\\\?\\'):
        rest = text[4:]
        # A volume GUID or another non-drive namespace has no plain Win32 spelling. Leave it
        # verbatim rather than turning it into a relative name; resolve() still accepts it.
        if (len(rest) >= 3 and rest[0].isascii() and rest[0].isalpha()
                and rest[1:3] == ':\\'):
            return rest
    return text


def plain_path(value):
    """Normalize Windows verbatim paths on Windows; POSIX backslashes are literal names."""
    text = str(value)
    return _windows_plain_path(text) if os.name == 'nt' else text


def local_path(source, url):
    decoded = plain_path(unquote(url))
    if not decoded or any(ord(char) < 32 or ord(char) == 127 for char in decoded):
        raise ValueError('Unsupported image path')
    if url.lower().startswith('file:'):
        parts = urlsplit(url)
        if parts.query or parts.fragment:
            raise ValueError('Unsupported image path')
        if parts.netloc and parts.netloc.lower() != 'localhost':
            name = '//' + unquote(parts.netloc) + '/' + unquote(parts.path).lstrip('/')
        else:
            name = unquote(parts.path)
            if re.match(r'^/[A-Za-z]:', name):
                name = name[1:]
        path = Path(name.replace('\\', '/'))
        if not path.is_absolute():
            raise ValueError('Unsupported image path')
        return path
    windows_absolute = bool(WINDOWS_ABSOLUTE.match(decoded))
    unc = decoded.startswith('//') or decoded.startswith('\\\\')
    if windows_absolute or unc or decoded.startswith('/'):
        path = Path(decoded.replace('\\', '/'))
        if not path.is_absolute():
            raise ValueError('Unsupported image path')
        return path
    parts = urlsplit(url)
    if parts.scheme or parts.netloc or parts.query or parts.fragment:
        raise ValueError('Expected a local image path')
    if source is None:
        raise ValueError('Relative images need a source directory')
    # Windows canonical paths may arrive with a `\\?\` prefix. Joining `..` onto a verbatim
    # path is not normalised by Windows, so parent-relative attachments would miss.
    directory = Path(plain_path(source)).resolve(strict=True)
    if not directory.is_dir():
        raise ValueError('Expected a source directory')
    name = decoded.replace('\\', '/')
    if any(part == '' for part in name.split('/')):
        raise ValueError('Invalid image path')
    return directory / name


def image_bytes(source, url):
    if url.startswith('data:'):
        match = DATA_URL.fullmatch(url.strip())
        if not match:
            raise ValueError('Unsupported data image')
        payload = ''.join(match.group(1).split())
        if len(payload) > (MAX_SOURCE_BYTES * 4 // 3) + 4:
            raise ValueError('Image is too large')
        try:
            raw = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError('Invalid data image') from error
        if len(raw) > MAX_SOURCE_BYTES:
            raise ValueError('Image is too large')
        return png_bytes(raw)
    scheme = urlsplit(url.strip()).scheme.lower()
    if scheme in ('http', 'https'):
        return remote_bytes(url)
    path = local_path(source, url)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('Image is not a regular file')
    if info.st_size > MAX_SOURCE_BYTES:
        raise ValueError('Image is too large')
    with path.open('rb') as handle:
        raw = handle.read(MAX_SOURCE_BYTES + 1)
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError('Image is too large')
    return png_bytes(raw)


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
        except (OSError, ValueError, RuntimeError, binascii.Error) as error:
            if len(warnings) < 50:
                warnings.append(f'Skipped image {alt[:120] or url[:120]}: {error}')
            return f'<span>[{escape(alt or "Image")}]</span>'

    md.add_render_rule('image', render)
