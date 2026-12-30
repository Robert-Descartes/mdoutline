# -*- coding: utf-8 -*-
"""LaTeX -> MathML -> OMML conversion for native Word equations.

Both conversion steps are pure Python (latex2mathml and mathml-to-omml), so
no Microsoft Office installation or MML2OMML.XSL is needed.
"""
from __future__ import annotations

from docx.oxml import parse_xml

_MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


class OmmlError(Exception):
    """A LaTeX formula could not be converted into OMML."""


def _normalize_latex(tex: str) -> str:
    # latex2mathml emits the alignment '&' of the aligned environment as a
    # bare <mi>&</mi>, which is not well-formed XML; align handles the same
    # input correctly.
    return (tex.replace(r"\begin{aligned}", r"\begin{align}")
               .replace(r"\end{aligned}", r"\end{align}"))


def latex_to_omml_element(tex: str, display: bool = False):
    """Return an lxml element (<m:oMath> or <m:oMathPara>) for a formula."""
    tex = tex.strip()
    if not tex:
        raise OmmlError("empty formula")
    try:
        import math_ml2omml
    except ImportError as exc:  # pragma: no cover - dependency error path
        raise OmmlError("mathml-to-omml is not installed") from exc
    try:
        fragment = math_ml2omml.latex_to_omml(_normalize_latex(tex), display=display)
    except Exception as exc:  # noqa: BLE001 - converter raises various types
        raise OmmlError(f"{type(exc).__name__}: {exc}") from exc
    try:
        root = parse_xml(
            f'<root xmlns:m="{_MATH_NS}" xmlns:w="{_WORD_NS}">{fragment}</root>'
        )
    except Exception as exc:  # noqa: BLE001
        raise OmmlError(f"invalid OMML output: {exc}") from exc
    if len(root) != 1:
        raise OmmlError("unexpected OMML output shape")
    return root[0]
