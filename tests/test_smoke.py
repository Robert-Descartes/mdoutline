# -*- coding: utf-8 -*-
"""End-to-end smoke test: build the demo book and verify bookmark landing.

Run:  python tests/test_smoke.py
Needs: pip install -e . && playwright install chromium  (or set MDOUTLINE_BROWSER)
Covers: duplicate ids, conditional KaTeX/mermaid inlining, image path rewrite,
rendered math/diagram output and bookmark landing.
"""
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

import pymupdf  # noqa: E402
from mdoutline.bookmarks import _norm  # noqa: E402
from mdoutline.cli import main  # noqa: E402

DEMO = REPO / "examples" / "demo"


def check_duplicate_ids(tmp: Path) -> None:
    """Two identical numeric headings must get distinct ids + a warning."""
    src = tmp / "dup"
    src.mkdir()
    (src / "a.md").write_text("# 1 One\n\n## 1.1 Same\n\ntext\n", encoding="utf-8")
    (src / "b.md").write_text("# 2 Two\n\n## 1.1 Same number again\n\ntext\n", encoding="utf-8")
    from mdoutline.htmlbuild import build_html
    from mdoutline.config import BookConfig
    out = tmp / "dup.html"
    build_html(src, out, BookConfig(title="dup"))
    html = out.read_text(encoding="utf-8")
    assert html.count('id="sec-1-1"') == 1, "first sec-1-1 should keep the plain id"
    assert 'id="sec-1-1-2"' in html, "duplicate heading should get a suffixed id"
    print("PASS duplicate-id handling")


def check_e2e(tmp: Path) -> None:
    pdf = tmp / "demo.pdf"
    rc = main(["make", str(DEMO), "-o", str(pdf)])
    assert rc == 0, "mdoutline make exited nonzero"
    assert pdf.is_file() and pdf.stat().st_size > 10_000, "pdf missing or suspiciously small"

    doc = pymupdf.open(pdf)
    try:
        toc = doc.get_toc()
        assert len(toc) >= 12, f"expected >=12 bookmarks, got {len(toc)}"

        # first page carrying the TOC title is the TOC page; no heading lives
        # there, so a bookmark landing at/before it is a mis-landing
        toc_page = next((i + 1 for i in range(len(doc))
                         if "Contents" in doc[i].get_text()), 0)

        missed = []
        for lvl, title, page in toc:
            if page <= toc_page:
                missed.append((title, page))
                continue
            text = _norm(doc[page - 1].get_text())
            probe = _norm(title)
            probe = probe[-8:] if len(probe) > 8 else probe
            if probe not in text:
                missed.append((title, page))
        assert not missed, f"bookmarks not landing on their heading page: {missed}"

        full = "".join(doc[i].get_text() for i in range(len(doc)))
        pages = len(doc)

        # math must be typeset: raw LaTeX commands gone, fraction bars drawn;
        # the last match skips the TOC page, which also lists "Display math"
        math_pages = [i for i in range(len(doc)) if "Display math" in doc[i].get_text()]
        assert math_pages, "math chapter page not found in pdf"
        # fraction bars are thin wide rules; code backgrounds are tall rects
        bars = [d for d in doc[math_pages[-1]].get_drawings()
                if d["rect"].height < 2 and d["rect"].width > 20]
        assert bars, "no thin fraction bars on the display-math page"
    finally:
        doc.close()
    for probe in ("mdoutline Demo Book", "Contents", "中文排版验证", "Deletion marks",
                  "Write Markdown"):
        assert probe in full, f"expected content missing from pdf: {probe!r}"
    for raw in ("\\frac", "pmatrix", "graph TD", "sequenceDiagram"):
        assert raw not in full, f"unrendered source leaked into pdf: {raw!r}"
    assert "mermaid render failed" not in full, "mermaid rendering failed inside the pdf"
    print(f"PASS e2e: {pages} pages, {len(toc)} bookmarks, all landing exactly")


def check_single_file(tmp: Path) -> None:
    """Bare invocation (no subcommand) on one file with multi-level headings."""
    pdf = tmp / "cjk.pdf"
    rc = main([str(DEMO / "chapters" / "03-cjk.md"), "-o", str(pdf)])
    assert rc == 0, "bare mdoutline <file.md> exited nonzero"
    assert pdf.is_file() and pdf.stat().st_size > 10_000, "single-file pdf missing or tiny"

    doc = pymupdf.open(pdf)
    try:
        toc = doc.get_toc()
        assert len(toc) >= 4, f"expected >=4 bookmarks for the single file, got {len(toc)}"
        # single-page-TOC heuristic: exclude landings at/before the first page
        # carrying the TOC title (multi-page TOCs are a known limitation)
        toc_page = next((i + 1 for i in range(len(doc))
                         if "Contents" in doc[i].get_text()), 0)
        missed = []
        for lvl, title, page in toc:
            if page <= toc_page:
                missed.append((title, page))
                continue
            text = _norm(doc[page - 1].get_text())
            probe = _norm(title)
            probe = probe[-8:] if len(probe) > 8 else probe
            if probe not in text:
                missed.append((title, page))
        assert not missed, f"single-file bookmarks not landing: {missed}"
    finally:
        doc.close()
    print("PASS single-file bare invocation")


