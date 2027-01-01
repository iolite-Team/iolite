"""Acceptance tests for issue #103: Compile .iol files into HTML, CSS, and JS outputs.

Goal:
  Enable .iol files to be compiled into web outputs, producing HTML for
  structure, CSS for style, and JavaScript for state and handlers.

Acceptance criteria:
- Compiling a .iol file produces HTML output that represents the defined structure
- Compiling a .iol file produces CSS output that represents the defined style
- Compiling a .iol file produces JavaScript output that represents the defined state
- Compiling a .iol file produces JavaScript output that wires the defined handlers
- The generated HTML, CSS, and JS outputs correspond to the same source .iol file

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


def test_compile_iol_file_produces_html_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure defined in the .iol source is represented in HTML.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Markup handlers are wired in JS, not emitted as inline HTML attributes.
    assert "onclick=" not in html


def test_compile_iol_file_produces_css_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    # Style defined in the .iol <style> facet is represented in CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compile_iol_file_produces_js_representing_state(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State defined in the .iol <script> facet is represented in JS.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js


def test_compile_iol_file_produces_js_wiring_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # Handlers defined in .iol markup are wired as JS event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_html_css_js_outputs_correspond_to_same_source_iol_file(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    # One compile invocation produces all three outputs from the same .iol source.
    run(iolite_cmd("compile", str(src)))
    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # Each output corresponds to the same counter.iol source.
    assert "<h1>Counter</h1>" in html  # structure (props + markup)
    assert "padding: .5rem 1rem" in css  # style facet
    assert "let count = state(0)" in js  # script state
    assert 'addEventListener("click", () => count++)' in js  # markup handler

    # The JSON transpile of the same source reports the same trio.
    result = run(iolite_cmd(str(src)))
    out = json.loads(result.stdout)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
