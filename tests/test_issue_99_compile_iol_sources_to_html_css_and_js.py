"""Acceptance tests for issue #99: Compile .iol sources to HTML, CSS, and JavaScript.

Goal:
  Enable .iol source files to compile into HTML for structure, CSS for style,
  and JavaScript for state and handlers.

Acceptance criteria:
- Compiling a .iol file produces HTML output that represents the defined structure.
- Compiling a .iol file produces CSS output that represents the defined style.
- Compiling a .iol file produces JavaScript output that represents the defined
  state and handlers.
- The generated HTML, CSS, and JavaScript outputs are derived from the same
  .iol source.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"


def run(cmd: list[str], *, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)


def iolite_cmd(*args: str) -> list[str]:
    # Prefer the built binary when present; fall back to cargo run for local runs.
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def compile_to_json(src: Path) -> dict[str, str]:
    result = run(iolite_cmd(str(src)))
    return json.loads(result.stdout)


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


def test_compile_iol_source_produces_html_for_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    out = compile_to_json(src)

    html = out["html"]
    # Structure defined in the .iol source is represented as HTML.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Markup handlers are compiled to JS bindings, not inline HTML attributes.
    assert "onclick=" not in html


def test_compile_iol_source_produces_css_for_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    out = compile_to_json(src)

    css = out["css"]
    # Style defined in the .iol source is represented as CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compile_iol_source_produces_js_for_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    out = compile_to_json(src)

    js = out["js"]
    # State defined in the .iol <script> is represented in JS.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # Handlers defined in .iol markup are represented as JS event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_generated_html_css_js_are_derived_from_the_same_iol_source(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    # One compilation of one .iol source yields all three outputs together.
    out = compile_to_json(src)
    assert set(out.keys()) == {"html", "css", "js"}

    # Each output corresponds to the same counter.iol source.
    assert "<h1>Counter</h1>" in out["html"]  # structure (props + markup)
    assert "padding: .5rem 1rem" in out["css"]  # style facet
    assert "let count = state(0)" in out["js"]  # script state
    assert 'addEventListener("click", () => count++)' in out["js"]  # markup handler

    # The `compile` command writes the same three outputs derived from that source.
    run(iolite_cmd("compile", str(src)))
    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"
    assert html_path.is_file()
    assert css_path.is_file()
    assert js_path.is_file()
    assert html_path.read_text(encoding="utf-8") == out["html"]
    assert css_path.read_text(encoding="utf-8") == out["css"]
    assert js_path.read_text(encoding="utf-8") == out["js"]
