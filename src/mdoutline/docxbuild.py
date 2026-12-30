# -*- coding: utf-8 -*-
"""Render chapter markdown HTML into a styled .docx via python-docx.

The Markdown dialect, heading ids, chapter splitting, image resolution and
formula/mermaid recognition are shared with the PDF pipeline: this module
walks the HTML produced by htmlbuild.render_chapters() and maps its elements
to WordprocessingML. Formulas become native Office Math (OMML), mermaid
diagrams and non-native images become PNGs rendered by Chromium.
"""
from __future__ import annotations

import base64
import re
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.image.image import Image as DocxImage
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor
from lxml import html as lxml_html

from .docx_diagrams import rasterize_images, render_mermaid
from .docx_theme import heading_bold_for, heading_font_for, resolve_theme
from .htmlbuild import render_chapters, resolve_local_image
from .omml import OmmlError, latex_to_omml_element

_PAGE_SIZES_MM = {
    "A4": (210.0, 297.0),
    "A5": (148.0, 210.0),
    "A3": (297.0, 420.0),
    "LETTER": (215.9, 279.4),
    "LEGAL": (215.9, 355.6),
    "TABLOID": (279.4, 431.8),
}
_NATIVE_IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff"}
_BLOCK_TAGS = {
    "p", "div", "table", "ul", "ol", "pre", "blockquote", "hr", "dl",
    "figure", "section", "article", "header", "footer", "nav", "aside",
    "main", "h1", "h2", "h3", "h4", "h5", "h6",
}
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

_PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
    "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs",
    "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct",
    "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
    "suppressOverlap", "jc", "textDirection", "textAlignment",
    "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
    "pPrChange",
]
_RPR_ORDER = [
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps",
    "strike", "dstrike", "outline", "shadow", "emboss", "imprint", "noProof",
    "snapToGrid", "vanish", "webHidden", "color", "spacing", "w", "kern",
    "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd",
    "fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout",
    "specVanish", "oMath",
]
_TBLPR_ORDER = [
    "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
    "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd",
    "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook",
]
_TCPR_ORDER = [
    "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
    "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark",
]
_TRPR_ORDER = [
    "cnfStyle", "divId", "gridBefore", "gridAfter", "wBefore", "wAfter",
    "cantSplit", "trHeight", "tblHeader", "tblCellSpacing", "jc", "hidden",
]
_SETTINGS_LATE = {
    "compat", "docVars", "rsids", "mathPr", "attachedSchema", "themeFontLang",
    "clrSchemeMapping", "doNotIncludeSubdocsInStats", "doNotAutoCompressPictures",
    "forceUpgrade", "captions", "readModeInkLockDown", "smartTagType",
    "schemaLibrary", "shapeDefaults", "doNotEmbedSmartTags", "decimalSymbol",
    "listSeparator",
}


def _tag(el) -> str:
    tag = el.tag
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _insert_ordered(parent, el, order):
    """Insert el into parent respecting the OOXML child order; replace same-tag."""
    name = _tag(el)
    idx = order.index(name) if name in order else len(order)
    for old in parent.findall(el.tag):
        parent.remove(old)
    for i, child in enumerate(parent):
        cname = _tag(child)
        cidx = order.index(cname) if cname in order else len(order)
        if cidx > idx:
            parent.insert(i, el)
            return el
    parent.append(el)
    return el


def _set_rfonts(rpr, latin: str, eastasia: str) -> None:
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        _insert_ordered(rpr, rfonts, _RPR_ORDER)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rfonts.attrib.pop(qn(attr), None)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), eastasia)
    rfonts.set(qn("w:cs"), latin)


def _clear_color_theme(rpr) -> None:
    color = rpr.find(qn("w:color"))
    if color is not None:
        for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
            color.attrib.pop(qn(attr), None)


def _set_style_font(style, latin, eastasia, size_pt=None, bold=None,
                    italic=None, color=None, underline=None) -> None:
    rpr = style.element.get_or_add_rPr()
    _set_rfonts(rpr, latin, eastasia)
    if size_pt:
        style.font.size = Pt(size_pt)
    if bold is not None:
        style.font.bold = bold
    if italic is not None:
        style.font.italic = italic
    if underline is not None:
        style.font.underline = underline
    if color:
        style.font.color.rgb = RGBColor.from_string(color)
        _clear_color_theme(rpr)


def _set_run_font(run, latin, eastasia, size_pt=None, bold=None, italic=None,
                  color=None, underline=None) -> None:
    rpr = run._element.get_or_add_rPr()
    _set_rfonts(rpr, latin, eastasia)
    if size_pt:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if underline is not None:
        run.font.underline = underline
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
        _clear_color_theme(rpr)


def _shd(fill: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    return shd


def _para_shading(pPr, fill: str) -> None:
    _insert_ordered(pPr, _shd(fill), _PPR_ORDER)


def _style_remove_border(style) -> None:
    ppr = style.element.find(qn("w:pPr"))
    if ppr is not None:
        for bdr in ppr.findall(qn("w:pBdr")):
            ppr.remove(bdr)


def _style_bottom_border(style, color: str, sz: int = 6) -> None:
    ppr = style.element.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(sz))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    _insert_ordered(ppr, pbdr, _PPR_ORDER)


def _para_bottom_border(pPr, color: str, sz: int = 4, space: int = 2) -> None:
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(sz))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    _insert_ordered(pPr, pbdr, _PPR_ORDER)


class _ParState:
    __slots__ = ("par", "at_start", "ends_space")

    def __init__(self, par):
        self.par = par
        self.at_start = True
        self.ends_space = True


def _extract_math(el, display: bool) -> str:
    tex = (el.text_content() or "").strip()
    if display and tex.startswith(r"\[") and tex.endswith(r"\]"):
        tex = tex[2:-2]
    elif not display and tex.startswith(r"\(") and tex.endswith(r"\)"):
        tex = tex[2:-2]
    return tex.strip()


