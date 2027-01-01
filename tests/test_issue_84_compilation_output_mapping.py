"""Acceptance tests for issue #84: Define .iol compilation output for HTML, CSS, and JS.

The issue asks for a documented mapping that defines how .iol source compiles
into web outputs (structure/style/state/handlers -> HTML/CSS/JS).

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
    # The mapping may be documented in a dedicated compilation doc and/or SPEC.
    parts: list[str] = []
    for path in (COMPILATION_DOC, SPEC_PATH):
        if path.exists():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def test_compilation_mapping_doc_exists() -> None:
    assert COMPILATION_DOC.exists(), (
        "Expected a documented compilation mapping at docs/COMPILATION.md"
    )


def test_mapping_specifies_structure_compiles_to_html() -> None:
    norm = _norm(_mapping_text())
    assert re.search(r"\bstructure\b[^.]*\bcompiles?\s+to\s+html\b", norm), (
        "Documented mapping must specify how .iol structure compiles to HTML"
    )


def test_mapping_specifies_style_compiles_to_css() -> None:
    norm = _norm(_mapping_text())
    assert re.search(r"\bstyle\b[^.]*\bcompiles?\s+to\s+css\b", norm), (
        "Documented mapping must specify how .iol style compiles to CSS"
    )


def test_mapping_specifies_state_compiles_to_javascript() -> None:
    norm = _norm(_mapping_text())
    assert re.search(r"\bstate\b[^.]*\bcompiles?\s+to\s+javascript\b", norm), (
        "Documented mapping must specify how .iol state compiles to JavaScript"
    )


def test_mapping_specifies_handlers_compile_to_javascript() -> None:
    norm = _norm(_mapping_text())
    assert re.search(r"\bhandlers?\b[^.]*\bcompiles?\s+to\s+javascript\b", norm), (
        "Documented mapping must specify how .iol handlers compile to JavaScript"
    )


def test_compilation_doc_covers_all_four_concerns_together() -> None:
    """The mapping is explicit and grouped as a compilation-output mapping."""
    doc = COMPILATION_DOC.read_text(encoding="utf-8").lower()
    for needle in ("structure", "style", "state", "handler", "html", "css", "javascript"):
        assert needle in doc, f"docs/COMPILATION.md missing {needle!r}"
    # Mentions the .iol source / three outputs.
    assert ".iol" in doc
    assert "mapping" in doc


def test_spec_still_states_compilation_output_mapping() -> None:
    """SPEC keeps the canonical concern-to-output mapping (regression guard)."""
    spec = _norm(SPEC_PATH.read_text(encoding="utf-8"))
    assert re.search(r"\bstructure\b[^.]*\bcompiles to html\b", spec)
    assert re.search(r"\bstyle\b[^.]*\bcompiles to css\b", spec)
    assert re.search(r"\bstate\b[^.]*\bcompiles to javascript\b", spec)
    assert re.search(r"\bhandlers?\b[^.]*\bcompile(?:s)? to javascript\b", spec)
