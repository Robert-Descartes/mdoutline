# Word export (docx)

`mdoutline docx` turns a Markdown file or a book directory into a styled Word document. It shares Markdown parsing, chapter splitting, heading anchors and image resolution with the PDF pipeline. See the [README](../README.md) for installation, the shared `[book]` settings and the PDF commands.

```bash
mdoutline docx notes.md                         # notes.docx next to notes.md
mdoutline docx examples/demo -o demo.docx
mdoutline docx mybook --config mybook/book.toml
```

The Word backend maps the rendered chapter HTML to WordprocessingML:

- **Headings**: `#` to `######` become Word's built-in Heading 1 to Heading 6, so the navigation pane and outline view pick them up; heading bookmarks keep internal links such as `[see 7.9](#sec-7-9)` clickable. Levels 1–2 are included in the TOC by default (`toc_depth` changes this).
- **Formulas**: `$...$` and `$$...$$` become native Word equations (OMML) that can be edited on double-click, without Microsoft Office or MML2OMML.XSL. A formula the converter rejects is kept as literal `$...$` text with a warning on stderr; `strict_formulas = true` aborts the build instead; `formula_mode = "text"` disables conversion altogether. The `aligned` environment is normalized to `align`. Coverage follows the latex2mathml and mathml-to-omml libraries, not every LaTeX package.
- **Images**: relative paths resolve against the chapter file; PNG/JPEG/GIF/BMP/TIFF embed directly, SVG/WebP are rasterized to PNG by Chromium, and `http(s)` images are downloaded with a 15 s timeout. Images scale down to the content width (`image_max_width_cm` caps it further); `alt` text becomes the picture description.
- **mermaid**: ```` ```mermaid ```` fences are rendered by the bundled mermaid.js through Chromium and embedded as PNG (`mermaid_scale` sets the pixel ratio); a failed diagram falls back to a code block with a warning.
- **Cover and TOC**: `[book]`'s `title`/`subtitle`/`authors`/`date`/`summary`/`cover`/`toc_title` are reused. The TOC is a Word field (`TOC \o "1-2" \h \z \u`); by default `w:updateFields` is written so Word refreshes fields on open. You can also right-click the TOC and choose Update Field or press F9 (WPS/LibreOffice may show the placeholder until updated). Page numbers come from Word's layout and need not match the PDF; the cover page has no header or footer.
- **Headers and footers**: `header_left`, `header_right` and `footer_format` support `{title}`, `{subtitle}`, `{page}`, `{pages}`; page numbers use PAGE / NUMPAGES fields.

## [docx] settings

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

## Built-in themes

- `gongwen` (default): follows the typographic conventions of GB/T 9704-2012 for Chinese official documents — A4, 37/35/28/26 mm margins, 3-hao FangSong body, fixed 28.8 pt line pitch, 2-character first-line indent, Hei/Kai/FangSong headings and a `— page —` footer.
- `github`: a clean technical-document look — Microsoft YaHei / Segoe UI sans-serif headings, 11 pt body, 1.5 line spacing, light gray table rules, light gray code background, and a bottom rule under Heading 1/2.

Themes only reference fonts installed on the reader's machine; no font files are embedded. If the named fonts are missing, override `body_font`, `heading_font` or `title_font` under `[docx]`.

## Current limitations

Table `colspan`/`rowspan` is not handled; paragraphs containing formulas or images use "at least" line spacing instead of the theme's fixed pitch so content is not clipped, so their pagination differs slightly from plain paragraphs; TOC page numbers depend on Word updating fields; footnotes are not supported; complex LaTeX coverage depends on the converter libraries above.
