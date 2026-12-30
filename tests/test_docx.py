# -*- coding: utf-8 -*-
"""Word export tests: style mapping, OMML, images, mermaid, TOC fields.

Run:  python tests/test_docx.py
Needs: pip install -e . && playwright install chromium (or set MDOUTLINE_BROWSER)
"""
import base64
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

from mdoutline.cli import main  # noqa: E402

DEMO = REPO / "examples" / "demo"
M_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def _part(docx_path: Path, name: str) -> str:
    with zipfile.ZipFile(docx_path) as z:
        return z.read(name).decode("utf-8")


def check_demo(tmp: Path) -> None:
    out = tmp / "demo.docx"
    rc = main(["docx", str(DEMO), "-o", str(out)])
    assert rc == 0, "mdoutline docx exited nonzero"
    assert out.is_file() and out.stat().st_size > 20_000, "docx missing or too small"

    doc = Document(out)
    body = doc.element.body
    paragraphs = doc.paragraphs
    styles = [p.style.name for p in paragraphs]
    assert styles.count("Heading 1") >= 6, f"expected >=6 Heading 1, got {styles.count('Heading 1')}"
    assert styles.count("Heading 2") >= 8, f"expected >=8 Heading 2, got {styles.count('Heading 2')}"
    assert "Title" in styles, "cover title paragraph missing"
    assert "Md TOC Heading" in styles, "TOC heading paragraph missing"
    assert any(s == "Md Code Block" for s in styles), "code block style missing"
    assert len(doc.tables) >= 1, "table missing"
    assert doc.tables[0].cell(0, 0).text == "Stage", "table header content wrong"
    assert len(doc.inline_shapes) >= 2, f"expected >=2 mermaid shapes, got {len(doc.inline_shapes)}"

    omml = body.findall(".//" + M_NS + "oMath")
    assert len(omml) >= 4, f"expected >=4 OMML equations, got {len(omml)}"
    assert len(body.findall(".//" + M_NS + "oMathPara")) >= 1, "display math paragraph missing"

    text = "\n".join(p.text for p in paragraphs)
    for probe in ("mdoutline Demo Book", "Contents", "中文排版验证", "Deletion marks"):
        assert probe in text, f"expected text missing: {probe!r}"
    for raw in ("\\frac", "pmatrix", "graph TD", "sequenceDiagram",
                "class=\"arithmatex\""):
        assert raw not in text, f"unrendered source leaked into docx: {raw!r}"
    assert "mermaid render failed" not in text, "mermaid rendering failed"

    doc_xml = _part(out, "word/document.xml")
    settings_xml = _part(out, "word/settings.xml")
    footer_xml = "".join(
        _part(out, n) for n in zipfile.ZipFile(out).namelist()
        if n.startswith("word/footer"))
    assert "TOC \\o" in doc_xml, "TOC field instruction missing"
    assert "updateFields" in settings_xml and 'w:val="true"' in settings_xml, \
        "updateFields setting missing"
    assert "PAGE" in footer_xml, "PAGE field missing from footer"
    assert "bookmarkStart" in doc_xml and "bm_sec_" in doc_xml, "heading bookmarks missing"
    assert 'w:anchor="bm_sec_' in doc_xml, "internal hyperlink anchor missing"

    normal = doc.styles["Normal"].element.rPr.rFonts
    assert normal.get(qn("w:eastAsia")) == "仿宋", "gongwen body font not applied"
    heading = doc.styles["Heading 1"].element.rPr.rFonts
    assert heading.get(qn("w:eastAsia")) == "黑体", "gongwen heading font not applied"
    assert doc.styles["Heading 1"].paragraph_format.page_break_before is True, \
        "Heading 1 must start a new page"
    print(f"PASS docx demo: {len(omml)} equations, {len(doc.inline_shapes)} images, "
          f"{len(doc.tables)} tables")


