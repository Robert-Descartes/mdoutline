# -*- coding: utf-8 -*-
"""Rasterize mermaid diagrams and non-native images to PNG via Playwright.

Word cannot run mermaid.js and python-docx only embeds raster formats it
recognizes, so both kinds of assets are drawn by the same Chromium engine the
PDF path already uses and embedded as PNG at a configurable pixel ratio.
"""
from __future__ import annotations

import html as _html
import os
import sys
from pathlib import Path

from .htmlbuild import VENDOR_DIR


def _executable(browser_path: str | None) -> str | None:
    return os.environ.get("MDOUTLINE_BROWSER") or (browser_path or None)


def _warn(message: str) -> None:
    print(f"mdoutline: warning: {message}", file=sys.stderr)


def _new_page(p, browser_path: str | None, scale: float):
    browser = p.chromium.launch(
        executable_path=_executable(browser_path),
        args=["--no-sandbox", "--disable-gpu", "--font-render-hinting=none"],
    )
    context = browser.new_context(
        viewport={"width": 2400, "height": 1800},
        device_scale_factor=scale,
    )
    page = context.new_page()
    return browser, page


_MERMAID_CSS = """
html, body { margin: 0; padding: 0; background: #ffffff; }
pre.mermaid { display: inline-block; margin: 0; padding: 8px;
  background: #ffffff; font-family: "Segoe UI", Arial, sans-serif; }
"""


def render_mermaid(sources, out_dir: Path, scale: float = 2.0,
                   browser_path: str | None = None):
    """Render the given mermaid sources to PNGs.

    Returns {source: (png_path, width_in_inches)}. Sources that fail to render
    are listed in a warning and omitted from the result; the caller falls back
    to a code block for them.
    """
    unique = list(dict.fromkeys(s for s in sources if s.strip()))
    if not unique:
        return {}
    out_dir.mkdir(parents=True, exist_ok=True)
    blocks = "\n".join(
        f'<pre class="mermaid">{_html.escape(s)}</pre>' for s in unique
    )
    doc = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        + _MERMAID_CSS
        + "</style></head><body>"
        + blocks
        + "</body></html>"
    )
    js = (VENDOR_DIR / "mermaid.min.js").read_text(encoding="utf-8")
    result = {}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser, page = _new_page(p, browser_path, scale)
            try:
                page.set_content(doc, wait_until="load")
                page.add_script_tag(content=js)
                page.evaluate(
                    """async () => {
                        await document.fonts.ready;
                        mermaid.initialize({ startOnLoad: false,
                            securityLevel: 'strict',
                            flowchart: { useMaxWidth: false } });
                        const blocks = Array.from(document.querySelectorAll('pre.mermaid'));
                        for (let i = 0; i < blocks.length; i++) {
                            const block = blocks[i];
                            try {
                                let svg = mermaid.render('mdoutline-mermaid-' + i, block.textContent);
                                if (svg && typeof svg.then === 'function') {
                                    svg = await svg;
                                }
                                block.innerHTML = svg;
                            } catch (e) {
                                block.textContent = 'mermaid render failed: ' + e;
                            }
                        }
                    }"""
                )
                page.wait_for_timeout(150)
                for i, (source, element) in enumerate(
                        zip(unique, page.query_selector_all("pre.mermaid"))):
                    if element.query_selector("svg") is None:
                        _warn(f"mermaid diagram {i + 1} did not render; "
                              "keeping its source as a code block")
                        continue
                    box = element.bounding_box()
                    if not box or box["width"] <= 0 or box["height"] <= 0:
                        _warn(f"mermaid diagram {i + 1} has an empty bounding box")
                        continue
                    png = out_dir / f"mermaid-{i + 1}.png"
                    element.screenshot(path=str(png))
                    result[source] = (png, box["width"] / 96.0)
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - a missing browser must not kill the build
        _warn(f"could not rasterize mermaid diagrams ({exc}); keeping sources as code")
        return {}
    return result


_RASTER_CSS = """
html, body { margin: 0; padding: 0; background: #ffffff; }
div.job { display: inline-block; background: #ffffff; }
img { display: block; max-width: 2400px; height: auto; }
"""


def rasterize_images(jobs, out_dir: Path, scale: float = 2.0,
                     browser_path: str | None = None):
    """Rasterize local image files (e.g. SVG/WebP) to PNG.

    jobs is an ordered mapping {key: local_path}. Returns
    {key: (png_path, width_in_inches)}.
    """
    if not jobs:
        return {}
    out_dir.mkdir(parents=True, exist_ok=True)
    blocks = []
    for i, path in enumerate(jobs.values()):
        uri = path.as_uri()
        blocks.append(f'<div class="job" data-i="{i}"><img src="{_html.escape(uri, quote=True)}"></div>')
    doc = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        + _RASTER_CSS
        + "</style></head><body>"
        + "\n".join(blocks)
        + "</body></html>"
    )
    result = {}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser, page = _new_page(p, browser_path, scale)
            try:
                page.set_content(doc, wait_until="load")
                page.evaluate(
                    """async () => {
                        await document.fonts.ready;
                        await Promise.all(Array.from(document.images).map(function (im) {
                            return im.complete ? Promise.resolve()
                                : new Promise(function (res) { im.onload = res; im.onerror = res; });
                        }));
                    }"""
                )
                page.wait_for_timeout(100)
                elements = page.query_selector_all("div.job")
                for i, (key, element) in enumerate(zip(jobs.keys(), elements)):
                    img = element.query_selector("img")
                    box = img.bounding_box() if img is not None else None
                    if not box or box["width"] <= 0 or box["height"] <= 0:
                        _warn(f"image could not be rasterized: {jobs[key]}")
                        continue
                    png = out_dir / f"image-{i + 1}.png"
                    img.screenshot(path=str(png))
                    result[key] = (png, box["width"] / 96.0)
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001
        _warn(f"could not rasterize vector/unsupported images ({exc})")
        return {}
    return result
