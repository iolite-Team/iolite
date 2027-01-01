"""Acceptance tests for issue #79: Implement .iol output to HTML, CSS, and JS.

Covers the roadmap item:
  ".iol → HTML + CSS + JS for structure, style, state, handlers"

Acceptance criteria:
- A .iol source can define structure and produces corresponding HTML output.
- A .iol source can define style and produces corresponding CSS output.
- A .iol source can define state and produces corresponding JavaScript output for state.
- A .iol source can define handlers and produces corresponding JavaScript output for handler behavior.
- The generated HTML, CSS, and JS outputs work together to reflect the structure, style,
  state, and handlers defined in the .iol source.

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
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def transpile_source(source: str, tmp_path: Path, name: str = "app.iol") -> dict[str, str]:
    src = tmp_path / name
    src.write_text(source, encoding="utf-8")
    result = run(iolite_cmd(str(src)))
    return json.loads(result.stdout)


COUNTER = """props title = "Counter"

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


def test_structure_produces_html_output(tmp_path: Path) -> None:
    out = transpile_source(COUNTER, tmp_path)

    html = out["html"]
    # Markup structure is rendered as HTML elements.
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handler attributes belong to JS, not HTML.
    assert "onclick=" not in html


def test_style_produces_css_output(tmp_path: Path) -> None:
    out = transpile_source(COUNTER, tmp_path)

    css = out["css"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_state_produces_javascript_output(tmp_path: Path) -> None:
    out = transpile_source(COUNTER, tmp_path)

    js = out["js"]
    # State declaration from the <script> facet is preserved in JS output.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js


def test_handlers_produce_javascript_output(tmp_path: Path) -> None:
    out = transpile_source(COUNTER, tmp_path)

    js = out["js"]
    # Markup event handlers become JS behavior bindings.
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_html_css_js_work_together_from_same_source(tmp_path: Path) -> None:
    """All three outputs come from the same .iol source and line up."""
    out = transpile_source(COUNTER, tmp_path)

    html = out["html"]
    css = out["css"]
    js = out["js"]

    # Same source produced all three non-empty outputs.
    assert html.strip()
    assert css.strip()
    assert js.strip()

    # Structure reflected in HTML.
    assert "<h1>Counter</h1>" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html

    # Style reflected in CSS and targets an element present in HTML.
    assert "button {" in css
    assert "<button" in html

    # State reflected in JS and referenced by handler behavior.
    assert "let count = state(0)" in js
    assert "count++" in js
    assert "count = 0" in js

    # Handler bindings target elements that exist in the HTML.
    # The emitted JS binds by tag name + ordinal via querySelectorAll.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js
    # Those ordinals correspond to the two button elements rendered in HTML.
    assert html.count("<button") == 2


def test_compile_command_writes_matching_html_css_js_files(tmp_path: Path) -> None:
    """The compile command writes the same three outputs as files."""
    src = tmp_path / "counter.iol"
    src.write_text(COUNTER, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # Files reflect the same source.
    assert "<h1>Counter</h1>" in html
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css
    assert "let count = state(0)" in js
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js

    # The default transpile command reports the same content.
    out = json.loads(run(iolite_cmd(str(src))).stdout)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
