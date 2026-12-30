# -*- coding: utf-8 -*-
"""Stitch chapter markdown files into one styled HTML document.

Numeric headings keep readable ids ("# 7 ..." -> sec-7, "## 7.9 ..." -> sec-7-9);
any other heading gets a slug id. Duplicate ids are uniquified with a -2/-3
suffix and reported on stderr, so a duplicated section number degrades to a
warning instead of silently hijacking TOC links.
"""
from __future__ import annotations

import html as _html
import re
import sys
from pathlib import Path

import markdown

THEME_DIR = Path(__file__).parent / "theme"
VENDOR_DIR = Path(__file__).parent / "assets" / "vendor"


def _mermaid_fence(source, language, css_class, options, md, **kwargs):
    """superfences custom fence: a ```mermaid block becomes a render target."""
    return f'<pre class="mermaid">{_html.escape(source)}</pre>'


_MD = markdown.Markdown(
    extensions=[
        "tables",
        "sane_lists",
        "pymdownx.tilde",
        "pymdownx.arithmatex",  # $..$ / $$..$$ -> .arithmatex spans for KaTeX
        "pymdownx.superfences",  # fences + mermaid custom fence (replaces fenced_code)
    ],
    extension_configs={
        "pymdownx.arithmatex": {"generic": True},
        "pymdownx.superfences": {
            "custom_fences": [
                {"name": "mermaid", "class": "mermaid", "format": _mermaid_fence}
            ]
        },
    },
    output_format="html5",
)

_num = re.compile(r"^\s*(\d+)(?:\.(\d+))?(?![\d.])")  # "7", "7.9" but not "7.9.1"
_tag = re.compile(r"<(h1|h2)>(.*?)</\1>", re.DOTALL)
_inline = re.compile(r"<[^>]+>")
_img_src = re.compile(r"(<img\b[^>]*?\ssrc=)([\"'])([^\"']+)\2", re.IGNORECASE)
_remote_src = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//|#)")


def slugify(title: str) -> str:
    """ascii alnum + CJK kept, everything else collapsed to single '-'."""
    s = title.strip().lower()
    out, prev_dash = [], False
    for ch in s:
        if ch.isalnum() and (ch.isascii() or ord(ch) > 0x2E7F):
            out.append(ch)
            prev_dash = False
        elif not prev_dash:
            out.append("-")
            prev_dash = True
    return "".join(out).strip("-") or "h"


_math_text = re.compile(r"\\[()\[\]].*?\\[()\]]", re.DOTALL)


def strip_inline(text: str) -> str:
    """Plain text of a rendered heading.

    Tags are dropped and math payloads are omitted, so the TOC link text, the
    heading id source and the outline title all derive from the same string
    and bookmark matching stays exact.
    """
    return " ".join(_math_text.sub("", _inline.sub("", text)).split())


def resolve_local_image(raw: str, base_dir: Path) -> Path | None:
    """Resolve a chapter-relative image src to a local Path.

    Returns None for remote URLs, anchors and non-file schemes, which the
    HTML path leaves to the browser and the Word path handles separately.
    """
    from urllib.parse import unquote, urlsplit

    decoded = _html.unescape(raw)
    if re.match(r"^[A-Za-z]:[\\/]", decoded) or decoded.startswith("\\\\"):
        # windows drive / UNC paths look like a "C:" scheme to the generic
        # remote check but are local files
        return Path(decoded).resolve()
    if decoded.startswith("#") or _remote_src.match(decoded):
        return None
    # split BEFORE unquoting: a literal %23 inside a filename is a character,
    # not a fragment separator; only the path component gets decoded
    parts = urlsplit(decoded)
    if parts.scheme or parts.netloc:
        return None
    return (base_dir / unquote(parts.path)).resolve()


def _abs_img_src(raw: str, base_dir: Path) -> str:
    """Chapter-relative image src -> absolute file URI; remote srcs unchanged."""
    local = resolve_local_image(raw, base_dir)
    return local.as_uri() if local is not None else raw


class _IdGen:
    def __init__(self) -> None:
        self.used: set[str] = set()

    def __call__(self, title: str, warn_where: str) -> str:
        m = _num.match(title)
        hid = f"sec-{m.group(1)}" + (f"-{m.group(2)}" if m.group(2) else "") if m else slugify(title)
        if hid in self.used:
            print(f"mdoutline: warning: duplicate heading id '{hid}' ({warn_where}: {title!r}); "
                  f"appending suffix", file=sys.stderr)
            n = 2
            while f"{hid}-{n}" in self.used:
                n += 1
            hid = f"{hid}-{n}"
        self.used.add(hid)
        return hid


_h1_start = re.compile(r"(?=<h1\b)")


def _chapter_tuple(body_html: str, fallback_title: str, base_dir: Path):
    """(title, id, [(sub_title, sub_id)], body_html, base_dir) for one chapter."""
    h1m = re.search(r"<h1[^>]*>(.*?)</h1>", body_html, re.DOTALL)
    title = strip_inline(h1m.group(1)) if h1m else fallback_title
    cid = re.search(r'<h1[^>]*id="([^"]+)"', body_html).group(1) if h1m else ""
    subs = [
        (strip_inline(m.group(2)), m.group(1))
        for m in re.finditer(r'<h2[^>]*id="([^"]+)">(.*?)</h2>', body_html, re.DOTALL)
    ]
    return title, cid, subs, body_html, base_dir


