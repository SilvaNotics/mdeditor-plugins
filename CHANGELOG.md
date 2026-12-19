# Changelog

## 0.2.8 — 2026-12-19

- Normalize Windows verbatim source directories (`\\?\E:\...`) before resolving images, so
  parent-relative attachments such as `../attachments/note/01.jpg` load when the desktop app
  passes its canonical document directory. Previously every such image was skipped, printing
  only its alt text; the desktop host now also passes a normal display path. Only Windows
  drive-absolute and case-insensitive UNC prefixes are stripped; POSIX filenames stay literal
  and non-drive verbatim namespaces such as volume GUIDs are left intact.
- Bump the plugin build and remote-image user agent to 0.2.8.

## 0.2.7 — 2026-12-19

- Keep CJK closing punctuation attached only to the single inline formula or code span
  immediately before it. A lazy pattern previously wrapped whole paragraphs in one nowrap span,
  overflowing narrow columns and overprinting lines and images in all layouts.
- Drop optional spacing lengths such as `\\[2pt]` after LaTeX row breaks, so `cases` and other
  multi-row formulas print clean rows instead of literal `[2pt]` markers.
- Bump the plugin build and remote-image user agent to 0.2.7.

## 0.2.6 — 2026-12-19

- Render task-list checkboxes without Python 3.12-only f-string syntax so the plugin's declared
  Python 3.11 range also imports and prints task lists correctly.
- Bump the plugin build and remote-image user agent to 0.2.6.

## 0.2.5 — 2026-12-19

- Download and embed remote `http(s)` images at export time, bounded to 12 MiB per image with
  an 8-second timeout and the existing 24 MiB embedded-image and 24-million-pixel limits.
- Follow symbolic links and junctions and read local images from network shares/UNC paths instead
  of rejecting them before access; `file:` URLs also resolve as local image paths.
- Keep explicit `..` segments, absolute paths, base64 data images, format detection from bytes and
  warning reporting for failed remote or unreadable images.

## 0.2.4 — 2026-12-18

- Render `==highlight==` as `<mark>` with a restrained, print-safe highlight tint for each paper
  preset. Highlights may contain bold, italic and other inline formatting; code spans and link
  labels stay literal.
- Turn bare `http(s)://` and `www.` URLs in prose, lists, tables and endnotes into clickable PDF
  link annotations, alongside Markdown links and endnote links.
- Embed images referenced from explicit parent-relative paths, absolute local paths and base64
  `data:image` URLs, not only same-directory paths. Symlinks and network shares remain refused,
  and remote URLs remain skipped with a warning.
- Fix Chinese thesis layout for complex documents: stop the paragraph first-line indent from being
  inherited into inline formulas (which shifted every formula by two characters and stretched
  surrounding lines), keep closing punctuation attached to preceding inline formulas/code, center
  figures and captions, keep endnotes flush and remove return arrows, and render task lists as
  checkboxes instead of literal `[ ]` markers.

## 0.2.3 — 2026-12-17

- Use the system Microsoft Edge or Google Chrome for PDF rendering on Windows, macOS and Linux.
  Paper PDF no longer provisions or falls back to Playwright's managed Chromium, which could stall
  during first-time setup. A machine with neither browser reports a clear error instead.
- Keep the PDF warning list within the plugin protocol's 50-entry limit when skipped images and
  oversized display equations appear in the same export.

## 0.2.2 — 2026-12-09

- Reuse installed Microsoft Edge or Google Chrome for PDF rendering on
  Windows, with managed Chromium retained as a fallback.
- Avoid a separate browser download during first-time plugin setup on Windows
  while preserving offline export and the existing PDF layout.

## 0.2.1 — 2026-12-09

- Fix section numbering when the leading level-one heading becomes the paper
  title and the body starts with a level-two heading.
- Expand packaged export tests across composed inline formatting, nested lists,
  quotations, tables, code, formulas, footnotes, PNG/JPEG/GIF/WEBP images,
  every preset, professional layout overrides and hostile metadata.

## 0.2.0 — 2026-12-09

- Add general journal, IEEE, Chinese thesis and review-manuscript presets.
- Add page margin, typography, heading numbering, column separator, affiliation,
  corresponding-author and page-number placement controls.
- Reduce the offline archive by removing duplicate CJK sans-serif families and
  selecting font CSS by document language.
