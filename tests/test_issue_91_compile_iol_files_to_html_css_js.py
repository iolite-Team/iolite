"""Acceptance tests for issue #91: Compile .iol files to HTML, CSS, and JavaScript.

Goal:
  Enable .iol source files to be compiled into web outputs: HTML for structure,
  CSS for style, and JavaScript for state and handlers.

Acceptance criteria:
- Compiling a .iol file with structure definitions produces HTML output reflecting that structure.
- Compiling a .iol file with style definitions produces CSS output reflecting those styles.
- Compiling a .iol file with state definitions produces JavaScript output implementing that state.
- Compiling a .iol file with handler definitions produces JavaScript output wiring those handlers.
- A single .iol source can be compiled to produce the corresponding HTML, CSS, and JavaScript outputs.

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


def test_structure_definitions_compile_to_html_reflecting_structure(tmp_path: Path) -> None:
    src = tmp_path / "structure.iol"
    src.write_text(
        """<section class="card">
  <h2>Profile
  <p>Hello, world
""",
        encoding="utf-8",
    )

    out = compile_to_json(src)

    html = out["html"]
    assert '<section class="card">' in html
    assert "<h2>Profile</h2>" in html
    assert "<p>Hello, world</p>" in html
    assert "</section>" in html
    # No style/script facets in this source.
    assert out["css"] == ""
    assert out["js"] == ""


def test_style_definitions_compile_to_css_reflecting_styles(tmp_path: Path) -> None:
    src = tmp_path / "styles.iol"
    src.write_text(
        """<div class="box">styled

<style>
  .box { color: teal; padding: 1rem; }
</style>
""",
        encoding="utf-8",
    )

    out = compile_to_json(src)

    css = out["css"]
    assert ".box { color: teal; padding: 1rem; }" in css
    # Structure still compiles alongside style.
    assert '<div class="box">styled</div>' in out["html"]


def test_state_definitions_compile_to_javascript_implementing_state(tmp_path: Path) -> None:
    src = tmp_path / "state.iol"
    src.write_text(
        """<p>Count: {count}

<script>
  let count = state(0)
</script>
""",
        encoding="utf-8",
    )

    out = compile_to_json(src)

    js = out["js"]
    # The state definition from the .iol source is implemented in the JS output.
    assert "let count = state(0)" in js
    # The structure referencing state is compiled to HTML.
    assert "<p>" in out["html"]
    assert "Count:" in out["html"]


def test_handler_definitions_compile_to_javascript_wiring_handlers(tmp_path: Path) -> None:
    src = tmp_path / "handlers.iol"
    src.write_text(
        """<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<script>
  let count = state(0)
</script>
""",
        encoding="utf-8",
    )

    out = compile_to_json(src)

    js = out["js"]
    # Handlers are wired as JavaScript event bindings (not inline HTML attributes).
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js
    assert "onclick=" not in out["html"]
    # State used by handlers is present in the JS output.
    assert "let count = state(0)" in js


def test_single_iol_source_compiles_to_html_css_and_javascript_outputs(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(
        """props title = "Counter"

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
""",
        encoding="utf-8",
    )

    # Compile the single .iol source into corresponding web output files.
    result = run(iolite_cmd("compile", str(src)))
    assert result.returncode == 0

    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"

    assert html_path.is_file(), "compiling .iol should produce an HTML output"
    assert css_path.is_file(), "compiling .iol should produce a CSS output"
    assert js_path.is_file(), "compiling .iol should produce a JavaScript output"

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    # Structure -> HTML
    assert "<h1>Counter</h1>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    assert "onclick=" not in html

    # Style -> CSS
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # State + handlers -> JavaScript
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js

    # The same single source also compiles via the JSON interface to the same outputs.
    out = compile_to_json(src)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
