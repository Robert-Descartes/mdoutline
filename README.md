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
pip install mdoutline            # from PyPI
playwright install chromium      # one-time browser download (~170 MB)
```

For an isolated CLI install, `pipx install mdoutline` or `uv tool install mdoutline` works too.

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

The Word backend writes native editable Word equations (OMML) from `$...$` / `$$...$$`, embeds images (PNG/JPEG/GIF/BMP/TIFF directly; SVG/WebP via Chromium), rasterizes mermaid diagrams, uses Word's built-in Heading 1–6 styles with bookmarks and internal links, and adds a TOC field plus header/footer fields. Built-in `gongwen` and `github` themes are available through `[docx]` in `book.toml`; see [docs/word.md](docs/word.md) for the full configuration, theme details and current limitations.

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

PyMuPDF is AGPL-3.0 (Artifex offers a commercial license); review its terms before redistributing a bundle that includes it. See [THIRD_PARTY.md](THIRD_PARTY.md) for licensing notes.

## Development

```bash
pip install -e .              # editable install from this checkout
python tests/test_smoke.py    # end-to-end: builds the demo book, checks every bookmark lands
python tests/test_docx.py     # Word export: styles, OMML equations, images, mermaid, TOC fields
```

## License

[MIT](LICENSE)
