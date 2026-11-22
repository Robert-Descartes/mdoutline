# -*- coding: utf-8 -*-
"""Render the stitched HTML to PDF via playwright-driven Chromium."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _browser_executable(cfg) -> str | None:
    env = os.environ.get("MDOUTLINE_BROWSER")
    return env or (cfg.browser_path or None)


def render_pdf(html_path: Path, pdf_path: Path, cfg) -> Path:
    from playwright.sync_api import sync_playwright
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    header, footer = cfg.header_footer_templates()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=_browser_executable(cfg),
            args=["--no-sandbox", "--disable-gpu", "--font-render-hinting=none"],
        )
        try:
            page = browser.new_page()
            # domcontentloaded first: one hanging subresource must not kill
            # the build before the graceful waits below get their chance
            try:
                page.goto(html_path.resolve().as_uri(),
                          wait_until="domcontentloaded", timeout=60_000)
            except PlaywrightTimeoutError:
                print("mdoutline: warning: page load timeout, printing anyway",
                      file=sys.stderr)
            # the load event covers images and css-referenced assets for plain
            # html (the `render` subcommand has no readiness hook); bounded
            # and non-fatal so a hung remote image only costs a warning
            try:
                page.wait_for_load_state("load", timeout=30_000)
            except PlaywrightTimeoutError:
                print("mdoutline: warning: slow subresources, printing anyway",
                      file=sys.stderr)
            # Readiness protocol: generated html sets window.__mdoutlineDone
            # once fonts, images, KaTeX and mermaid have all settled, so the
            # printed page is never a half-rendered one.
            page.evaluate("document.fonts.ready")
            if page.evaluate("typeof window.__mdoutlineDone !== 'undefined'"):
                try:
                    page.wait_for_function("window.__mdoutlineDone === true", timeout=60_000)
                except PlaywrightTimeoutError:
                    print("mdoutline: warning: render readiness timeout, printing anyway",
                          file=sys.stderr)
            page.wait_for_timeout(cfg.settle_ms)
            page.pdf(
                path=str(pdf_path),
                format=cfg.page_format,
                print_background=True,
                display_header_footer=True,
                header_template=header,
                footer_template=footer,
                margin=cfg.margins(),
            )
        finally:
            browser.close()
    return pdf_path