def check_feature_html(tmp: Path) -> None:
    """Demo html inlines KaTeX/mermaid conditionally and hooks readiness."""
    from mdoutline.config import BookConfig
    from mdoutline.htmlbuild import build_html
    out = tmp / "demo-feature.html"
    build_html(DEMO / "chapters", out, BookConfig(title="demo"))
    html = out.read_text(encoding="utf-8")
    assert 'class="arithmatex"' in html, "math spans missing"
    assert '<pre class="mermaid">' in html, "mermaid fences missing"
    assert "__mdoutlineDone" in html, "readiness hook missing"
    assert html.count("<style>") == 2, "katex css not injected (or duplicated)"
    assert html.count("<script>") == 4, "expected katex + auto-render + mermaid + readiness"
    assert "data:font/woff2;base64" in html, "katex fonts not inlined"
    assert "url(fonts/" not in html, "font urls left relative"
    print("PASS feature html (conditional inline + readiness hook)")


def check_plain_html(tmp: Path) -> None:
    """A book without math/mermaid must embed neither bundle.

    Structural assertions only: the readiness script legitimately mentions
    feature names, so substring markers from the bundles would never work.
    """
    src = tmp / "plain"
    src.mkdir()
    (src / "01-plain.md").write_text("# 1 Plain\n\nJust words, one plus one.\n",
                                     encoding="utf-8")
    from mdoutline.config import BookConfig
    from mdoutline.htmlbuild import _head_extras, build_html
    extras = _head_extras("")
    assert extras.count("<script>") == 1, "mathless book must carry only the readiness script"
    assert "data:font/woff2" not in extras, "katex fonts leaked into the readiness-only output"

    out = tmp / "plain.html"
    build_html(src, out, BookConfig(title="plain"))
    html = out.read_text(encoding="utf-8")
    assert html.count("<style>") == 1, "katex css leaked into a mathless book"
    assert html.count("<script>") == 1, "a bundle leaked into a mathless book"
    assert "__mdoutlineDone" in html, "readiness hook missing"
    print("PASS plain book injects neither bundle")


def check_heading_math(tmp: Path) -> None:
    """Inline math inside a heading must not break exact bookmark landing."""
    src = tmp / "hmath"
    src.mkdir()
    (src / "01-h.md").write_text(
        "# 1 The $x^2$ equation\n\nBody math $a+b$ and plain text.\n", encoding="utf-8")
    pdf = tmp / "hmath.pdf"
    rc = main(["make", str(src), "-o", str(pdf)])
    assert rc == 0, "heading-math book make exited nonzero"
    doc = pymupdf.open(pdf)
    try:
        toc = doc.get_toc()
        assert toc, "no bookmarks written"
        toc_page = next((i + 1 for i in range(len(doc))
                         if "Contents" in doc[i].get_text()), 0)
        bad = [t for t in toc if t[2] <= toc_page]
        assert not bad, f"math headings mis-landed onto cover/TOC: {bad}"
        assert len(toc) == 1, f"expected exactly one bookmark, got {toc}"
        assert toc[0][2] == toc_page + 1, "math heading not on the first chapter page"
    finally:
        doc.close()
    print("PASS heading math keeps exact bookmark landing")


def check_multih1_file(tmp: Path) -> None:
    """A single file with several h1 headings yields a chapter per h1."""
    import contextlib
    import io

    src = tmp / "multi.md"
    src.write_text(
        "# 1 First\n\ntext one\n\n## 1.1 Sub one\n\ntext\n\n"
        "# 2 Second\n\ntext two\n\n## 2.1 Sub two\n\ntext\n",
        encoding="utf-8")
    pdf = tmp / "multi.pdf"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main([str(src), "-o", str(pdf)])
    assert rc == 0, "multi-h1 file make exited nonzero"
    stats = buf.getvalue()
    assert "4 bookmarks (4 exact from TOC links)" in stats, stats.strip()
    print("PASS multi-h1 single file (every h1 is a chapter, all exact)")


def check_images(tmp: Path) -> None:
    """Relative image paths are rewritten to absolute file URIs and embedded."""
    import base64

    src = tmp / "imgbook"
    (src / "chapters").mkdir(parents=True)
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
        "AAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    (src / "chapters" / "pixel.png").write_bytes(png)
    (src / "chapters" / "01-img.md").write_text("# 1 Image\n\n![](pixel.png)\n",
                                                encoding="utf-8")

    from mdoutline.config import BookConfig
    from mdoutline.htmlbuild import build_html
    html_path = tmp / "img.html"
    build_html(src / "chapters", html_path, BookConfig(title="img"))
    html = html_path.read_text(encoding="utf-8")
    assert 'src="file:///' in html, "relative img src was not rewritten"

    pdf = tmp / "img.pdf"
    rc = main(["make", str(src / "chapters"), "-o", str(pdf)])
    assert rc == 0, "image-book make exited nonzero"
    doc = pymupdf.open(pdf)
    try:
        imgs = [im for i in range(len(doc)) for im in doc[i].get_images()]
        assert imgs, "image not embedded in pdf"
    finally:
        doc.close()
    print("PASS image path rewrite + embed")


def main_test() -> None:
    with tempfile.TemporaryDirectory(prefix="mdoutline-test-") as td:
        tmp = Path(td)
        check_duplicate_ids(tmp)
        check_feature_html(tmp)
        check_plain_html(tmp)
        check_heading_math(tmp)
        check_e2e(tmp)
        check_single_file(tmp)
        check_multih1_file(tmp)
        check_images(tmp)
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main_test()
