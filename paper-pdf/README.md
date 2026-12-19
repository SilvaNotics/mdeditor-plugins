# Paper PDF

The plugin offers general journal, IEEE, Chinese thesis and review-manuscript presets. It
produces a selectable-text PDF from HTML and CSS. These are general paper templates, not a
publisher's or university's private submission specification. It supports Markdown headings,
emphasis, `==highlight==`, links and bare http(s)/www URLs, lists and task lists,
blockquote, strikethrough, tables, endnotes, formulas, code, and raster images. Links stay
clickable in the exported PDF. Images may be relative to the source directory (including
explicit `..` segments), absolute local paths, symbolic links, network shares, base64
`data:image` URLs, or remote `http(s)` URLs downloaded at export time. On Windows, verbatim
drive-absolute and UNC source directories (`\\?\...`) are normalized before relative image names
are resolved; POSIX filenames keep literal backslashes and non-drive verbatim namespaces stay
intact. Every image is bounded to
12 MiB as a raster image (24 MiB embedded in total), remote fetches time out after 8 seconds, and
transformed images stay under 24 million pixels. Raw HTML does not run. PDF preview images are
rasterized on demand from the already generated PDF.

## Install

Open Settings → Plugins, install the ZIP and enable Paper PDF. The first setup downloads a
private Python and the plugin's pinned dependencies into MDEditor's plugin data directory.
On every platform, PDF rendering uses Microsoft Edge or Google Chrome already installed on the
machine; MDEditor does not download a private Chromium. Install one of those browsers if neither
is present. The action appears under File → Export → Paper PDF.

## Typography

Paper PDF selects body and title fonts by document language. Latin and Cyrillic text prefers
Times New Roman. Simplified Chinese favors Hei for the main title and section headings, and
Song for the subtitle and body. Traditional Chinese favors Ming throughout. Japanese favors
Gothic for headings and Mincho for the subtitle and body. Korean prefers Batang or Myeongjo.
Arabic prefers Traditional Arabic or Naskh and flows right to left, with left-to-right formulas.
In English IEEE-style papers, the default title is 24 pt regular, section headings use centered
small caps, and third-level Markdown headings use italic. The optional subtitle uses the
body font at a smaller size than the default title. Chinese thesis body paragraphs use a
two-character first-line indent that stays out of inline formulas, quotes, lists, figures and
endnotes. Highlights render as a restrained print-safe tint matched to the selected preset, and
closing punctuation stays attached to the preceding formula or code span.

The printer uses available system fonts and embeds glyph subsets in the PDF. The source repository
keeps the font CSS, license texts and `fonts/assets.lock.json`; the 488 WOFF2 binaries are fetched
by the repository build workflow, SHA-256 checked and included in the release ZIP. System CJK
sans-serif fonts remain preferred for headings; when none is available, bundled serif bold keeps
the heading typography consistent instead of falling back to an unrelated family. The ZIP is
self-contained, and PDF export makes no runtime font requests. If a preferred
font is missing, it falls back to the next available family. For example, a Windows installation
may use Microsoft JhengHei, Yu Gothic and Malgun Gothic for Traditional Chinese, Japanese
and Korean where Ming, Mincho and Batang are unavailable.
The plugin includes STIX Two Math for formulas under the [SIL Open Font License](STIX-OFL.txt).
The source lock records the upstream URL and expected hash for each font asset.

Put long equations in separate `$$` blocks. `aligned`, `cases`, and matrix environments such as
`pmatrix` preserve their rows; optional row-break spacing such as `\\[2pt]` is ignored instead of
printing as formula text. CJK closing punctuation stays attached only to the single inline
formula or code span immediately before it, so printed lines never overflow into columns or
images. In the IEEE layout, display equations are centered within their column. Long chained equalities
are split into aligned rows when the relation marks are at the top level. Existing `aligned`,
`cases` and matrix rows are preserved. Equations stay within their own column. Oversized math is fitted inside measured wrappers without changing MathML font metrics;
the preview warns when fitting requires substantial reduction. Put wide derivations in
an `aligned` block or consecutive `$$` blocks.

