"""Acceptance tests for issue #109: Map .iol files to HTML, CSS, and JS outputs.

Goal:
  Define and implement the mapping from `.iol` source files to web outputs:
  HTML for structure, CSS for style, and JavaScript for state and handlers.

Acceptance criteria:
- A `.iol` input produces HTML output that represents structure.
- A `.iol` input produces CSS output that represents style.
- A `.iol` input produces JavaScript output that represents state.
- A `.iol` input produces JavaScript output that represents handlers.
- The `.iol`-to-HTML/CSS/JS mapping covers structure, style, state, and
  handlers as specified.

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


def test_iol_input_produces_html_output_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure from the .iol markup/props is represented as HTML.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Markup handlers are mapped to JS, not emitted as inline HTML attributes.
    assert "onclick=" not in html


def test_iol_input_produces_css_output_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    # Style from the .iol <style> facet is represented as CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_iol_input_produces_js_output_representing_state(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State declared in the .iol <script> facet is represented in JS.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js


def test_iol_input_produces_js_output_representing_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # Handlers declared on .iol markup are represented as JS event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_mapping_covers_structure_style_state_and_handlers_from_same_iol_input(
    tmp_path: Path,
) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER_IOL, encoding="utf-8")

    # One .iol input maps to HTML, CSS, and JS outputs.
    run(iolite_cmd("compile", str(src)))
    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"

    assert html_path.exists()
    assert css_path.exists()
    assert js_path.exists()

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    # Structure -> HTML
    assert "<h1>Counter</h1>" in html
    # Style -> CSS
    assert "padding: .5rem 1rem" in css
    # State -> JS
    assert "let count = state(0)" in js
    # Handlers -> JS
    assert 'addEventListener("click", () => count++)' in js

    # The same mapping is exposed as the JSON transpile surface for one source.
    result = run(iolite_cmd(str(src)))
    out = json.loads(result.stdout)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
