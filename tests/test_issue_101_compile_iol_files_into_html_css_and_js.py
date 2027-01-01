"""Acceptance tests for issue #101: Compile .iol files into HTML, CSS, and JS.

Goal:
  Enable .iol source files to be compiled into web outputs consisting of HTML,
  CSS, and JS, covering structure, style, state, and handlers.

Acceptance criteria:
- A .iol file can be compiled to produce HTML output for structure.
- The same compilation produces CSS output for style.
- The same compilation produces JS output for state and handlers.
- The generated HTML, CSS, and JS collectively reflect the structure, style,
  state, and handlers defined in the source .iol file.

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


def test_compile_iol_file_produces_html_for_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure from the .iol markup/props is represented in HTML.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Markup handlers are emitted as JS bindings, not inline HTML attributes.
    assert "onclick=" not in html


def test_same_compilation_produces_css_for_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    # Style from the .iol <style> facet is represented in CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_same_compilation_produces_js_for_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State from the .iol <script> facet is represented in JS.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # Handlers from .iol markup are represented as JS event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_generated_outputs_collectively_reflect_same_iol_source(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    # One compile invocation produces all three outputs from the same .iol source.
    run(iolite_cmd("compile", str(src)))
    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # Structure + style + state + handlers are all present.
    assert "<h1>Counter</h1>" in html
    assert "padding: .5rem 1rem" in css
    assert "let count = state(0)" in js
    assert 'addEventListener("click", () => count++)' in js

    # The default (JSON) transpile of the same source reports the same trio.
    result = run(iolite_cmd(str(src)))
    out = json.loads(result.stdout)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
