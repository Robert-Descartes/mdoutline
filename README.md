# mdoutline

**English** | [简体中文](README.zh-CN.md)

**Markdown chapters → one print-quality PDF with exact outline bookmarks, or one styled Word document.**

Point it at a markdown file, or a folder of `*.md` chapter files. It stitches
them into a styled HTML document (cover, clickable table of contents, page
headers/footers), prints it to PDF with a Chromium engine, and writes the PDF
outline so every heading shows up in the bookmarks panel of your PDF viewer —
at the right page, by construction.

## Why this exists

Chromium's print-to-PDF drops the document outline: the resulting PDF has no
bookmarks. Existing workarounds guess heading pages back from font sizes,
which breaks as soon as pagination drifts.

mdoutline takes another route: the rendered table of contents consists of
internal hyperlinks, and Chromium resolves each link to a concrete page while
printing. The bookmark step reads those GoTo link annotations back out of the
PDF — the target page of every heading is already stored in the file, so
bookmark positions are exact and immune to font/pagination changes. Only
headings that never made it into the TOC fall back to a font-size heuristic.

The default theme is CJK-friendly out of the box (serif body, sans headings,
print-oriented tables and code blocks), and works equally well for plain
Latin documents. LaTeX math and mermaid diagrams work out of the box too
(see [Math and diagrams](#math-and-diagrams)).

The same Markdown can be exported to a Word (.docx) document with built-in theme styles and editable native Word equations via `mdoutline docx` (see [Word export](#word-export-docx)).

## Install

Requires Python 3.10+.

```bash
pip install .                    # from a checkout of this repository
playwright install chromium      # one-time browser download (~170 MB)
```

mdoutline is not yet on PyPI; `pip install mdoutline` will work the
same way once it is published.

To use an existing Chrome/Chromium/Edge instead of the bundled browser:

```bash
export MDOUTLINE_BROWSER="/path/to/chrome"
```

## Quickstart

```bash
mdoutline notes.md                     # one markdown file
mdoutline examples/demo -o demo.pdf    # a directory of chapter files
mdoutline docx examples/demo -o demo.docx   # the same book as Word
```

That single command runs all three stages atomically — re-rendering can
never leave you with a bookmark-less PDF. SRC is either:

- **a single markdown file**: every `#` heading acts as one chapter, every
  `##` as a subsection; both levels get bookmarks;
- **a "book"**: a directory of `*.md` chapters ordered by filename, plus an
  optional `book.toml`:

```
mybook/
  book.toml
  chapters/
    01-intro.md
    02-methods.md
    03-results.md
```

  Run `mdoutline mybook/chapters -o mybook.pdf` (or from `mybook/`, simply
  `mdoutline chapters`). A `book.toml` placed next to a single file is
  honoured too.

## Configuration (book.toml)

All keys live under `[book]`; every one is optional.

| Key | Default | Meaning |
|---|---|---|
| `title` | directory name | cover + page-header title |
| `subtitle` | — | cover subtitle, header right side |
| `authors` | — | cover meta table |
| `date` | today | cover meta table |
| `summary` | — | cover summary paragraph |
| `lang` | `"zh-CN"` | `<html lang>` of the document |
| `cover` | `true` | render a cover page |
| `toc_title` | `"Contents"` | TOC page title |
| `header_left` / `header_right` | `"{title}"` / `"{subtitle}"` | running header; supports `{title}`, `{subtitle}` |
| `footer_format` | `"{page} / {pages}"` | running footer; supports `{page}`, `{pages}` |
| `page_format` | `"A4"` | any Chromium page format (`A4`, `Letter`, ...) |
| `margin_top_mm` ... `margin_right_mm` | 18/16/16/16 | page margins in mm |
| `css` | — | extra CSS file appended after the theme |
| `browser_path` | — | Chromium executable (env `MDOUTLINE_BROWSER` wins) |
| `settle_ms` | `500` | wait after fonts load; raise if pagination looks unstable |

## Commands

```
mdoutline SRC [-o OUT.pdf] [--config book.toml] [--keep-html]
    the default command: build + render + bookmarks in one atomic run;
    SRC is a markdown file, a chapters directory or a book directory

mdoutline build SRC [-o OUT.html] [--config book.toml]
    markdown -> styled HTML (cover, TOC, section ids)

mdoutline render IN.html [-o OUT.pdf] [--config book.toml]
    HTML -> PDF (no bookmarks written)

mdoutline bookmarks IN.pdf --html IN.html
    write outline bookmarks into an existing PDF

mdoutline docx SRC [-o OUT.docx] [--config book.toml]
    markdown -> styled Word document (native OMML equations)
```

## How heading ids work

Numeric headings keep readable anchors: `# 7 Title` → `sec-7`, `## 7.9 Sub`
→ `sec-7-9`, so cross-links like `[see 7.9](#sec-7-9)` work. Any other
heading gets a slug id. If two headings would produce the same id (a repeated
section number, say), the second gets a `-2` suffix and a warning on stderr —
a duplicated number degrades to a nudge instead of silently hijacking both
TOC links.

## Math and diagrams

LaTeX math — `$E = mc^2$` inline, `$$...$$` display — is typeset by a bundled
KaTeX, and ```` ```mermaid ```` fences are drawn by a bundled mermaid.js. Both
are inlined into the generated HTML, so rendering stays fully offline, and
both are pulled in only when the book actually uses them: a book without math
or diagrams embeds neither bundle (beyond a ~2.3 KB readiness script).
Relative image paths (`![](pic.png)`) are resolved
against the chapter file and rewritten to absolute file URIs, so images
survive the temp-directory hop. A literal dollar sign that math mode would
swallow — a price range, say — escapes with a backslash (`\$5-\$10`). Math
inside a heading renders in the chapter body; the TOC and the PDF outline
omit it, which keeps bookmark matching exact. Version pins, licenses and
payload checksums live in [THIRD_PARTY.md](THIRD_PARTY.md).

## Word export (docx)

```bash
mdoutline docx notes.md                         # notes.docx next to notes.md
mdoutline docx examples/demo -o demo.docx
mdoutline docx mybook --config mybook/book.toml
```

The Word backend shares Markdown parsing, chapter splitting, heading anchors and image resolution with the PDF pipeline, then maps the rendered HTML to WordprocessingML:

- **Headings**: `#` to `######` become Word's built-in Heading 1 to Heading 6, so the navigation pane and outline view pick them up; heading bookmarks keep internal links such as `[see 7.9](#sec-7-9)` clickable. Levels 1–2 are included in the TOC by default (`toc_depth` changes this).
- **Formulas**: `$...$` and `$$...$$` become native Word equations (OMML) that can be edited on double-click, without Microsoft Office or MML2OMML.XSL. A formula the converter rejects is kept as literal `$...$` text with a warning on stderr; `strict_formulas = true` aborts the build instead; `formula_mode = "text"` disables conversion altogether. The `aligned` environment is normalized to `align`. Coverage follows the latex2mathml and mathml-to-omml libraries, not every LaTeX package.
- **Images**: relative paths resolve against the chapter file; PNG/JPEG/GIF/BMP/TIFF embed directly, SVG/WebP are rasterized to PNG by Chromium, and `http(s)` images are downloaded with a 15 s timeout. Images scale down to the content width (`image_max_width_cm` caps it further); `alt` text becomes the picture description.
- **mermaid**: ```` ```mermaid ```` fences are rendered by the bundled mermaid.js through Chromium and embedded as PNG (`mermaid_scale` sets the pixel ratio); a failed diagram falls back to a code block with a warning.
- **Cover and TOC**: `[book]`'s `title`/`subtitle`/`authors`/`date`/`summary`/`cover`/`toc_title` are reused. The TOC is a Word field (`TOC \o "1-2" \h \z \u`); by default `w:updateFields` is written so Word refreshes fields on open. You can also right-click the TOC and choose Update Field or press F9 (WPS/LibreOffice may show the placeholder until updated). Page numbers come from Word's layout and need not match the PDF; the cover page has no header or footer.
- **Headers and footers**: `header_left`, `header_right` and `footer_format` support `{title}`, `{subtitle}`, `{page}`, `{pages}`; page numbers use PAGE / NUMPAGES fields.

### [docx] settings

Word-only settings live in the `[docx]` table of `book.toml`; shared settings stay in `[book]`. Explicit `[book]` margins, `page_format`, header and footer formats override the theme defaults; otherwise the theme defaults apply. `css` and `settle_ms` are PDF-only. `browser_path` (or `MDOUTLINE_BROWSER`) is also used for mermaid and vector image rasterization.

| Key | Default | Meaning |
|---|---|---|
| `theme` | `"gongwen"` | built-in theme: `gongwen` or `github` |
| `body_font` | theme default | body font (CJK font name); empty keeps the theme value |
| `heading_font` | theme default | font for every heading level; empty keeps the theme value |
| `title_font` | theme default | cover title font; empty keeps the theme value |
| `body_size_pt` | `0` | body size in pt; `0` keeps the theme value |
| `line_spacing` | `0` | line spacing multiple (e.g. `1.5`); `0` keeps the theme value |
| `image_max_width_cm` | `0` | image maximum width in cm; `0` means the full content width |
| `formula_mode` | `"omml"` | `omml` for native equations; `text` keeps the LaTeX source |
| `strict_formulas` | `false` | `true` aborts the build on any formula that cannot be converted |
| `mermaid_scale` | `2.0` | pixel ratio for mermaid and SVG/WebP screenshots |
| `toc_depth` | `2` | deepest heading level included in the TOC field (1–6) |
| `update_fields` | `true` | write `w:updateFields` into `settings.xml` so Word refreshes fields on open |

```toml
[docx]
theme = "github"          # or "gongwen"
# body_font = "Microsoft YaHei"
# heading_font = "Microsoft YaHei"
# title_font = "Microsoft YaHei"
# body_size_pt = 11
# line_spacing = 1.5
# image_max_width_cm = 14
# formula_mode = "omml"   # or "text"
# strict_formulas = false
# mermaid_scale = 2.0
# toc_depth = 2
# update_fields = true
```

### Built-in themes

- `gongwen` (default): follows the typographic conventions of GB/T 9704-2012 for Chinese official documents — A4, 37/35/28/26 mm margins, 3-hao FangSong body, fixed 28.8 pt line pitch, 2-character first-line indent, Hei/Kai/FangSong headings and a `— page —` footer; it only names fonts installed on the reader's machine (FangSong, Hei, Kai, SimSun) and never embeds font files.
- `github`: a clean technical-document look — Microsoft YaHei / Segoe UI sans-serif headings, 11 pt body, 1.5 line spacing, light gray table rules, light gray code background, and a bottom rule under Heading 1/2.

Both themes are original OOXML style definitions written for this project: no third-party CSS or assets are copied and no font files are embedded. If a reader lacks the named fonts, override `body_font`, `heading_font` or `title_font` under `[docx]`.

Current limitations: table `colspan`/`rowspan` is not handled; paragraphs containing formulas or images use "at least" line spacing instead of the theme's fixed pitch so content is not clipped, so their pagination differs slightly from plain paragraphs; TOC page numbers depend on Word updating fields; footnotes are not supported; complex LaTeX coverage depends on the converter libraries above.

## Dependencies and licensing

mdoutline itself is MIT-licensed; its Python sources contain no third-party
code, while generated documents may embed vendored web assets (see
[THIRD_PARTY.md](THIRD_PARTY.md)). It has seven runtime dependencies, each
pulled from PyPI at install time:

| Package | License | Role |
|---|---|---|
| markdown | BSD-3-Clause | Markdown -> HTML |
| pymdown-extensions | MIT | `~~deletion~~` markup, math spans, mermaid fences |
| playwright | Apache-2.0 | drives the Chromium print engine |
| pymupdf | **AGPL-3.0** | reads TOC link annotations, writes the outline |
| python-docx | MIT | builds the Word document (WordprocessingML) |
| latex2mathml | MIT | LaTeX -> MathML for Word equations |
| mathml-to-omml | MIT | MathML -> OMML for Word equations |

PyMuPDF is the one to be aware of: it is AGPL-3.0 (Artifex sells a commercial
license). Running mdoutline locally to build your own PDFs distributes nothing
and triggers no AGPL obligations. If you redistribute mdoutline **bundled with
its dependencies** (container image, frozen app), the AGPL terms apply to that
distribution as far as PyMuPDF is concerned, and network services built on such
a bundle fall under AGPL's source-disclosure clause. A permissively-licensed
PDF backend would remove this caveat entirely — contributions welcome.

## Development

```bash
pip install -e .
python tests/test_smoke.py    # end-to-end: builds the demo book, checks every bookmark lands
python tests/test_docx.py     # Word export: styles, OMML equations, images, mermaid, TOC fields
```

## License

[MIT](LICENSE)
