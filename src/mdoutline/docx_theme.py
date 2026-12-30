# -*- coding: utf-8 -*-
"""Built-in Word style presets.

Two presets ship:

- ``gongwen`` follows the typographic conventions of Chinese official
  documents (GB/T 9704-2012: A4, 37/35/28/26 mm margins, 3-hao FangSong body,
  fixed line pitch, 2-character first-line indent, black/Hei/Kai headings).
- ``github`` is a clean technical-document look (sans-serif headings, 1.5 line
  spacing, light table rules and a left-aligned body).

Both are original OOXML style definitions written for this project: no
third-party CSS or assets are copied, and no font files are embedded. Word
uses the fonts installed on the reader's machine; the presets name common
Windows fonts (FangSong, Hei, Kai, SimSun, Microsoft YaHei, Times New Roman,
Segoe UI, Consolas) and every font can be overridden in [docx].
"""
from __future__ import annotations

from dataclasses import dataclass, replace


def _lv(value):
    return {i: value for i in range(1, 7)}


@dataclass(frozen=True)
class Theme:
    key: str
    body_font: str
    latin_font: str
    body_color: str
    muted_color: str
    heading_fonts: dict
    heading_latin: str
    heading_bold: dict
    heading_color: str
    heading_size_pt: dict
    heading_space_before: dict
    heading_space_after: dict
    heading_border_levels: frozenset
    heading_border_color: str
    title_font: str
    title_latin: str
    title_size_pt: float
    subtitle_size_pt: float
    body_size_pt: float
    line_spacing: float
    line_spacing_exact: bool
    first_line_indent_pt: float
    space_after_pt: float
    justify: bool
    margins_mm: tuple
    page_format: str
    header_left: str
    header_right: str
    footer_format: str
    header_font: str
    header_latin: str
    header_font_size_pt: float
    header_color: str
    footer_font: str
    footer_latin: str
    footer_font_size_pt: float
    footer_color: str
    header_distance_mm: float
    footer_distance_mm: float
    code_font: str
    code_size_pt: float
    inline_code_size_pt: float
    code_background: str
    table_font_size_pt: float
    table_border_color: str
    table_header_background: str
    hyperlink_color: str
    quote_color: str


GONGWEN = Theme(
    key="gongwen",
    body_font="仿宋",
    latin_font="Times New Roman",
    body_color="000000",
    muted_color="404040",
    heading_fonts={1: "黑体", 2: "楷体", 3: "仿宋", 4: "仿宋", 5: "仿宋", 6: "仿宋"},
    heading_latin="Times New Roman",
    heading_bold={1: False, 2: False, 3: True, 4: True, 5: True, 6: True},
    heading_color="000000",
    heading_size_pt=_lv(16.0),
    heading_space_before=_lv(0.0),
    heading_space_after=_lv(0.0),
    heading_border_levels=frozenset(),
    heading_border_color="000000",
    title_font="宋体",
    title_latin="Times New Roman",
    title_size_pt=22.0,
    subtitle_size_pt=16.0,
    body_size_pt=16.0,
    line_spacing=28.8,
    line_spacing_exact=True,
    first_line_indent_pt=32.0,
    space_after_pt=0.0,
    justify=True,
    margins_mm=(37.0, 35.0, 28.0, 26.0),
    page_format="A4",
    header_left="",
    header_right="",
    footer_format="— {page} —",
    header_font="黑体",
    header_latin="Times New Roman",
    header_font_size_pt=14.0,
    header_color="000000",
    footer_font="宋体",
    footer_latin="Times New Roman",
    footer_font_size_pt=14.0,
    footer_color="000000",
    header_distance_mm=15.0,
    footer_distance_mm=28.0,
    code_font="Consolas",
    code_size_pt=9.0,
    inline_code_size_pt=10.5,
    code_background="F2F2F2",
    table_font_size_pt=12.0,
    table_border_color="000000",
    table_header_background="E7E6E6",
    hyperlink_color="0563C1",
    quote_color="404040",
)

