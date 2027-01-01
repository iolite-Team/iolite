"""Acceptance tests for issue #116: Compile .iol files to HTML, CSS, and JavaScript.

Goal:
  Define and implement compilation of `.iol` source files into HTML, CSS, and
  JavaScript, with each output covering its designated concern: structure,
  style, state, and handlers.

Acceptance criteria:
- .iol structure definitions produce corresponding HTML output.
- .iol style definitions produce corresponding CSS output.
- .iol state definitions produce corresponding JavaScript output for state.
- .iol handler definitions produce corresponding JavaScript output for event handlers.
- A sample .iol file containing structure, style, state, and handlers can be
  compiled into working HTML, CSS, and JS outputs.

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


# A sample .iol file containing structure, style, state, and handlers.
SAMPLE_IOL = """props title = "Counter"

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


def test_structure_definitions_produce_corresponding_html_output(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure from .iol markup becomes HTML elements.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handler wiring belongs in JS, not inline in the structural HTML.
    assert "onclick=" not in html


def test_style_definitions_produce_corresponding_css_output(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    # Style definitions from the <style> facet become CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_state_definitions_produce_corresponding_javascript_output_for_state(
    tmp_path: Path,
) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State definition from the <script> facet is emitted as JavaScript.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js


def test_handler_definitions_produce_corresponding_javascript_output_for_event_handlers(
    tmp_path: Path,
) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # Handler definitions from markup attributes become JS event bindings.
    assert (
        'document.querySelectorAll("button")[0].addEventListener("click", () => count++);'
        in js
    )
    assert (
        'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);'
        in js
    )


def test_sample_iol_compiles_into_working_html_css_and_js_outputs(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    # One compilation of the sample .iol source produces all three outputs.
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

    # Working HTML output: represents the defined structure.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html

    # Working CSS output: represents the defined style.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # Working JS output: represents defined state and handlers.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    assert 'addEventListener("click", () => count++)' in js
    assert 'addEventListener("click", () => count = 0)' in js

    # The same single-source compilation is exposed by the JSON transpile surface.
    result = run(iolite_cmd(str(src)))
    out = json.loads(result.stdout)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
