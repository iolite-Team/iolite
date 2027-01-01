"""Acceptance tests for issue #95: Compile .iol files into HTML, CSS, and JavaScript.

Goal:
  Enable .iol source files to be compiled into HTML, CSS, and JavaScript outputs
  that cover structure, style, state, and handlers.

Acceptance criteria:
- Compiling a .iol source produces HTML output for structure.
- Compiling a .iol source produces CSS output for style.
- Compiling a .iol source produces JavaScript output for state and handlers.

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


def compile_json(src: Path) -> dict[str, str]:
    result = run(iolite_cmd(str(src)))
    return json.loads(result.stdout)


def test_compiling_iol_source_produces_html_output_for_structure(tmp_path: Path) -> None:
    src = tmp_path / "page.iol"
    src.write_text(
        """props title = "Dashboard"

<section class="panel">
  <h1>{title}
  <p>Welcome back
""",
        encoding="utf-8",
    )

    out = compile_json(src)

    html = out["html"]
    assert "<section class=\"panel\">" in html
    assert "<h1>Dashboard</h1>" in html
    assert "<p>Welcome back</p>" in html
    assert "</section>" in html
    # No style/script facets in this source.
    assert out["css"] == ""
    assert out["js"] == ""


def test_compiling_iol_source_produces_css_output_for_style(tmp_path: Path) -> None:
    src = tmp_path / "styled.iol"
    src.write_text(
        """<div class="card">Hello

<style>
  .card {
    padding: 1rem;
    border-radius: 8px;
  }
</style>
""",
        encoding="utf-8",
    )

    out = compile_json(src)

    assert '<div class="card">Hello</div>' in out["html"]
    css = out["css"]
    assert ".card {" in css
    assert "padding: 1rem;" in css
    assert "border-radius: 8px;" in css


def test_compiling_iol_source_produces_js_output_for_state_and_handlers(tmp_path: Path) -> None:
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

    out = compile_json(src)

    # Structure is in HTML.
    assert "<h1>Counter</h1>" in out["html"]
    assert "<button>+1</button>" in out["html"]
    assert "onclick=" not in out["html"]  # handlers are not inline HTML attributes

    # Style is in CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in out["css"]

    # State is in JS.
    js = out["js"]
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js

    # Handlers are in JS as event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_compile_command_writes_html_css_js_files_for_iol_source(tmp_path: Path) -> None:
    src = tmp_path / "app.iol"
    src.write_text(
        """<main>
  <p>Hello

<style>
  main { display: block; }
</style>

<script>
  console.log("ready")
</script>
""",
        encoding="utf-8",
    )

    run(iolite_cmd("compile", str(src)))

    html_path = tmp_path / "app.html"
    css_path = tmp_path / "app.css"
    js_path = tmp_path / "app.js"

    assert html_path.is_file()
    assert css_path.is_file()
    assert js_path.is_file()

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    assert "<main>" in html
    assert "<p>Hello</p>" in html
    assert "main { display: block; }" in css
    assert 'console.log("ready")' in js

    # The file outputs match the JSON compile output for the same source.
    out = compile_json(src)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
