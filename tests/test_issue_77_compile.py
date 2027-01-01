"""Acceptance tests for issue #77: Compile .iol files into HTML, CSS, and JavaScript.

Acceptance criteria:
- A .iol file can be compiled to produce HTML output for structure.
- A .iol file can be compiled to produce CSS output for style.
- A .iol file can be compiled to produce JavaScript output for state.
- A .iol file can be compiled to produce JavaScript output for handlers.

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


SAMPLE = """props title = "Counter"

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


def test_compile_iol_produces_html_output_for_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure from markup.
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handlers are not emitted as HTML attributes.
    assert "onclick=" not in html


def test_compile_iol_produces_css_output_for_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compile_iol_produces_javascript_output_for_state(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State from the <script> facet.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js


def test_compile_iol_produces_javascript_output_for_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # Handlers from markup event attributes.
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_compile_emits_html_css_js_from_same_iol_file(tmp_path: Path) -> None:
    """A single .iol compile produces all three outputs from the same input."""
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    result = run(iolite_cmd("compile", str(src)))
    assert result.returncode == 0

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    assert "<h1>Counter</h1>" in html
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css
    assert "let count = state(0)" in js
    assert 'addEventListener("click"' in js

    # Default (transpile) command also emits the HTML/CSS/JS trio for the same input.
    out = json.loads(run(iolite_cmd(str(src))).stdout)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
