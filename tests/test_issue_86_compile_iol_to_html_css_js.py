"""Acceptance tests for issue #86: Compile .iol files into HTML, CSS, and JS outputs.

Goal:
  Enable .iol source files to produce HTML, CSS, and JavaScript outputs,
  covering structure, style, state, and handlers as specified by the .iol format.

Acceptance criteria:
- Compiling a .iol file produces HTML output representing structure.
- Compiling a .iol file produces CSS output representing style.
- Compiling a .iol file produces JavaScript output representing state and handlers.
- The compilation output includes the generated HTML, CSS, and JavaScript artifacts
  for the processed .iol source.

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


def transpile_file(src: Path) -> dict[str, str]:
    """Compile/transpile via the CLI JSON output (single-command view of all outputs)."""
    result = run(iolite_cmd(str(src)))
    return json.loads(result.stdout)


def test_compiling_iol_produces_html_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "structure.iol"
    src.write_text(
        """<main>
  <h1>Hello iolite
  <p>Structure becomes HTML
""",
        encoding="utf-8",
    )

    out = transpile_file(src)

    html = out["html"]
    assert "<main>" in html
    assert "<h1>Hello iolite</h1>" in html
    assert "<p>Structure becomes HTML</p>" in html
    assert "</main>" in html


def test_compiling_iol_produces_css_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "style.iol"
    src.write_text(
        """<style>
  main { margin: 0 auto; max-width: 40rem; }
  h1 { color: rebeccapurple; }
</style>
""",
        encoding="utf-8",
    )

    out = transpile_file(src)

    css = out["css"]
    assert "main { margin: 0 auto; max-width: 40rem; }" in css
    assert "h1 { color: rebeccapurple; }" in css


def test_compiling_iol_produces_js_representing_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "behavior.iol"
    src.write_text(
        """<p>Count: {count}
<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<script>
  let count = state(0)
</script>
""",
        encoding="utf-8",
    )

    out = transpile_file(src)

    js = out["js"]
    # State is represented in the generated JavaScript (script facet).
    assert "let count = state(0)" in js
    # Handlers are represented as JavaScript behavior (event bindings).
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js
    # Handler wiring belongs in JS, not leaked into HTML attributes.
    assert "onclick=" not in out["html"]


def test_compilation_output_includes_html_css_js_artifacts_for_processed_file(
    tmp_path: Path,
) -> None:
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

    # Process the .iol file via the compile command: it must produce artifacts.
    result = run(iolite_cmd("compile", str(src)))
    assert result.returncode == 0

    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"

    # The compilation output includes the generated HTML, CSS, and JS artifacts.
    assert html_path.is_file(), "expected generated HTML artifact"
    assert css_path.is_file(), "expected generated CSS artifact"
    assert js_path.is_file(), "expected generated JS artifact"

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    # Structure -> HTML
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html

    # Style -> CSS
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # State -> JS
    assert "let count = state(0)" in js

    # Handlers -> JS
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js

    # Artifacts correspond to the processed .iol source (same as transpile output).
    out = transpile_file(src)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
