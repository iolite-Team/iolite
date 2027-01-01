"""Acceptance tests for issue #93: Compile .iol files into HTML, CSS, and JS.

Goal:
  Implement compilation of .iol source files into HTML, CSS, and JavaScript
  outputs that cover structure, style, state, and handlers.

Acceptance criteria:
- A .iol source file can be compiled to produce HTML, CSS, and JavaScript outputs.
- The generated HTML output represents the structure defined in the .iol source.
- The generated CSS output represents the style defined in the .iol source.
- The generated JavaScript output represents the state and handlers defined in the .iol source.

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


def test_compile_iol_file_produces_html_css_and_js_outputs(tmp_path: Path) -> None:
    src = tmp_path / "app.iol"
    src.write_text(
        """props title = "Counter"

<h1>{title}
<p>Count: {count}
<button onclick={() => count++}>+1

<style>
  button { padding: .5rem 1rem; }
</style>

<script>
  let count = state(0)
</script>
""",
        encoding="utf-8",
    )

    # File-output compilation: produces separate HTML, CSS, and JS files.
    run(iolite_cmd("compile", str(src)))

    html_path = tmp_path / "app.html"
    css_path = tmp_path / "app.css"
    js_path = tmp_path / "app.js"

    assert html_path.is_file(), "compilation should produce an HTML output file"
    assert css_path.is_file(), "compilation should produce a CSS output file"
    assert js_path.is_file(), "compilation should produce a JavaScript output file"

    # The same source can also be compiled to the three outputs via JSON.
    out = compile_to_json(src)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html_path.read_text(encoding="utf-8")
    assert out["css"] == css_path.read_text(encoding="utf-8")
    assert out["js"] == js_path.read_text(encoding="utf-8")


def test_html_output_represents_structure_defined_in_source(tmp_path: Path) -> None:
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
    # Structure from the .iol markup is represented in HTML.
    assert '<section class="card">' in html
    assert "<h2>Profile</h2>" in html
    assert "<p>Hello, world</p>" in html
    assert "</section>" in html
    # No style/script facets means no CSS/JS output.
    assert out["css"] == ""
    assert out["js"] == ""


def test_css_output_represents_style_defined_in_source(tmp_path: Path) -> None:
    src = tmp_path / "styles.iol"
    src.write_text(
        """<div class="box">styled

<style>
  .box {
    color: teal;
    padding: 1rem;
  }
</style>
""",
        encoding="utf-8",
    )

    out = compile_to_json(src)

    css = out["css"]
    # Style defined in the .iol source is represented in CSS output.
    assert ".box {" in css
    assert "color: teal;" in css
    assert "padding: 1rem;" in css
    # Structure is still compiled alongside style.
    assert '<div class="box">styled</div>' in out["html"]


def test_js_output_represents_state_and_handlers_defined_in_source(tmp_path: Path) -> None:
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

    out = compile_to_json(src)

    html = out["html"]
    css = out["css"]
    js = out["js"]

    # HTML represents structure.
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handlers belong in JS, not as inline HTML attributes.
    assert "onclick=" not in html

    # CSS represents style.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # JS represents state defined in the .iol source.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js

    # JS represents handlers defined in the .iol source.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js
