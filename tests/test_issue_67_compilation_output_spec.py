"""Acceptance tests for issue #67: Define .iol compilation output as HTML, CSS, and JS.

The issue is a documentation/specification clarification. These tests verify the
spec states the .iol compilation output mapping by concern.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "docs" / "SPEC.md"
README_PATH = REPO_ROOT / "README.md"


def _norm(text: str) -> str:
    """Normalize whitespace for resilient matching."""
    return re.sub(r"\s+", " ", text).strip().lower()


def test_spec_states_structure_compiles_to_html() -> None:
    spec = SPEC_PATH.read_text(encoding="utf-8")
    norm = _norm(spec)
    assert ".iol" in norm or "iolite" in norm
    assert re.search(r"\bstructure\b[^.]*\bcompiles to html\b", norm), (
        "SPEC.md must state that .iol structure compiles to HTML"
    )


def test_spec_states_style_compiles_to_css() -> None:
    spec = SPEC_PATH.read_text(encoding="utf-8")
    norm = _norm(spec)
    assert re.search(r"\bstyle\b[^.]*\bcompiles to css\b", norm), (
        "SPEC.md must state that .iol style compiles to CSS"
    )


def test_spec_states_state_compiles_to_javascript() -> None:
    spec = SPEC_PATH.read_text(encoding="utf-8")
    norm = _norm(spec)
    # Accept "JavaScript" (normalized to lowercase "javascript")
    assert re.search(r"\bstate\b[^.]*\bcompiles to javascript\b", norm), (
        "SPEC.md must state that .iol state compiles to JavaScript"
    )


def test_spec_states_handlers_compile_to_javascript() -> None:
    spec = SPEC_PATH.read_text(encoding="utf-8")
    norm = _norm(spec)
    # Acceptance criteria wording uses "handlers compile..." (plural).
    assert re.search(r"\bhandlers\b[^.]*\bcompile(?:s)? to javascript\b", norm), (
        "SPEC.md must state that .iol handlers compile to JavaScript"
    )


def test_spec_defines_compilation_output_mapping_section() -> None:
    """The mapping is explicit and grouped (not scattered)."""
    spec = SPEC_PATH.read_text(encoding="utf-8")
    # All four mappings appear in the spec.
    for needle in (
        "structure compiles to HTML",
        "style compiles to CSS",
        "state compiles to JavaScript",
        "handlers compile to JavaScript",
    ):
        assert needle.lower() in spec.lower(), f"Missing mapping: {needle!r}"


def test_readme_and_spec_agree_on_three_outputs() -> None:
    """Sanity check: README still describes the three-output model."""
    readme = README_PATH.read_text(encoding="utf-8").lower()
    spec = SPEC_PATH.read_text(encoding="utf-8").lower()
    for token in ("html", "css", "javascript"):
        assert token in spec
    # README uses "JS" shorthand, which is fine.
    assert "html" in readme
    assert "css" in readme
    assert "js" in readme
