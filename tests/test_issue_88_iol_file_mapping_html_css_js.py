"""Acceptance tests for issue #88: Define .iol file mapping to HTML, CSS, and JS.

The issue asks for a documented mapping that defines how .iol files map to
web outputs:
- .iol structure maps to HTML output
- .iol style maps to CSS output
- .iol state maps to JavaScript output
- .iol handlers map to JavaScript output

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "docs" / "SPEC.md"
COMPILATION_DOC = REPO_ROOT / "docs" / "COMPILATION.md"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _mapping_text() -> str:
    # The mapping may be documented in a dedicated compilation/mapping doc and/or SPEC.
    parts: list[str] = []
    for path in (COMPILATION_DOC, SPEC_PATH):
        if path.exists():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _has_mapping(norm: str, concern: str, output: str) -> bool:
    """Accept explicit 'maps/compiles ... to <output>' mapping language."""
    concern_pat = rf"\b{re.escape(concern)}\b"
    output_pat = rf"\b{re.escape(output)}\b"
    patterns = [
        rf"{concern_pat}[^.\n]{{0,120}}\b(?:maps?|compiles?)\s+(?:to|into)\s+[^.\n]{{0,40}}{output_pat}",
        rf"{concern_pat}[^.\n]{{0,120}}\b(?:->|→)\s*[^.\n]{{0,40}}{output_pat}",
    ]
    return any(re.search(p, norm) for p in patterns)


def test_compilation_mapping_doc_exists() -> None:
    assert COMPILATION_DOC.exists(), (
        "Expected a documented .iol mapping at docs/COMPILATION.md"
    )


def test_mapping_specifies_structure_maps_to_html_output() -> None:
    norm = _norm(_mapping_text())
    assert _has_mapping(norm, "structure", "html"), (
        "Documented mapping must specify that .iol structure maps to HTML output"
    )


def test_mapping_specifies_style_maps_to_css_output() -> None:
    norm = _norm(_mapping_text())
    assert _has_mapping(norm, "style", "css"), (
        "Documented mapping must specify that .iol style maps to CSS output"
    )


def test_mapping_specifies_state_maps_to_javascript_output() -> None:
    norm = _norm(_mapping_text())
    assert _has_mapping(norm, "state", "javascript"), (
        "Documented mapping must specify that .iol state maps to JavaScript output"
    )


def test_mapping_specifies_handlers_map_to_javascript_output() -> None:
    norm = _norm(_mapping_text())
    # allow "handler" or "handlers"
    assert _has_mapping(norm, "handler", "javascript") or _has_mapping(norm, "handlers", "javascript"), (
        "Documented mapping must specify that .iol handlers map to JavaScript output"
    )


def test_mapping_is_presented_as_iol_file_mapping() -> None:
    doc = COMPILATION_DOC.read_text(encoding="utf-8").lower()
    assert ".iol" in doc
    assert "mapping" in doc
    # Ensure the doc names all four concerns and all three outputs.
    for needle in ("structure", "style", "state", "handler", "html", "css", "javascript"):
        assert needle in doc, f"docs/COMPILATION.md missing {needle!r}"


def test_spec_keeps_canonical_iol_output_mapping() -> None:
    """SPEC keeps the canonical concern-to-output mapping (regression guard)."""
    spec = _norm(SPEC_PATH.read_text(encoding="utf-8"))
    assert _has_mapping(spec, "structure", "html")
    assert _has_mapping(spec, "style", "css")
    assert _has_mapping(spec, "state", "javascript")
    assert _has_mapping(spec, "handler", "javascript") or _has_mapping(spec, "handlers", "javascript")