def render_chapters(src: Path, image_uris: bool = True):
    """[(h1_title, h1_id, [(h2_title, h2_id)], body_html, base_dir)] in filename order.

    src is a directory of *.md chapters or a single markdown file; in the
    latter case every h1 in the file starts its own chapter, as documented.
    With image_uris=True relative image srcs are rewritten to absolute file
    URIs for the HTML output; with False they stay as written and base_dir
    lets another backend (Word) resolve them against the chapter file.
    """
    files = [src] if src.is_file() else sorted(src.glob("*.md"))
    if not files:
        raise SystemExit(f"no .md chapters found in {src}")
    ids = _IdGen()
    chapters = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        _MD.reset()
        body = _MD.convert(text)

        def add_ids(m: re.Match) -> str:
            tag, inner = m.group(1), m.group(2)
            hid = ids(strip_inline(inner), path.name)
            return f'<{tag} id="{hid}">{inner}</{tag}>'

        body = _tag.sub(add_ids, body)

        # The html lands in a temp dir far from the chapters; rewrite relative
        # image paths to absolute file URIs resolved against the chapter file.
        # Best effort for raw-html <img>: only quoted src="..." forms are
        # matched; markdown-generated images always use that form.
        base_dir = path.parent

        if image_uris:
            def _fix_img(m: re.Match) -> str:
                uri = _abs_img_src(m.group(3), base_dir)
                if uri == m.group(3):
                    return m.group(0)
                return m.group(1) + m.group(2) + uri + m.group(2)

            body = _img_src.sub(_fix_img, body)

        if src.is_file():
            # every h1 starts its own chapter; content before the first h1
            # (if any) belongs to the first chapter that follows it
            parts = [p for p in _h1_start.split(body) if p.strip()]
            if len(parts) > 1 and "<h1" not in parts[0]:
                parts[1] = parts[0] + parts[1]
                parts = parts[1:]
            chapters.extend(_chapter_tuple(p, path.stem, base_dir) for p in parts)
        else:
            chapters.append(_chapter_tuple(body, path.stem, base_dir))
    if not chapters:
        chapters.append(_chapter_tuple(body, files[0].stem, files[0].parent))
    return chapters


# ---- vendored math/diagram engines, inlined only when the book uses them ----

# Readiness protocol: sets window.__mdoutlineDone after fonts, images, KaTeX
# and mermaid have all finished, so render_pdf can wait for a fully laid-out
# page instead of guessing a fixed delay.
_BOOTSTRAP = r"""
(function () {
  window.__mdoutlineDone = false;
  function fontsReady() {
    return (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve();
  }
  function withTimeout(p, ms) {
    return Promise.race([p, new Promise(function (res) { setTimeout(res, ms); })]);
  }
  function imgsReady() {
    // each image gets its own 10 s cap: one hanging remote image must not
    // stall the whole build for the full readiness timeout
    return Promise.all(Array.prototype.map.call(document.images, function (im) {
      if (im.complete) { return Promise.resolve(); }
      var loaded = new Promise(function (res) { im.onload = res; im.onerror = res; });
      return withTimeout(loaded, 10000);
    }));
  }
  function mathRender() {
    if (window.renderMathInElement) {
      // the TOC and cover keep literal math text: the outline title and the
      // TOC link text must stay byte-identical for exact bookmark matching
      try {
        renderMathInElement(document.body,
                            { throwOnError: false, ignoredClasses: ['toc', 'cover'] });
      } catch (e) {}
    }
  }
  function mermaidFail(blocks, e) {
    Array.prototype.forEach.call(blocks, function (el) {
      el.textContent = 'mermaid render failed: ' + (e && e.message ? e.message : e);
    });
  }
  function mermaidRender() {
    // mermaid.init() (9.x) is async and returns a promise: the readiness
    // protocol must wait for it, or big diagrams print half-drawn.
    var blocks = document.querySelectorAll('pre.mermaid');
    if (!window.mermaid || !blocks.length) { return Promise.resolve(); }
    try {
      window.mermaid.initialize({ startOnLoad: false, flowchart: { useMaxWidth: true } });
      return Promise.resolve(window.mermaid.init(undefined, blocks))
        .catch(function (e) { mermaidFail(blocks, e); });
    } catch (e) {
      mermaidFail(blocks, e);
      return Promise.resolve();
    }
  }
  function start() {
    Promise.all([fontsReady(), imgsReady()])
      .then(function () { mathRender(); return mermaidRender(); })
      .then(fontsReady)
      .then(function () { window.__mdoutlineDone = true; },
            function () { window.__mdoutlineDone = true; });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
"""

_vendor_cache: dict = {}


def _vendor_text(rel: str) -> str:
    key = ("text", rel)
    if key not in _vendor_cache:
        _vendor_cache[key] = (VENDOR_DIR / rel).read_text(encoding="utf-8")
    return _vendor_cache[key]


