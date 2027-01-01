"""Acceptance tests for issue #166: Define .iol output mapping to HTML, CSS, and JS.

Goal:
  Define the `.iol` format's output mapping so that `.iol` source compiles to web
  artifacts: HTML for structure, CSS for style, and JavaScript for state and handlers.

Acceptance criteria:
- [ ] `.iol` structure is emitted as HTML
- [ ] `.iol` style is emitted as CSS
- [ ] `.iol` state is emitted as JavaScript
- [ ] `.iol` handlers are emitted as JavaScript
- [ ] The mapping is documented or reflected consistently with the roadmap item

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"
SPEC_PATH = REPO_ROOT / "docs" / "SPEC.md"
COMPILATION_DOC = REPO_ROOT / "docs" / "COMPILATION.md"
ROADMAP_PATH = REPO_ROOT / "docs" / "ROADMAP.md"


def run(cmd: list[str], *, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)


def iolite_cmd(*args: str) -> list[str]:
    # Prefer the built binary when present; fall back to cargo run for local runs.
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


# A single .iol source that carries structure, style, state, and handlers.
COUNTER_IOL = """props title = "Counter"

<h1>{title}
<p>Count: {count}
<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<style>
  button { padding: .5rem 1rem; border-radius: .5rem; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = `${title}: ${count}` })
</script>
"""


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
    """Accept explicit 'maps/compiles/emits ... to <output>' mapping language."""
    concern_pat = rf"\b{re.escape(concern)}\b"
    output_pat = rf"\b{re.escape(output)}\b"
    patterns = [
        rf"{concern_pat}[^.\n]{{0,120}}\b(?:maps?|compiles?|emits?)\s+(?:to|into|as)\s+[^.\n]{{0,40}}{output_pat}",
        rf"{concern_pat}[^.\n]{{0,120}}\b(?:->|→)\s*[^.\n]{{0,40}}{output_pat}",
    ]
    return any(re.search(p, norm) for p in patterns)


def test_mapping_is_documented_for_structure_style_state_handlers() -> None:
    """The mapping is documented (SPEC / COMPILATION doc) for all four concerns."""
    norm = _norm(_mapping_text())
    assert _has_mapping(norm, "structure", "html"), (
        "Documented mapping must specify that .iol structure is emitted/mapped to HTML"
    )
    assert _has_mapping(norm, "style", "css"), (
        "Documented mapping must specify that .iol style is emitted/mapped to CSS"
    )
    assert _has_mapping(norm, "state", "javascript"), (
        "Documented mapping must specify that .iol state is emitted/mapped to JavaScript"
    )
    assert _has_mapping(norm, "handler", "javascript") or _has_mapping(
        norm, "handlers", "javascript"
    ), "Documented mapping must specify that .iol handlers are emitted/mapped to JavaScript"


def test_roadmap_reflects_iol_output_mapping() -> None:
    """The roadmap item for .iol -> HTML+CSS+JS is present and marked done."""
    roadmap = ROADMAP_PATH.read_text(encoding="utf-8")
    # The roadmap must mention the mapping.
    assert ".iol" in roadmap
    assert "HTML" in roadmap
    assert "CSS" in roadmap
    assert "JS" in roadmap
    # The specific Phase 2 mapping item should be reflected as completed.
    # Accept either the exact checked line or a checked line containing the same mapping.
    pattern = re.compile(
        r"^- \[x\]\s+`?\.iol`?\s*(?:->|→)\s*HTML\s*\+\s*CSS\s*\+\s*JS\b.*structure.*style.*state.*handler",
        re.IGNORECASE | re.MULTILINE,
    )
    assert pattern.search(roadmap), (
        "docs/ROADMAP.md must reflect the .iol -> HTML + CSS + JS mapping item as completed "
        "(checked) consistently with the defined mapping"
    )


def test_iol_structure_is_emitted_as_html(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure from .iol markup/props is emitted as HTML.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handlers belong to JS output, not inline HTML attributes.
    assert "onclick=" not in html


def test_iol_style_is_emitted_as_css(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    # Style from the .iol <style> facet is emitted as CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_iol_state_is_emitted_as_javascript(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State declared in the .iol <script> facet is emitted as JavaScript.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js


def test_iol_handlers_are_emitted_as_javascript(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # Handlers declared on .iol markup are emitted as JavaScript event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_mapping_is_consistent_across_compile_and_transpile_json(tmp_path: Path) -> None:
    """The same .iol source maps consistently to HTML/CSS/JS across outputs."""
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))
    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # structure -> HTML, style -> CSS, state+handlers -> JS
    assert "<h1>Counter</h1>" in html
    assert "padding: .5rem 1rem" in css
    assert "let count = state(0)" in js
    assert 'addEventListener("click", () => count++)' in js

    # JSON transpile surface exposes the same mapping.
    result = run(iolite_cmd(str(src)))
    out = json.loads(result.stdout)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