def check_theme_images_lists(tmp: Path) -> None:
    src = tmp / "imgbook"
    (src / "chapters").mkdir(parents=True)
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
        "AAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    (src / "chapters" / "pixel.png").write_bytes(png)
    (src / "chapters" / "pic.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="60">'
        '<rect width="120" height="60" fill="#eef"/></svg>',
        encoding="utf-8")
    (src / "book.toml").write_text(
        '[docx]\ntheme = "github"\nbody_size_pt = 12\nimage_max_width_cm = 8\n',
        encoding="utf-8")
    (src / "chapters" / "01-img.md").write_text(
        "# 1 Image and lists\n\n![pixel alt](pixel.png)\n\n![svg alt](pic.svg)\n\n"
        "- one\n- two\n  - nested\n\n1. first\n2. second\n\nA paragraph between lists.\n\n"
        "1. alpha\n2. beta\n\n"
        "> quoted text\n\n"
        "Inline $a^2+b^2=c^2$ and **bold** and `code`.\n\n"
        "$$\\bar{x} + \\hat{y}$$\n",
        encoding="utf-8")
    out = tmp / "img.docx"
    rc = main(["docx", str(src), "-o", str(out)])
    assert rc == 0, "docx build with image exited nonzero"
    doc = Document(out)
    assert len(doc.inline_shapes) >= 2, "relative PNG/SVG images not embedded"
    styles = [p.style.name for p in doc.paragraphs]
    assert any(s.startswith("List Bullet") for s in styles), "bullet list style missing"
    assert any(s.startswith("List Number") for s in styles), "ordered list style missing"
    assert "Md Block Quote" in styles, "blockquote style missing"
    numbering_xml = _part(out, "word/numbering.xml")
    assert numbering_xml.count("startOverride") >= 2, \
        "each ordered list should restart numbering at 1"
    # accent commands used to break the old converter; the patched one handles them
    omml = doc.element.body.findall(".//" + M_NS + "oMath")
    assert len(omml) >= 2, f"expected >=2 OMML equations, got {len(omml)}"
    normal = doc.styles["Normal"].element.rPr.rFonts
    assert normal.get(qn("w:eastAsia")) == "微软雅黑", "github theme body font not applied"
    doc_xml = _part(out, "word/document.xml")
    assert "pixel alt" in doc_xml, "image alt text missing"
    assert "svg alt" in doc_xml, "SVG image alt text missing"
    print("PASS docx github theme + image + lists")


def check_formula_fallback(tmp: Path) -> None:
    src = tmp / "badmath.md"
    src.write_text("# Bad math\n\nInline $\\frac{a}{$ and ok $x^2$.\n\n",
                   encoding="utf-8")
    out = tmp / "badmath.docx"
    rc = main(["docx", str(src), "-o", str(out)])
    assert rc == 0, "non-strict formula failure should not abort the build"
    doc = Document(out)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "\\frac{a}{" in text, "failed formula should fall back to literal text"
    assert len(doc.element.body.findall(".//" + M_NS + "oMath")) == 1, \
        "the valid formula next to a bad one should still be OMML"

    strict_cfg = tmp / "strict.toml"
    strict_cfg.write_text("[docx]\nstrict_formulas = true\n", encoding="utf-8")
    try:
        main(["docx", str(src), "-o", str(tmp / "badmath2.docx"),
              "--config", str(strict_cfg)])
    except SystemExit as exc:
        assert "formula" in str(exc).lower(), exc
    else:
        raise AssertionError("strict_formulas should abort on an unconvertible formula")

    bad_cfg = tmp / "bad.toml"
    bad_cfg.write_text("[docx]\nnope = 1\n", encoding="utf-8")
    try:
        main(["docx", str(src), "-o", str(tmp / "bad.docx"), "--config", str(bad_cfg)])
    except SystemExit as exc:
        assert "nope" in str(exc), exc
    else:
        raise AssertionError("unknown [docx] key should be rejected")
    print("PASS docx formula fallback + strict mode + config validation")


def main_test() -> None:
    with tempfile.TemporaryDirectory(prefix="mdoutline-docx-test-") as td:
        tmp = Path(td)
        check_demo(tmp)
        check_theme_images_lists(tmp)
        check_formula_fallback(tmp)
    print("ALL DOCX TESTS PASSED")


if __name__ == "__main__":
    main_test()