class _DocxWriter:
    def __init__(self, doc, theme, book_cfg, docx_cfg, tmp_dir: Path,
                 bookmarks: dict, mermaid_map: dict, raster_map: dict) -> None:
        self.doc = doc
        self.theme = theme
        self.book_cfg = book_cfg
        self.docx_cfg = docx_cfg
        self.tmp_dir = tmp_dir
        self.style_names = {s.name for s in doc.styles}
        self._bookmarks = bookmarks
        self._mermaid_map = mermaid_map
        self._raster_map = raster_map
        self._image_cache: dict = {}
        self._numbering_el = None
        self._num_seq = 0
        try:
            self._numbering_el = doc.part.numbering_part.element
            for num in self._numbering_el.findall(qn("w:num")):
                self._num_seq = max(self._num_seq, int(num.get(qn("w:numId")) or 0))
        except Exception:  # noqa: BLE001 - no numbering part: ordered lists stay shared
            self._numbering_el = None
        self.content_width_mm = 210.0 - theme.margins_mm[2] - theme.margins_mm[3]
        self.content_height_mm = 297.0 - theme.margins_mm[0] - theme.margins_mm[1]
        self._bookmark_seq = 0
        self.eq_total = 0
        self.eq_ok = 0
        self.img_count = 0
        self.mermaid_count = 0
        self.warnings: list[str] = []

    # ---- helpers -------------------------------------------------------
    def _style(self, name):
        return self.doc.styles[name]

    def _warn(self, message: str) -> None:
        self.warnings.append(message)
        print(f"mdoutline: warning: {message}", file=sys.stderr)

    def _next_bookmark_id(self) -> int:
        self._bookmark_seq += 1
        return self._bookmark_seq

    # ---- page, styles, header/footer -----------------------------------
    def setup_page(self) -> None:
        sec = self.doc.sections[0]
        fmt = (self.theme.page_format or "A4").strip()
        size = _PAGE_SIZES_MM.get(fmt.upper())
        if size is None:
            if fmt.upper() != "A4":
                self._warn(f"unsupported page_format {fmt!r} for docx; using A4")
            size = (210.0, 297.0)
        sec.page_width = Mm(size[0])
        sec.page_height = Mm(size[1])
        top, bottom, left, right = self.theme.margins_mm
        sec.top_margin = Mm(top)
        sec.bottom_margin = Mm(bottom)
        sec.left_margin = Mm(left)
        sec.right_margin = Mm(right)
        sec.header_distance = Mm(self.theme.header_distance_mm)
        sec.footer_distance = Mm(self.theme.footer_distance_mm)
        self.content_width_mm = size[0] - left - right
        self.content_height_mm = size[1] - top - bottom

    def setup_styles(self) -> None:
        styles = self.doc.styles
        theme = self.theme
        normal = styles["Normal"]
        _set_style_font(normal, theme.latin_font, theme.body_font,
                        theme.body_size_pt, color=theme.body_color)
        npf = normal.paragraph_format
        npf.line_spacing = (Pt(theme.line_spacing) if theme.line_spacing_exact
                            else theme.line_spacing)
        npf.first_line_indent = Pt(theme.first_line_indent_pt)
        npf.space_before = Pt(0)
        npf.space_after = Pt(theme.space_after_pt)
        npf.alignment = (WD_ALIGN_PARAGRAPH.JUSTIFY if theme.justify
                         else WD_ALIGN_PARAGRAPH.LEFT)
        npf.widow_control = True

        # document defaults: give any unstyled text (TOC results, etc.) the
        # same East Asian font instead of the template's theme font
        doc_defaults = styles.element.find(qn("w:docDefaults"))
        if doc_defaults is not None:
            rpr_default = doc_defaults.find(qn("w:rPrDefault"))
            if rpr_default is not None:
                rpr = rpr_default.find(qn("w:rPr"))
                if rpr is None:
                    rpr = OxmlElement("w:rPr")
                    rpr_default.append(rpr)
                _set_rfonts(rpr, theme.latin_font, theme.body_font)

        title = styles["Title"]
        _style_remove_border(title)
        _set_style_font(title, theme.title_latin, theme.title_font,
                        theme.title_size_pt, bold=True, italic=False,
                        color=theme.heading_color)
        tpf = title.paragraph_format
        tpf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        tpf.first_line_indent = Pt(0)
        tpf.space_before = Pt(90)
        tpf.space_after = Pt(12)
        tpf.line_spacing = 1.2

        subtitle = styles["Subtitle"]
        _style_remove_border(subtitle)
        _set_style_font(subtitle, theme.heading_latin, heading_font_for(theme, 2),
                        theme.subtitle_size_pt, bold=False, italic=False,
                        color=theme.muted_color)
        spf = subtitle.paragraph_format
        spf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spf.first_line_indent = Pt(0)
        spf.space_before = Pt(0)
        spf.space_after = Pt(18)
        spf.line_spacing = 1.2

        for level in range(1, 7):
            name = f"Heading {level}"
            if name not in self.style_names:
                continue
            h = styles[name]
            _style_remove_border(h)
            _set_style_font(h, theme.heading_latin, heading_font_for(theme, level),
                            theme.heading_size_pt.get(level, theme.body_size_pt),
                            bold=heading_bold_for(theme, level), italic=False,
                            color=theme.heading_color)
            hpf = h.paragraph_format
            hpf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            hpf.first_line_indent = Pt(0)
            hpf.left_indent = Pt(0)
            hpf.space_before = Pt(theme.heading_space_before.get(level, 0.0))
            hpf.space_after = Pt(theme.heading_space_after.get(level, 0.0))
            hpf.keep_with_next = True
            hpf.keep_together = True
            hpf.page_break_before = (level == 1)
            hpf.line_spacing = (Pt(theme.line_spacing) if theme.line_spacing_exact
                                else 1.2)
            if level in theme.heading_border_levels:
                _style_bottom_border(h, theme.heading_border_color)

        code = styles.add_style("Md Code Block", WD_STYLE_TYPE.PARAGRAPH)
        code.base_style = normal
        _set_style_font(code, theme.code_font, theme.body_font,
                        theme.code_size_pt, color=theme.body_color)
        cpf = code.paragraph_format
        cpf.first_line_indent = Pt(0)
        cpf.left_indent = Pt(0)
        cpf.right_indent = Pt(0)
        cpf.line_spacing = 1.0
        cpf.space_before = Pt(3)
        cpf.space_after = Pt(6)
        cpf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        cpPr = code.element.get_or_add_pPr()
        _para_shading(cpPr, theme.code_background)

        table_text = styles.add_style("Md Table Text", WD_STYLE_TYPE.PARAGRAPH)
        table_text.base_style = normal
        _set_style_font(table_text, theme.latin_font, theme.body_font,
                        theme.table_font_size_pt, color=theme.body_color)
        tpf2 = table_text.paragraph_format
        tpf2.first_line_indent = Pt(0)
        tpf2.space_before = Pt(0)
        tpf2.space_after = Pt(0)
        tpf2.line_spacing = 1.15
        tpf2.alignment = WD_ALIGN_PARAGRAPH.LEFT

        table_header = styles.add_style("Md Table Header", WD_STYLE_TYPE.PARAGRAPH)
        table_header.base_style = table_text
        _set_style_font(table_header, theme.heading_latin,
                        heading_font_for(theme, 3), theme.table_font_size_pt,
                        bold=True, color=theme.heading_color)
        tpf3 = table_header.paragraph_format
        tpf3.first_line_indent = Pt(0)
        tpf3.space_before = Pt(0)
        tpf3.space_after = Pt(0)
        tpf3.line_spacing = 1.15
        tpf3.alignment = WD_ALIGN_PARAGRAPH.CENTER

        quote = styles.add_style("Md Block Quote", WD_STYLE_TYPE.PARAGRAPH)
        quote.base_style = normal
        _set_style_font(quote, theme.latin_font, theme.body_font,
                        theme.body_size_pt, color=theme.quote_color)
        qpf = quote.paragraph_format
        qpf.first_line_indent = Pt(0)
        qpf.left_indent = Pt(24)
        qpf.space_before = Pt(3)
        qpf.space_after = Pt(3)

        toc_heading = styles.add_style("Md TOC Heading", WD_STYLE_TYPE.PARAGRAPH)
        toc_heading.base_style = normal
        _set_style_font(toc_heading, theme.heading_latin, heading_font_for(theme, 1),
                        max(18.0, theme.title_size_pt * 0.85), bold=True,
                        color=theme.heading_color)
        thpf = toc_heading.paragraph_format
        thpf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        thpf.first_line_indent = Pt(0)
        thpf.space_before = Pt(0)
        thpf.space_after = Pt(12)
        thpf.line_spacing = 1.2
        thpf.keep_with_next = True
        if theme.heading_border_levels:
            _style_bottom_border(toc_heading, theme.heading_border_color)

        cover_meta = styles.add_style("Md Cover Meta", WD_STYLE_TYPE.PARAGRAPH)
        cover_meta.base_style = normal
        _set_style_font(cover_meta, theme.latin_font, theme.body_font,
                        theme.body_size_pt, color=theme.muted_color)
        cmpf = cover_meta.paragraph_format
        cmpf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cmpf.first_line_indent = Pt(0)
        cmpf.space_before = Pt(0)
        cmpf.space_after = Pt(4)
        cmpf.line_spacing = 1.2

        cover_summary = styles.add_style("Md Cover Summary", WD_STYLE_TYPE.PARAGRAPH)
        cover_summary.base_style = normal
        _set_style_font(cover_summary, theme.latin_font, theme.body_font,
                        theme.body_size_pt, color=theme.muted_color)
        cspf = cover_summary.paragraph_format
        cspf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cspf.first_line_indent = Pt(0)
        cspf.space_before = Pt(18)
        cspf.space_after = Pt(0)
        cspf.line_spacing = 1.4

        hyperlink = styles.add_style("Md Hyperlink", WD_STYLE_TYPE.CHARACTER)
        hyperlink.font.color.rgb = RGBColor.from_string(theme.hyperlink_color)
        _clear_color_theme(hyperlink.element.get_or_add_rPr())
        hyperlink.font.underline = True

        inline_code = styles.add_style("Md Inline Code", WD_STYLE_TYPE.CHARACTER)
        _set_style_font(inline_code, theme.code_font, theme.body_font,
                        theme.inline_code_size_pt, color=theme.body_color)
        _insert_ordered(inline_code.element.get_or_add_rPr(),
                        _shd(theme.code_background), _RPR_ORDER)

        for name in list(self.style_names):
            if name.startswith(("List Bullet", "List Number")):
                styles[name].paragraph_format.first_line_indent = Pt(0)

    def setup_header_footer(self) -> None:
        sec = self.doc.sections[0]
        theme = self.theme
        if self.book_cfg.cover:
            sec.different_first_page_header_footer = True
        values = {"title": self.book_cfg.title, "subtitle": self.book_cfg.subtitle}
        header = sec.header
        header.is_linked_to_previous = False
        hp = header.paragraphs[0]
        hp.paragraph_format.first_line_indent = Pt(0)
        hp.paragraph_format.space_after = Pt(0)
        if theme.header_left or theme.header_right:
            hp.paragraph_format.tab_stops.add_tab_stop(
                Mm(self.content_width_mm), WD_TAB_ALIGNMENT.RIGHT)
            self._add_template(hp, theme.header_left, values,
                               theme.header_latin, theme.header_font,
                               theme.header_font_size_pt, theme.header_color)
            if theme.header_right:
                tab = hp.add_run("\t")
                _set_run_font(tab, theme.header_latin, theme.header_font,
                              theme.header_font_size_pt, color=theme.header_color)
                self._add_template(hp, theme.header_right, values,
                                   theme.header_latin, theme.header_font,
                                   theme.header_font_size_pt, theme.header_color)
            if theme.key == "github":
                _para_bottom_border(hp._p.get_or_add_pPr(),
                                    theme.heading_border_color, sz=4, space=4)
        footer = sec.footer
        footer.is_linked_to_previous = False
        fp = footer.paragraphs[0]
        fp.paragraph_format.first_line_indent = Pt(0)
        fp.paragraph_format.space_before = Pt(0)
        fp.paragraph_format.space_after = Pt(0)
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._add_template(fp, theme.footer_format, values,
                           theme.footer_latin, theme.footer_font,
                           theme.footer_font_size_pt, theme.footer_color)

    def _add_simple_field(self, par, instr: str, placeholder: str,
                          latin, eastasia, size_pt, color) -> None:
        run = par.add_run(placeholder)
        _set_run_font(run, latin, eastasia, size_pt, color=color)
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), f" {instr} ")
        par._p.append(fld)
        par._p.remove(run._r)
        fld.append(run._r)

    def _add_template(self, par, template: str, values: dict, latin, eastasia,
                      size_pt, color) -> None:
        if not template:
            return
        pos = 0
        for m in re.finditer(r"\{([A-Za-z_]+)\}", template):
            if m.start() > pos:
                run = par.add_run(template[pos:m.start()])
                _set_run_font(run, latin, eastasia, size_pt, color=color)
            name = m.group(1)
            if name in ("page", "pages"):
                instr = "NUMPAGES" if name == "pages" else "PAGE"
                self._add_simple_field(par, instr, "1", latin, eastasia,
                                       size_pt, color)
            else:
                run = par.add_run(values.get(name, m.group(0)))
                _set_run_font(run, latin, eastasia, size_pt, color=color)
            pos = m.end()
        if pos < len(template):
            run = par.add_run(template[pos:])
            _set_run_font(run, latin, eastasia, size_pt, color=color)

    # ---- cover and TOC -------------------------------------------------
    def add_cover(self) -> None:
        cfg = self.book_cfg
        if cfg.cover:
            if cfg.title:
                p = self.doc.add_paragraph(style="Title")
                p.add_run(cfg.title)
            if cfg.subtitle:
                p = self.doc.add_paragraph(style="Subtitle")
                p.add_run(cfg.subtitle)
            if cfg.authors:
                p = self.doc.add_paragraph(style="Md Cover Meta")
                p.add_run(cfg.authors)
            if cfg.date:
                p = self.doc.add_paragraph(style="Md Cover Meta")
                p.add_run(cfg.date)
            if cfg.summary:
                p = self.doc.add_paragraph(style="Md Cover Summary")
                p.add_run(cfg.summary)
            self.doc.add_page_break()

    def add_toc(self, title: str, depth: int) -> None:
        if title:
            p = self.doc.add_paragraph(style="Md TOC Heading")
            p.add_run(title)
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(6)
        theme = self.theme

        r = p.add_run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), "begin")
        fc.set(qn("w:dirty"), "true")
        r._r.append(fc)
        r = p.add_run()
        it = OxmlElement("w:instrText")
        it.set(qn("xml:space"), "preserve")
        it.text = f' TOC \\o "1-{depth}" \\h \\z \\u '
        r._r.append(it)
        r = p.add_run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), "separate")
        r._r.append(fc)
        run = p.add_run(
            "Right-click here and choose Update Field to build the table of contents.")
        _set_run_font(run, theme.latin_font, theme.body_font,
                      theme.body_size_pt, italic=True, color=theme.muted_color)
        r = p.add_run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), "end")
        r._r.append(fc)

    def finish(self) -> None:
        if not self.docx_cfg.update_fields:
            return
        settings = self.doc.settings.element
        existing = settings.find(qn("w:updateFields"))
        if existing is not None:
            existing.set(qn("w:val"), "true")
            return
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        for i, child in enumerate(settings):
            if _tag(child) in _SETTINGS_LATE:
                settings.insert(i, el)
                return
        settings.append(el)

    # ---- document blocks ----------------------------------------------
    def add_chapter(self, root, base_dir: Path) -> None:
        first = None
        for child in root:
            if isinstance(child.tag, str):
                first = child
                break
        if first is None:
            return
        if _tag(first) != "h1":
            self.doc.add_page_break()
        self._add_blocks(root, base_dir)

    def _has_block_children(self, el) -> bool:
        return any(_tag(child) in _BLOCK_TAGS for child in el
                   if isinstance(child.tag, str))

    def _add_blocks(self, container, base_dir: Path, block_style=None) -> None:
        for el in container:
            if not isinstance(el.tag, str):
                continue
            tag = _tag(el)
            classes = (el.get("class") or "").split()
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self._add_heading(el, base_dir)
            elif tag == "p":
                self._add_paragraph(el, base_dir, block_style)
            elif tag == "div":
                if "arithmatex" in classes:
                    self._add_display_math(el)
                elif self._has_block_children(el) or not (el.text_content() or "").strip():
                    self._add_blocks(el, base_dir, block_style)
                else:
                    self._add_paragraph(el, base_dir, block_style)
            elif tag == "pre":
                if "mermaid" in classes:
                    self._add_mermaid_block(el)
                else:
                    self._add_code_block(el)
            elif tag == "table":
                self._add_table(el, base_dir)
            elif tag in ("ul", "ol"):
                self._add_list(el, base_dir, 0)
            elif tag == "blockquote":
                self._add_blocks(el, base_dir, "Md Block Quote")
            elif tag == "hr":
                self._add_hr()
            elif tag == "img":
                self._add_image_paragraph([el], base_dir, block_style)
            elif tag == "br":
                continue
            elif tag in ("script", "style"):
                continue
            elif self._has_block_children(el):
                self._add_blocks(el, base_dir, block_style)
            else:
                self._add_paragraph(el, base_dir, block_style)

    def _add_heading(self, el, base_dir: Path) -> None:
        tag = _tag(el)
        level = min(int(tag[1]), 6)
        p = self.doc.add_paragraph(style=f"Heading {level}")
        bid = None
        hid = el.get("id")
        if hid and hid in self._bookmarks:
            bid = self._next_bookmark_id()
            start = OxmlElement("w:bookmarkStart")
            start.set(qn("w:id"), str(bid))
            start.set(qn("w:name"), self._bookmarks[hid])
            p._p.append(start)
        st = _ParState(p)
        self._add_inline(st, el, base_dir)
        if bid is not None:
            end = OxmlElement("w:bookmarkEnd")
            end.set(qn("w:id"), str(bid))
            p._p.append(end)

    def _add_paragraph(self, el, base_dir: Path, block_style=None) -> None:
        style = block_style or "Normal"
        imgs = list(el.iter("img"))
        has_text = bool((el.text_content() or "").strip())
        if imgs and not has_text:
            self._add_image_paragraph(imgs, base_dir, block_style)
            return
        p = self.doc.add_paragraph(style=style)
        st = _ParState(p)
        self._add_inline(st, el, base_dir)

    def _add_image_paragraph(self, imgs, base_dir: Path, block_style=None) -> None:
        p = self.doc.add_paragraph(style=block_style or "Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        # fixed (exact) line pitch clips inline pictures; let the line grow
        p.paragraph_format.line_spacing = 1.0
        for img in imgs:
            self._add_image_block(p, img, base_dir)

    def _add_display_math(self, el) -> None:
        tex = _extract_math(el, display=True)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        self._allow_tall_content(p)
        self._add_equation(p, tex, True)

    def _add_equation(self, par, tex: str, display: bool) -> None:
        self.eq_total += 1
        if self.docx_cfg.formula_mode == "omml":
            try:
                omml = latex_to_omml_element(tex, display=display)
            except OmmlError as exc:
                message = f"formula not converted to OMML ({exc}): {tex[:80]!r}"
                if self.docx_cfg.strict_formulas:
                    raise SystemExit(f"mdoutline: {message}") from exc
                self._warn(message)
                self._add_literal_math(par, tex, display)
                return
            par._p.append(omml)
            self.eq_ok += 1
        else:
            self._add_literal_math(par, tex, display)

    def _add_literal_math(self, par, tex: str, display: bool) -> None:
        literal = ("$$" if display else "$") + tex + ("$$" if display else "$")
        run = par.add_run(_INVALID_XML.sub("", literal))

    def _add_mermaid_block(self, el) -> None:
        source = el.text_content() or ""
        info = self._mermaid_map.get(source) or self._mermaid_map.get(source.strip())
        if info is None:
            self._warn("mermaid diagram kept as code block because it was not rasterized")
            self._add_code_text(source)
            return
        png, width_in = info
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run()
        try:
            run.add_picture(str(png), width=Inches(self._clamp_width(width_in, png)))
        except Exception as exc:  # noqa: BLE001
            self._warn(f"could not embed mermaid diagram: {exc}")
            self._add_code_text(source)
            return
        self.mermaid_count += 1

    def _add_code_block(self, el) -> None:
        self._add_code_text(el.text_content() or "")

    def _add_code_text(self, text: str) -> None:
        if text.endswith("\n"):
            text = text[:-1]
        p = self.doc.add_paragraph(style="Md Code Block")
        p.add_run(_INVALID_XML.sub("", text))

    def _add_hr(self) -> None:
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        _para_bottom_border(p._p.get_or_add_pPr(), self.theme.table_border_color,
                            sz=4, space=1)

    def _list_style(self, ordered: bool, depth: int) -> str:
        base = "List Number" if ordered else "List Bullet"
        for n in (min(depth + 1, 3), 2, 1):
            name = base if n == 1 else f"{base} {n}"
            if name in self.style_names:
                return name
        return "Normal"

    def _add_list(self, el, base_dir: Path, depth: int) -> None:
        ordered = _tag(el) == "ol"
        style_name = self._list_style(ordered, depth)
        num_id = self._new_ordered_list_num(style_name) if ordered else None
        for li in el:
            if _tag(li) != "li":
                continue
            p = self.doc.add_paragraph(style=style_name)
            p.paragraph_format.first_line_indent = Pt(0)
            if num_id is not None:
                pPr = p._p.get_or_add_pPr()
                numPr = OxmlElement("w:numPr")
                ilvl = OxmlElement("w:ilvl")
                ilvl.set(qn("w:val"), "0")
                numPr.append(ilvl)
                numId = OxmlElement("w:numId")
                numId.set(qn("w:val"), str(num_id))
                numPr.append(numId)
                _insert_ordered(pPr, numPr, _PPR_ORDER)
            st = _ParState(p)
            self._add_inline(st, li, base_dir, skip=("ul", "ol"))
            for child in li:
                if isinstance(child.tag, str) and _tag(child) in ("ul", "ol"):
                    self._add_list(child, base_dir, depth + 1)

    def _new_ordered_list_num(self, style_name: str):
        """New numId with startOverride=1 so each ordered list restarts at 1."""
        if self._numbering_el is None:
            return None
        style = self._style(style_name)
        ppr = style.element.find(qn("w:pPr"))
        numpr = ppr.find(qn("w:numPr")) if ppr is not None else None
        style_num_id = (numpr.find(qn("w:numId")).get(qn("w:val"))
                        if numpr is not None and numpr.find(qn("w:numId")) is not None
                        else None)
        if style_num_id is None:
            return None
        abstract_id = None
        for num in self._numbering_el.findall(qn("w:num")):
            if num.get(qn("w:numId")) == style_num_id:
                abstract_id = num.find(qn("w:abstractNumId")).get(qn("w:val"))
                break
        if abstract_id is None:
            return None
        self._num_seq += 1
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), str(self._num_seq))
        abs_el = OxmlElement("w:abstractNumId")
        abs_el.set(qn("w:val"), str(abstract_id))
        num.append(abs_el)
        override = OxmlElement("w:lvlOverride")
        override.set(qn("w:ilvl"), "0")
        start = OxmlElement("w:startOverride")
        start.set(qn("w:val"), "1")
        override.append(start)
        num.append(override)
        self._numbering_el.append(num)
        return self._num_seq

    def _add_table(self, el, base_dir: Path) -> None:
        trs = [tr for tr in el.iter()
               if isinstance(tr.tag, str) and _tag(tr) == "tr"]
        rows = []
        for tr in trs:
            cells = [c for c in tr
                     if isinstance(c.tag, str) and _tag(c) in ("td", "th")]
            if cells:
                rows.append(cells)
        if not rows:
            return
        ncols = max(len(r) for r in rows)
        table = self.doc.add_table(rows=len(rows), cols=ncols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        self._style_table(table)
        theme = self.theme
        for r, cells in enumerate(rows):
            is_header = all(_tag(c) == "th" for c in cells)
            for c in range(ncols):
                cell = table.cell(r, c)
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.style = self._style("Md Table Header" if is_header
                                      else "Md Table Text")
                if c < len(cells):
                    st = _ParState(p)
                    self._add_inline(st, cells[c], base_dir)
                if is_header:
                    tcPr = cell._tc.get_or_add_tcPr()
                    _insert_ordered(tcPr, _shd(theme.table_header_background),
                                    _TCPR_ORDER)
        if all(_tag(c) == "th" for c in rows[0]):
            trPr = table.rows[0]._tr.get_or_add_trPr()
            th = OxmlElement("w:tblHeader")
            th.set(qn("w:val"), "true")
            _insert_ordered(trPr, th, _TRPR_ORDER)

    def _style_table(self, table) -> None:
        theme = self.theme
        tblPr = table._tbl.tblPr
        tblW = OxmlElement("w:tblW")
        tblW.set(qn("w:type"), "pct")
        tblW.set(qn("w:w"), "5000")
        _insert_ordered(tblPr, tblW, _TBLPR_ORDER)
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), theme.table_border_color)
            borders.append(el)
        _insert_ordered(tblPr, borders, _TBLPR_ORDER)

    # ---- inline content ------------------------------------------------
    def _apply_fmt(self, run, fmt: dict) -> None:
        if fmt.get("bold"):
            run.bold = True
        if fmt.get("italic"):
            run.italic = True
        if fmt.get("strike"):
            run.font.strike = True
        vert = fmt.get("vert")
        if vert == "sup":
            run.font.superscript = True
        elif vert == "sub":
            run.font.subscript = True

    def _new_run(self, st: _ParState, text: str, fmt=None, target=None):
        run = st.par.add_run(_INVALID_XML.sub("", text))
        fmt = fmt or {}
        if fmt.get("link"):
            run.style = self._style("Md Hyperlink")
        elif fmt.get("code"):
            run.style = self._style("Md Inline Code")
        self._apply_fmt(run, fmt)
        if target is not None:
            target.append(run._r)
        return run

    def _add_text(self, st: _ParState, text: str, fmt=None, target=None) -> None:
        fmt = fmt or {}
        collapsed = re.sub(r"\s+", " ", text)
        if not collapsed:
            return
        if collapsed == " ":
            if not st.at_start and not st.ends_space:
                self._new_run(st, " ", fmt, target)
                st.ends_space = True
            return
        lead = collapsed.startswith(" ")
        trail = collapsed.endswith(" ")
        core = collapsed.strip(" ")
        if not core:
            if not st.at_start and not st.ends_space:
                self._new_run(st, " ", fmt, target)
                st.ends_space = True
            return
        if lead and not st.at_start and not st.ends_space:
            self._new_run(st, " ", fmt, target)
            st.ends_space = True
        self._new_run(st, core, fmt, target)
        st.at_start = False
        if trail:
            self._new_run(st, " ", fmt, target)
            st.ends_space = True
        else:
            st.ends_space = False

    def _add_hyperlink(self, st: _ParState, a, fmt: dict) -> None:
        href = (a.get("href") or "").strip()
        text = (a.text_content() or "").strip()
        if not text:
            return
        hl = None
        if href.startswith("#"):
            name = self._bookmarks.get(href[1:])
            if name:
                hl = OxmlElement("w:hyperlink")
                hl.set(qn("w:anchor"), name)
        elif href and (re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", href)
                       or href.startswith("//")):
            rid = st.par.part.relate_to(href, RT.HYPERLINK, is_external=True)
            hl = OxmlElement("w:hyperlink")
            hl.set(qn("r:id"), rid)
        if hl is None:
            self._add_text(st, text, fmt)
            return
        if not st.at_start and not st.ends_space:
            self._new_run(st, " ", fmt)
        st.par._p.append(hl)
        link_fmt = dict(fmt)
        link_fmt["link"] = True
        run = self._new_run(st, text, link_fmt, target=hl)
        st.at_start = False
        st.ends_space = False

    def _add_inline(self, st: _ParState, el, base_dir: Path, fmt=None,
                    skip=()) -> None:
        fmt = fmt or {}
        if el.text:
            self._add_text(st, el.text, fmt)
        for child in el:
            if not isinstance(child.tag, str):
                if child.tail:
                    self._add_text(st, child.tail, fmt)
                continue
            tag = _tag(child)
            if tag in skip:
                if child.tail:
                    self._add_text(st, child.tail, fmt)
                continue
            classes = (child.get("class") or "").split()
            if tag == "br":
                run = st.par.add_run()
                run.add_break()
                st.at_start = True
                st.ends_space = False
            elif tag in ("strong", "b"):
                self._add_inline(st, child, base_dir, {**fmt, "bold": True}, skip)
            elif tag in ("em", "i"):
                self._add_inline(st, child, base_dir, {**fmt, "italic": True}, skip)
            elif tag in ("del", "s", "strike"):
                self._add_inline(st, child, base_dir, {**fmt, "strike": True}, skip)
            elif tag in ("sup", "sub"):
                self._add_inline(st, child, base_dir, {**fmt, "vert": tag}, skip)
            elif tag == "code":
                self._add_text(st, child.text_content(), {**fmt, "code": True})
            elif tag == "span" and "arithmatex" in classes:
                self._add_inline_math(st, child)
            elif tag == "img":
                self._add_inline_image(st, child, base_dir)
            elif tag == "a":
                self._add_hyperlink(st, child, fmt)
            else:
                self._add_inline(st, child, base_dir, fmt, skip)
            if child.tail:
                self._add_text(st, child.tail, fmt)

    def _add_inline_math(self, st: _ParState, el) -> None:
        tex = _extract_math(el, display=False)
        self._add_equation(st.par, tex, False)
        self._allow_tall_content(st.par)
        st.at_start = False
        st.ends_space = False

    def _add_inline_image(self, st: _ParState, img, base_dir: Path) -> None:
        info = self._resolve_image(img, base_dir)
        if info is None:
            return
        path, width_in = info
        run = st.par.add_run()
        try:
            shape = run.add_picture(str(path),
                                    width=Inches(self._clamp_width(width_in, path)))
        except Exception as exc:  # noqa: BLE001
            self._warn(f"could not embed image {img.get('src')!r}: {exc}")
            return
        self._set_alt(shape, img)
        self.img_count += 1
        self._allow_tall_content(st.par)
        st.at_start = False
        st.ends_space = False

    def _allow_tall_content(self, par) -> None:
        """Keep the paragraph's line pitch but let formulas/images grow it."""
        if not self.theme.line_spacing_exact:
            return
        pPr = par._p.get_or_add_pPr()
        spacing = pPr.find(qn("w:spacing"))
        if spacing is None:
            spacing = OxmlElement("w:spacing")
            _insert_ordered(pPr, spacing, _PPR_ORDER)
        spacing.set(qn("w:line"), str(int(round(self.theme.line_spacing * 20))))
        spacing.set(qn("w:lineRule"), "atLeast")

    def _add_image_block(self, p, img, base_dir: Path) -> None:
        info = self._resolve_image(img, base_dir)
        if info is None:
            return
        path, width_in = info
        run = p.add_run()
        try:
            shape = run.add_picture(str(path),
                                    width=Inches(self._clamp_width(width_in, path)))
        except Exception as exc:  # noqa: BLE001
            self._warn(f"could not embed image {img.get('src')!r}: {exc}")
            return
        self._set_alt(shape, img)
        self.img_count += 1

    @staticmethod
    def _set_alt(shape, img) -> None:
        alt = img.get("alt") or ""
        if alt:
            try:
                shape._inline.docPr.set("descr", alt)
            except Exception:  # noqa: BLE001
                pass

    # ---- image resolution ---------------------------------------------
    def _max_img_width_in(self) -> float:
        width = self.content_width_mm / 25.4
        if self.docx_cfg.image_max_width_cm > 0:
            width = min(width, self.docx_cfg.image_max_width_cm / 2.54)
        return width

    def _clamp_width(self, width_in: float, path: Path) -> float:
        max_w = self._max_img_width_in()
        max_h = self.content_height_mm / 25.4 * 0.95
        width_in = min(width_in, max_w)
        try:
            di = DocxImage.from_file(str(path))
            if di.px_width and di.px_height:
                height_in = width_in * di.px_height / di.px_width
                if height_in > max_h:
                    width_in *= max_h / height_in
        except Exception:  # noqa: BLE001
            pass
        return max(width_in, 0.01)

    def _image_width_in(self, path: Path) -> float:
        di = DocxImage.from_file(str(path))
        return max(di.px_width / 96.0, 0.01)

    def _resolve_image(self, img, base_dir: Path):
        src = (img.get("src") or "").strip()
        if not src:
            return None
        key = (str(base_dir), src)
        if key in self._image_cache:
            return self._image_cache[key]
        info = self._resolve_image_uncached(src, base_dir)
        self._image_cache[key] = info
        return info

    def _resolve_image_uncached(self, src: str, base_dir: Path):
        local = resolve_local_image(src, base_dir)
        if local is not None:
            key = (str(base_dir), src)
            if key in self._raster_map:
                return self._raster_map[key]
            if not local.exists():
                self._warn(f"image not found: {src!r} (resolved to {local})")
                return None
            if local.suffix.lower() in _NATIVE_IMAGES:
                try:
                    return local, self._image_width_in(local)
                except Exception as exc:  # noqa: BLE001
                    self._warn(f"could not read image {local}: {exc}")
                    return None
            info = self._rasterize_one(key, local)
            if info is None:
                self._warn(f"could not convert image {local} to a Word-compatible format")
            return info
        if src.startswith("data:"):
            return self._resolve_data_uri(src)
        if src.startswith(("http://", "https://")):
            return self._resolve_remote(src)
        if src.startswith("file:"):
            parts = urllib.parse.urlsplit(src)
            path = Path(urllib.request.url2pathname(urllib.parse.unquote(parts.path)))
            if path.exists() and path.suffix.lower() in _NATIVE_IMAGES:
                try:
                    return path, self._image_width_in(path)
                except Exception as exc:  # noqa: BLE001
                    self._warn(f"could not read image {path}: {exc}")
                    return None
            self._warn(f"image not found or unsupported: {src!r}")
            return None
        self._warn(f"unsupported image source: {src!r}")
        return None

    def _rasterize_one(self, key, path: Path):
        out_dir = self.tmp_dir / "images"
        result = rasterize_images({key: path}, out_dir,
                                  scale=self.docx_cfg.mermaid_scale,
                                  browser_path=self.book_cfg.browser_path)
        return result.get(key)

    def _store_temp_image(self, data: bytes, suffix: str) -> Path:
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        path = self.tmp_dir / f"inline-{len(self._image_cache) + 1}{suffix}"
        path.write_bytes(data)
        return path

    def _use_temp_image(self, path: Path, key):
        if path.suffix.lower() in _NATIVE_IMAGES:
            try:
                return path, self._image_width_in(path)
            except Exception as exc:  # noqa: BLE001
                self._warn(f"could not read image {path}: {exc}")
                return None
        return self._rasterize_one(key, path)

    def _resolve_data_uri(self, src: str):
        m = re.match(r"data:([^;,]*)(;base64)?,(.*)", src, re.DOTALL)
        if not m:
            self._warn("malformed data: image URI")
            return None
        mime = (m.group(1) or "").lower()
        payload = m.group(3)
        try:
            if m.group(2):
                data = base64.b64decode(payload)
            else:
                data = urllib.parse.unquote_to_bytes(payload)
        except Exception as exc:  # noqa: BLE001
            self._warn(f"could not decode data: image ({exc})")
            return None
        suffix = {
            "image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
            "image/bmp": ".bmp", "image/tiff": ".tif", "image/svg+xml": ".svg",
            "image/webp": ".webp",
        }.get(mime, ".bin")
        path = self._store_temp_image(data, suffix)
        return self._use_temp_image(path, f"data-{len(self._image_cache)}")

    def _resolve_remote(self, src: str):
        try:
            req = urllib.request.Request(src, headers={"User-Agent": "mdoutline"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read(30_000_000)
                ctype = (resp.headers.get_content_type() or "").lower()
        except Exception as exc:  # noqa: BLE001
            self._warn(f"could not download remote image {src!r}: {exc}")
            return None
        suffix = {
            "image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
            "image/bmp": ".bmp", "image/tiff": ".tif", "image/svg+xml": ".svg",
            "image/webp": ".webp",
        }.get(ctype)
        if suffix is None:
            suffix = Path(urllib.parse.urlsplit(src).path).suffix.lower()
        if suffix not in _NATIVE_IMAGES and suffix not in (".svg", ".webp"):
            self._warn(f"remote image {src!r} has an unsupported content type {ctype!r}")
            return None
        path = self._store_temp_image(data, suffix)
        return self._use_temp_image(path, f"remote-{len(self._image_cache)}")


def _collect_bookmarks(trees) -> dict:
    used = set()
    mapping = {}
    for root, _base in trees:
        if root is None:
            continue
        for el in root.iter():
            if not isinstance(el.tag, str) or _tag(el) not in (
                    "h1", "h2", "h3", "h4", "h5", "h6"):
                continue
            hid = el.get("id")
            if not hid or hid in mapping:
                continue
            base = "bm_" + re.sub(r"[^0-9A-Za-z_]", "_", hid)
            base = base[:36] or "bm_heading"
            name = base
            n = 2
            while name in used:
                name = f"{base[:34]}_{n}"
                n += 1
            used.add(name)
            mapping[hid] = name
    return mapping


def build_docx(src: Path, out: Path, book_cfg, docx_cfg) -> dict:
    """Build the Word document described by src; returns build statistics."""
    theme = resolve_theme(docx_cfg.theme, docx_cfg, book_cfg)
    chapters = render_chapters(src, image_uris=False)
    trees = []
    for _title, _cid, _subs, body, base_dir in chapters:
        if body.strip():
            root = lxml_html.fragment_fromstring(body, create_parent="div")
        else:
            root = None
        trees.append((root, base_dir))

    mermaid_sources = []
    native_jobs = {}
    for root, base_dir in trees:
        if root is None:
            continue
        for el in root.iter():
            if not isinstance(el.tag, str):
                continue
            tag = _tag(el)
            if tag == "pre" and "mermaid" in (el.get("class") or "").split():
                mermaid_sources.append(el.text_content() or "")
            elif tag == "img":
                img_src = (el.get("src") or "").strip()
                local = resolve_local_image(img_src, base_dir)
                if (local is not None and local.exists()
                        and local.suffix.lower() not in _NATIVE_IMAGES):
                    key = (str(base_dir), img_src)
                    if key not in native_jobs:
                        native_jobs[key] = local

    with tempfile.TemporaryDirectory(prefix="mdoutline-docx-") as td:
        tmp = Path(td)
        mermaid_map = (render_mermaid(mermaid_sources, tmp / "mermaid",
                                      scale=docx_cfg.mermaid_scale,
                                      browser_path=book_cfg.browser_path)
                       if mermaid_sources else {})
        raster_map = (rasterize_images(native_jobs, tmp / "images",
                                       scale=docx_cfg.mermaid_scale,
                                       browser_path=book_cfg.browser_path)
                      if native_jobs else {})

        doc = Document()
        if book_cfg.title:
            doc.core_properties.title = book_cfg.title
        if book_cfg.authors:
            doc.core_properties.author = book_cfg.authors

        writer = _DocxWriter(doc, theme, book_cfg, docx_cfg, tmp,
                             _collect_bookmarks(trees), mermaid_map, raster_map)
        writer.setup_page()
        writer.setup_styles()
        writer.setup_header_footer()
        writer.add_cover()
        writer.add_toc(book_cfg.toc_title, docx_cfg.toc_depth)
        for root, base_dir in trees:
            if root is not None:
                writer.add_chapter(root, base_dir)
        writer.finish()

        out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out))
        return {
            "formulas": writer.eq_total,
            "equations": writer.eq_ok,
            "images": writer.img_count,
            "mermaid": writer.mermaid_count,
            "warnings": list(writer.warnings),
        }