def _katex_css() -> str:
    """katex.min.css with every woff2 font inlined as a base64 data URI."""
    key = "katex-css"
    if key not in _vendor_cache:
        import base64

        def _inline(m: re.Match) -> str:
            data = (VENDOR_DIR / "katex" / "fonts" / m.group(1)).read_bytes()
            return "url(data:font/woff2;base64," + base64.b64encode(data).decode("ascii") + ")"

        css = re.sub(
            r"url\(fonts/([A-Za-z0-9_.-]+\.woff2)\)", _inline, _vendor_text("katex/katex.min.css")
        )
        # Chromium targets only need the inlined woff2; drop the woff/ttf
        # fallback src entries so no relative url(fonts/...) survives.
        css = re.sub(r",\s*url\(fonts/[^)]+\)\s*format\(\"[^\"]+\"\)", "", css)
        _vendor_cache[key] = css
    return _vendor_cache[key]


_script_close = re.compile(r"(</)(script|style)", re.IGNORECASE)


def _inline_safe(text: str) -> str:
    r"""Escape closing tags that would end their own inline <script>/<style>.

    "\/" equals "/" inside JS strings/regexes and CSS url() tokens, so the
    escaped forms keep the payload identical while the HTML parser sees no
    premature closing tag.
    """
    text = _script_close.sub(r"\1\\/\2", text)
    return text.replace("<!--", "<\\!--")


def _head_extras(bodies: str) -> str:
    """<style>/<script> tags for features this book actually uses; all offline."""
    parts: list[str] = []
    if 'class="arithmatex"' in bodies:
        parts.append("<style>" + _inline_safe(_katex_css()) + "</style>")
        parts.append("<script>" + _inline_safe(_vendor_text("katex/katex.min.js")) + "</script>")
        parts.append("<script>" + _inline_safe(_vendor_text("katex/auto-render.min.js")) + "</script>")
    if '<pre class="mermaid"' in bodies:
        parts.append("<script>" + _inline_safe(_vendor_text("mermaid.min.js")) + "</script>")
    parts.append("<script>" + _BOOTSTRAP + "</script>")
    return "\n".join(parts)


def _toc_html(chapters, toc_title: str) -> str:
    parts = [f'<nav id="toc" class="toc"><h1 class="toc-title">{_html.escape(toc_title)}</h1><ol class="toc-chapters">']
    for title, cid, subs, _, _ in chapters:
        parts.append(f'<li><a href="#{cid}">{_html.escape(title)}</a>')
        if subs:
            parts.append('<ul class="toc-sub">')
            for text, sid in subs:
                parts.append(f'<li><a href="#{sid}">{_html.escape(text)}</a></li>')
            parts.append("</ul>")
        parts.append("</li>")
    parts.append("</ol></nav>")
    return "\n".join(parts)


def _cover_html(cfg) -> str:
    if not cfg.cover:
        return ""
    meta_rows = ""
    for label, value in (("Authors", cfg.authors), ("Date", cfg.date)):
        if value:
            meta_rows += (
                f"<tr><td><strong>{_html.escape(label)}</strong></td>"
                f"<td>{_html.escape(value)}</td></tr>"
            )
    summary = f'<div class="cover-summary">{_html.escape(cfg.summary)}</div>' if cfg.summary else ""
    return f"""<section class="cover">
  <div class="cover-band">
    <h1>{_html.escape(cfg.title)}</h1>
    {f'<div class="sub">{_html.escape(cfg.subtitle)}</div>' if cfg.subtitle else ''}
  </div>
  {summary}
  <div class="cover-meta"><table>{meta_rows}</table></div>
  <div class="cover-foot">{_html.escape(cfg.title)}</div>
</section>"""


def build_html(src: Path, out: Path, cfg) -> Path:
    chapters = render_chapters(src)
    css = (THEME_DIR / "default.css").read_text(encoding="utf-8")
    if cfg.css:
        css += "\n/* ---- user css ---- */\n" + Path(cfg.css).read_text(encoding="utf-8")
    extras = _head_extras("".join(body for _, _, _, body, _ in chapters))
    doc = f"""<!DOCTYPE html>
<html lang="{_html.escape(cfg.lang)}">
<head>
<meta charset="utf-8">
<title>{_html.escape(cfg.title)}</title>
<style>{css}</style>
{extras}
</head>
<body>
{_cover_html(cfg)}
{_toc_html(chapters, cfg.toc_title)}
    {chr(10).join(f'<section class="chapter">{body}</section>' for _, _, _, body, _ in chapters)}
</body>
</html>
"""
    out.write_text(doc, encoding="utf-8")
    return out


def headings_from_html(html_path: Path):
    """[(level, plain_title)] for h1/h2 in document order -- input for bookmarks."""
    text = html_path.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"<(h1|h2)[^>]*id=[\"']([^\"']+)[\"'][^>]*>(.*?)</\1>", text, re.DOTALL):
        out.append((1 if m.group(1) == "h1" else 2, strip_inline(m.group(3))))
    return out
