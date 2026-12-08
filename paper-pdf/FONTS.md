# Paper PDF fonts

Font preferences follow common journal and thesis templates, while the bundled faces provide
consistent glyph coverage when a system font is unavailable. A target publisher's own template
takes precedence because there is no single font standard shared by every journal or language.

| Text | Preferred system families | Bundled fallback |
| --- | --- | --- |
| Latin and Cyrillic | Times New Roman, Liberation Serif | STIX Two Text |
| Mathematics | STIX Two Math | STIX Two Math |
| Simplified Chinese | SimSun / Song, SimHei | Noto Serif SC, Noto Sans SC |
| Traditional Chinese | PMingLiU / Ming, Microsoft JhengHei | Noto Serif TC, Noto Sans TC |
| Japanese | Yu Mincho / Mincho, Yu Gothic / Gothic | Noto Serif JP, Noto Sans JP |
| Korean | Batang / Myeongjo, Malgun Gothic | Noto Serif KR, Noto Sans KR |
| Arabic | Traditional Arabic, Naskh | Noto Naskh Arabic, Noto Sans Arabic |

The original platform families remain first in the CSS lists. The bundled families are local,
offline fallbacks; Chromium loads only the WOFF2 subsets needed by the document and embeds the
used glyphs in the PDF. The unchanged font files are grouped under `fonts/font-files/` by family;
the adjacent CSS files map Unicode ranges to those assets. The print process serves them from the
plugin itself and blocks all other network requests.

The Noto and STIX Two Text families are distributed under SIL Open Font License 1.1. Their
per-family notices and licenses are in `fonts/licenses/`; the existing STIX Two Math notice and
license are in `STIX-OFL.txt`.
