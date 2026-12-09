# Changelog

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
