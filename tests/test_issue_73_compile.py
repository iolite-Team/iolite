"""Acceptance tests for issue #73: Compile .iol files into HTML, CSS, and JS outputs.

Acceptance criteria:
- Compiling a .iol source produces HTML output that represents the structure defined in the source.
- Compiling a .iol source produces CSS output that represents the style defined in the source.
- Compiling a .iol source produces JavaScript output that represents state and handlers defined in the source.
- A single .iol compilation run emits the corresponding HTML, CSS, and JS artifacts.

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


def test_compile_iol_produces_html_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure from markup: rendered elements/text, prop interpolation resolved.
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Event handlers belong in JS, not as HTML attributes.
    assert "onclick=" not in html


def test_compile_iol_produces_css_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compile_iol_produces_js_representing_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State from the <script> facet.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # Handlers from markup event attributes.
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_single_compilation_run_emits_html_css_js_artifacts(tmp_path: Path) -> None:
    """A single .iol compilation run emits the corresponding HTML, CSS, and JS artifacts."""
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    # One compile invocation on the single source.
    result = run(iolite_cmd("compile", str(src)))
    assert result.returncode == 0

    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"

    # All three artifacts are emitted by that single run.
    assert html_path.exists()
    assert css_path.exists()
    assert js_path.exists()

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    # Each artifact corresponds to the same source.
    assert "<h1>Counter</h1>" in html
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css
    assert "let count = state(0)" in js
    assert 'addEventListener("click"' in js

    # The default transpile command also emits the full HTML/CSS/JS trio for a single input.
    out = json.loads(run(iolite_cmd(str(src))).stdout)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