GITHUB = Theme(
    key="github",
    body_font="微软雅黑",
    latin_font="Segoe UI",
    body_color="1F2328",
    muted_color="59636E",
    heading_fonts=_lv("微软雅黑"),
    heading_latin="Segoe UI",
    heading_bold=_lv(True),
    heading_color="1F2328",
    heading_size_pt={1: 20.0, 2: 16.0, 3: 14.0, 4: 12.0, 5: 11.0, 6: 11.0},
    heading_space_before={1: 18.0, 2: 14.0, 3: 10.0, 4: 8.0, 5: 6.0, 6: 6.0},
    heading_space_after={1: 8.0, 2: 6.0, 3: 4.0, 4: 4.0, 5: 4.0, 6: 4.0},
    heading_border_levels=frozenset({1, 2}),
    heading_border_color="D0D7DE",
    title_font="微软雅黑",
    title_latin="Segoe UI",
    title_size_pt=24.0,
    subtitle_size_pt=14.0,
    body_size_pt=11.0,
    line_spacing=1.5,
    line_spacing_exact=False,
    first_line_indent_pt=0.0,
    space_after_pt=6.0,
    justify=False,
    margins_mm=(18.0, 16.0, 16.0, 16.0),
    page_format="A4",
    header_left="{title}",
    header_right="{subtitle}",
    footer_format="{page} / {pages}",
    header_font="微软雅黑",
    header_latin="Segoe UI",
    header_font_size_pt=9.0,
    header_color="6E7781",
    footer_font="微软雅黑",
    footer_latin="Segoe UI",
    footer_font_size_pt=9.0,
    footer_color="6E7781",
    header_distance_mm=12.0,
    footer_distance_mm=12.0,
    code_font="Consolas",
    code_size_pt=9.5,
    inline_code_size_pt=10.0,
    code_background="F6F8FA",
    table_font_size_pt=10.5,
    table_border_color="D0D7DE",
    table_header_background="F6F8FA",
    hyperlink_color="0969DA",
    quote_color="59636E",
)

THEMES = {"gongwen": GONGWEN, "github": GITHUB}


def heading_font_for(theme: Theme, level: int) -> str:
    return theme.heading_fonts.get(level, theme.heading_fonts[6])


def heading_bold_for(theme: Theme, level: int) -> bool:
    return theme.heading_bold.get(level, True)


def resolve_theme(name: str, docx_cfg, book_cfg) -> Theme:
    """Apply [docx] overrides and explicitly set [book] keys to a preset."""
    theme = THEMES[name]
    if docx_cfg.body_font:
        theme = replace(theme, body_font=docx_cfg.body_font)
    if docx_cfg.heading_font:
        theme = replace(theme, heading_fonts=_lv(docx_cfg.heading_font))
    if docx_cfg.title_font:
        theme = replace(theme, title_font=docx_cfg.title_font)
    if docx_cfg.body_size_pt > 0:
        theme = replace(theme, body_size_pt=docx_cfg.body_size_pt)
    if docx_cfg.line_spacing > 0:
        theme = replace(theme, line_spacing=docx_cfg.line_spacing,
                        line_spacing_exact=False)

    explicit = getattr(book_cfg, "_explicit", frozenset())
    if "page_format" in explicit and book_cfg.page_format:
        theme = replace(theme, page_format=book_cfg.page_format)
    if explicit:
        margins = list(theme.margins_mm)
        changed = False
        for i, key in enumerate(("margin_top_mm", "margin_bottom_mm",
                                 "margin_left_mm", "margin_right_mm")):
            if key in explicit:
                margins[i] = float(getattr(book_cfg, key))
                changed = True
        if changed:
            theme = replace(theme, margins_mm=tuple(margins))
        for key in ("header_left", "header_right", "footer_format"):
            if key in explicit:
                theme = replace(theme, **{key: getattr(book_cfg, key)})
    return theme
