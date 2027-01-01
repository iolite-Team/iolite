"""Acceptance tests for issue #97: Compile .iol files to HTML, CSS, and JS.

Goal:
  Enable .iol files to be compiled into web output consisting of HTML, CSS,
  and JavaScript. The compilation should map .iol structure, style, state,
  and handlers to the corresponding web technologies.

Acceptance criteria:
- Compiling a .iol file produces HTML output representing structure.
- Compiling a .iol file produces CSS output representing style.
- Compiling a .iol file produces JavaScript output representing state.
- Compiling a .iol file produces JavaScript output representing handlers.
- The generated HTML, CSS, and JavaScript outputs are produced together as
  the compilation result for a .iol source.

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


def test_compiling_iol_file_produces_html_output_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "page.iol"
    src.write_text(
        """props title = "Welcome"

<section class="hero">
  <h1>{title}
  <p>Build with iolite
""",
        encoding="utf-8",
    )

    out = compile_to_json(src)

    html = out["html"]
    # Structure from .iol markup is represented as HTML.
    assert '<section class="hero">' in html
    assert "<h1>Welcome</h1>" in html
    assert "<p>Build with iolite</p>" in html
    assert "</section>" in html


def test_compiling_iol_file_produces_css_output_representing_style(tmp_path: Path) -> None:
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

    out = compile_to_json(src)

    css = out["css"]
    # Style from the .iol <style> facet is represented as CSS.
    assert ".card {" in css
    assert "padding: 1rem;" in css
    assert "border-radius: 8px;" in css
    # Structure is compiled alongside style.
    assert '<div class="card">Hello</div>' in out["html"]


def test_compiling_iol_file_produces_js_output_representing_state(tmp_path: Path) -> None:
    src = tmp_path / "stateful.iol"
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
    # State defined in the .iol <script> facet is represented in JS.
    assert "let count = state(0)" in js
    assert "<p>" in out["html"]


def test_compiling_iol_file_produces_js_output_representing_handlers(tmp_path: Path) -> None:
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

    html = out["html"]
    js = out["js"]

    # Structure is present in HTML.
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handlers are not emitted as inline HTML attributes.
    assert "onclick=" not in html

    # Handlers defined in .iol markup are represented in JS bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js
    # State is also present in the same JS output.
    assert "let count = state(0)" in js


def test_compilation_produces_html_css_js_together_as_result(tmp_path: Path) -> None:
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

    # The JSON compilation result contains all three outputs together.
    out = compile_to_json(src)
    assert set(out.keys()) == {"html", "css", "js"}

    # HTML = structure
    assert "<h1>Counter</h1>" in out["html"]
    assert "<p>" in out["html"]
    assert "<button>+1</button>" in out["html"]
    assert "onclick=" not in out["html"]

    # CSS = style
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in out["css"]

    # JS = state + handlers
    assert "let count = state(0)" in out["js"]
    assert "effect(() => { document.title = `${title}: ${count}` })" in out["js"]
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in out["js"]
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in out["js"]

    # The `compile` command produces the same three outputs together as files.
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