References for the defaults include the [IEEE ARGENCON template](https://site.ieee.org/argencon/files/2015/09/argencon_template_a4.pdf),
the [China Agricultural University thesis guide](https://cem.cau.edu.cn/module/download/downfile.jsp?classid=0&filename=c806c54bfaac421c9103c7760d3a77f9.pdf),
the [National Taiwan Normal University Journal manuscript guide](https://jories.ntnu.edu.tw/Uploads/Lan/638339107138338933.pdf),
the [Kyushu Society of Agricultural Machinery template](https://kyushu.j-sam.org/wp-content/uploads/2025/05/f33dd76ed0ac15b3b962721461b78bfb.pdf),
the [Sogang thesis guide](https://gsm.sogang.ac.kr/gsm/academic01_1_05.html),
the [Bulletin of Bashkir State Medical University author guide](http://vestnikbgmu.ru/author),
and the [Qassim University Journal of Arabic and Human Sciences guidelines](https://jahs.qu.edu.sa/index.php/jah/jahspublic).
These references inform the presets; each venue has its own submission requirements.

## Document options

Optional YAML front matter supplies the title, subtitle, authors, abstract, keywords and language.

```yaml
---
title: A study of document layout
subtitle: A *controlled* comparison
authors: [Alice Wang, Bob Chen]
abstract: We compare single- and two-column layouts.
keywords: [Typography, PDF]
lang: en
---
```

The four `layout` values are `article` for a general journal, `ieee`, `thesis` and `manuscript`.
The older `article` and `ieee` values remain compatible.

Additional controls cover page margins, column gap and separator, body size, line spacing,
paragraph spacing, first-line indent, body and heading alignment, heading numbering, affiliations,
corresponding-author text and page-number placement. Page margin and column-gap values use
millimetres; `0` keeps the selected preset.

The review-manuscript preset uses double line spacing and continuous page numbers. It does not
claim physical line numbers because Chromium cannot create stable line numbers for reflowed print
pages.

Without a title, a leading level-one Markdown heading becomes the title, or the filename is used.
Use the **Title** group to edit multiple lines and select size, alignment, weight, italic and
font family. Edit the optional subtitle in the same group. Both fields accept inline Markdown
such as `**bold**` and `*italic*`. Set the size
to `0` to use the template default. **Document language** overrides detection
from the prose and is useful for mixed text or for choosing Traditional Chinese explicitly. Click
**Update preview** after changing the options and then **Save As** to save the generated file.

The CLI takes the same field IDs. For example, put `{"layout":"thesis","marginLeft":30,
"lineSpacing":"1.5","firstLineIndent":"2em","numberHeadings":true,"pageNumbers":"roman"}` in
`options.json`.

```sh
mdeditor plugin enable io.mdeditor.paper-pdf
mdeditor plugin run io.mdeditor.paper-pdf:export paper.md -o paper.pdf --options options.json
```

## Development

Use the plugin's isolated uv project environment from the repository root. It creates
`paper-pdf/.venv/`; no system Python packages are modified.

```sh
uv sync --project paper-pdf --locked
uv run --project paper-pdf python tools/build-plugin.py paper-pdf
python -m zipfile -e dist/io.mdeditor.paper-pdf-0.2.8.zip dist/paper-pdf-test
MDEDITOR_PAPER_PDF_ROOT="$PWD/dist/paper-pdf-test" uv run --project paper-pdf python -m unittest discover -s paper-pdf/tests -v
```

Install Microsoft Edge or Google Chrome before running the browser-backed tests. Paper PDF does
not need Playwright's managed Chromium download.

The first plugin build downloads the locked font assets into the ignored root `.cache/` directory
and verifies their SHA-256 hashes. To prefetch separately, run
`uv run --project paper-pdf python tools/build-plugin.py paper-pdf --prepare-fonts`.
`uv run --project paper-pdf python tools/build-plugin.py paper-pdf` builds the release ZIP under
the root `dist/` directory. The ZIP includes the fonts; the plugin never downloads them at runtime.

`entry.py` dispatches protocol operations. Implementation lives in `src/mdeditor_paper_pdf/`:

| Module | Responsibility |
| --- | --- |
| `markdown.py` | Front matter, language detection, Markdown and MathML |
| `images.py` | Local raster image embedding |
| `layout.py` | Typography, title options and print HTML |
| `pdf.py` | Equation fitting, Chromium printing and PDF previews |
| `protocol.py` | JSON result, progress and error messages |

The host invokes `entry.py` with `python -I`. The entry point explicitly adds its own installed
directory for local package imports; the working directory and `PYTHONPATH` stay excluded.
`print.css`, font CSS and licenses remain in source; the release ZIP adds the hash-verified binaries.

## Tests

Run the commands above against the extracted archive. In PowerShell, set
`$env:MDEDITOR_PAPER_PDF_ROOT` to the absolute extracted plugin directory before running unittest. This checks front matter, language
detection, inline math, title layout, selectable text, two columns, page numbering and rasterization.
Printing does not require a TeX engine.
