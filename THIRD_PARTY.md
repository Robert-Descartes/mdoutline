# Third-party assets

Files under `src/mdoutline/assets/vendor/` are embedded into the generated
HTML **only when the book actually uses the feature** (math syntax pulls the
KaTeX bundle, a ` ```mermaid ` fence pulls mermaid); books without them get a
tiny readiness script and nothing else. Everything is inlined, so generated
documents render fully offline.

| Asset | Version | License (text vendored next to it) | Upstream |
| --- | --- | --- | --- |
| KaTeX: `katex/katex.min.js`, `katex/katex.min.css`, `katex/auto-render.min.js` | 0.19.1 | MIT (`katex/LICENSE`) | https://github.com/KaTeX/KaTeX |
| KaTeX woff2 fonts: `katex/fonts/*.woff2` (20 files) | 0.19.1 | SIL Open Font License 1.1, per upstream's font licensing; canonical text in `katex/LICENSE.fonts` (SPDX copy) | https://github.com/KaTeX/KaTeX |
| mermaid UMD build: `mermaid.min.js` | 9.4.3 | MIT (`LICENSE.mermaid`) | https://github.com/mermaid-js/mermaid |

Fetched from jsDelivr on 2026-11-23. SHA-256 checksums of the JavaScript/CSS
payloads:

```
e5372d199bcdae8b4de71d0f7ceba72a4ba12774a27c60a6f1f77d03b3228ee4  katex/auto-render.min.js
00e0b094171b07f58422075f469b4feac2b2f7bce1aeec943c08da4d697f4dcf  katex/katex.min.css
fa140498b8cfc8302cbe5e7cb1bdbc1f952bc38b3fa258ede09e73edbf9a74bc  katex/katex.min.js
7b4a37258b1d8ea29a8dff5e39edb61618a8612cfd5a87d163874b2a8dc5e9da  mermaid.min.js
```

The mermaid payload is upstream's official single-file UMD build: besides
mermaid's own MIT code it embeds its runtime dependency tree (d3, dagre,
cytoscape, dompurify and others; see
https://cdn.jsdelivr.net/npm/mermaid@9.4.3/package.json). `LICENSE.mermaid`
is upstream's MIT text for the package; redistributing the bundle should also
honor the embedded components' own licenses as declared there.

Upgrade policy: one pinned version per mdoutline release; refresh the files,
the bundled license texts and this table in the same commit.

## Word export

No new third-party code or assets are vendored for the Word export. The two
built-in themes are original OOXML style definitions (see
`src/mdoutline/docx_theme.py`); no third-party CSS, templates or font files are
copied or embedded — Word uses fonts installed on the reader's machine. The
mermaid bundle listed above is reused to rasterize diagrams to PNG. Formula
conversion uses the PyPI packages latex2mathml (MIT) and mathml-to-omml (MIT),
and `.docx` packaging uses python-docx (MIT) with its transitive dependency
lxml (BSD-3-Clause); all are installed from PyPI at install time and are not
part of the source tree.

## Licensing notes

mdoutline itself is MIT-licensed. Its runtime dependencies are installed from PyPI under their own licenses; the [README](README.md) lists them. PyMuPDF is AGPL-3.0 (Artifex offers a commercial license). Redistributing mdoutline bundled with its dependencies (container image, frozen application) is subject to PyMuPDF's AGPL terms, and network services built on such a bundle fall under AGPL's source-disclosure clause.
