# -*- coding: utf-8 -*-
"""Book-level configuration: a small dataclass loaded from an optional book.toml."""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from pathlib import Path

try:  # tomllib is stdlib on 3.11+; 3.10 needs the backport
    from tomllib import load as _toml_load  # noqa: F811
except ImportError:  # pragma: no cover
    from tomli import load as _toml_load  # type: ignore


@dataclass
class BookConfig:
    """All rendering knobs. Every field can be set in book.toml under [book]."""

    title: str = ""
    subtitle: str = ""
    authors: str = ""
    date: str = ""
    summary: str = ""
    lang: str = "zh-CN"
    cover: bool = True
    toc_title: str = "Contents"
    header_left: str = "{title}"
    header_right: str = "{subtitle}"
    footer_format: str = "{page} / {pages}"
    page_format: str = "A4"
    margin_top_mm: float = 18.0
    margin_bottom_mm: float = 16.0
    margin_left_mm: float = 16.0
    margin_right_mm: float = 16.0
    css: str = ""          # extra css file appended after the built-in theme
    browser_path: str = "" # chromium executable; MDOUTLINE_BROWSER env overrides
    settle_ms: int = 500   # extra wait after fonts.ready, keeps pagination stable

    def header_footer_templates(self):
        """Chromium header/footer templates; {page}/{pages} become span hooks."""
        subs = {
            "title": self.title,
            "subtitle": self.subtitle,
            "page": '<span class="pageNumber"></span>',
            "pages": '<span class="totalPages"></span>',
        }
        left = _esc(self.header_left).format(**subs)
        right = _esc(self.header_right).format(**subs)
        foot = _esc(self.footer_format).format(**subs)
        header = (
            '<div style="width:100%;font-size:7.5px;color:#7f8c8d;padding:0 12mm;'
            'display:flex;justify-content:space-between;">'
            f"<span>{left}</span><span>{right}</span></div>"
        )
        footer = (
            '<div style="width:100%;font-size:7.5px;color:#7f8c8d;text-align:center;">'
            f"{foot}</div>"
        )
        return header, footer

    def margins(self) -> dict:
        return {
            "top": f"{self.margin_top_mm}mm",
            "bottom": f"{self.margin_bottom_mm}mm",
            "left": f"{self.margin_left_mm}mm",
            "right": f"{self.margin_right_mm}mm",
        }


@dataclass
class DocxConfig:
    """Word-only knobs, set under [docx] in book.toml. All optional."""

    theme: str = "gongwen"        # "gongwen" or "github"
    body_font: str = ""           # empty: theme default (CJK font name)
    heading_font: str = ""        # empty: theme default (all heading levels)
    title_font: str = ""          # empty: theme default (cover title)
    body_size_pt: float = 0.0     # 0: theme default
    line_spacing: float = 0.0     # 0: theme default; otherwise line multiple
    image_max_width_cm: float = 0.0  # 0: full content width
    formula_mode: str = "omml"    # "omml" (native equations) or "text"
    strict_formulas: bool = False # fail the build on an unconvertible formula
    mermaid_scale: float = 2.0    # screenshot pixel ratio for mermaid/vector images
    toc_depth: int = 2            # heading levels included in the Word TOC field
    update_fields: bool = True    # ask Word to update fields (TOC) on open


def _esc(text: str) -> str:
    import html

    return html.escape(text, quote=False)


def _typed(key: str, val, hint):
    """Validate one TOML value against a dataclass type hint."""
    if hint is bool:
        ok = isinstance(val, bool)
    elif hint is int:
        ok = isinstance(val, int) and not isinstance(val, bool)
    elif hint is float:
        ok = isinstance(val, (int, float)) and not isinstance(val, bool)
        if ok:
            val = float(val)
    elif hint is str:
        ok = isinstance(val, str)
    else:
        ok = isinstance(val, hint)
    if not ok:
        raise SystemExit(f"book.toml: '{key}' expects {hint.__name__}, "
                         f"got {type(val).__name__}")
    return val


def load_config(src: Path, explicit: Path | None = None) -> BookConfig:
    """BookConfig from explicit book.toml, else <src>/book.toml if present, else defaults.

    The [book] table is used directly; a bare top-level table is accepted too.
    """
    path = explicit or (src / "book.toml")
    cfg = BookConfig()
    if not path.is_file():
        cfg._explicit = frozenset()
        return cfg
    with path.open("rb") as f:
        data = _toml_load(f)
    if "book" in data:
        table = data["book"]
    else:
        # a bare top-level table is accepted for book keys; other sections
        # (e.g. [docx]) belong to their own config
        table = {k: v for k, v in data.items() if k != "docx"}
    from typing import get_type_hints

    hints = get_type_hints(BookConfig)
    for key, val in table.items():
        if key not in hints:
            raise SystemExit(f"book.toml: unknown key '{key}' (in {path})")
        setattr(cfg, key, _typed(key, val, hints[key]))
    cfg._explicit = frozenset(table.keys())
    if cfg.css and not Path(cfg.css).is_absolute():
        cfg.css = str((path.parent / cfg.css).resolve())
    return cfg


def load_docx_config(src: Path, explicit: Path | None = None) -> DocxConfig:
    """DocxConfig from the [docx] table of book.toml, strict about keys."""
    path = explicit or (src / "book.toml")
    cfg = DocxConfig()
    if not path.is_file():
        return cfg
    with path.open("rb") as f:
        data = _toml_load(f)
    table = data.get("docx", {})
    if not isinstance(table, dict):
        raise SystemExit(f"book.toml: [docx] must be a table (in {path})")
    from typing import get_type_hints

    hints = get_type_hints(DocxConfig)
    for key, val in table.items():
        if key not in hints:
            raise SystemExit(f"book.toml: unknown [docx] key '{key}' (in {path})")
        setattr(cfg, key, _typed(key, val, hints[key]))
    if cfg.theme not in ("gongwen", "github"):
        raise SystemExit(f"book.toml: [docx] theme must be 'gongwen' or 'github' (in {path})")
    if cfg.formula_mode not in ("omml", "text"):
        raise SystemExit(f"book.toml: [docx] formula_mode must be 'omml' or 'text' (in {path})")
    if not 1 <= cfg.toc_depth <= 6:
        raise SystemExit(f"book.toml: [docx] toc_depth must be between 1 and 6 (in {path})")
    if cfg.mermaid_scale <= 0:
        raise SystemExit(f"book.toml: [docx] mermaid_scale must be positive (in {path})")
    return cfg


def fill_defaults(cfg: BookConfig, src: Path) -> BookConfig:
    if not cfg.title:
        cfg.title = src.resolve().name.replace("-", " ").replace("_", " ").strip().title() or "Book"
    if not cfg.date:
        cfg.date = _dt.date.today().isoformat()
    return cfg
