"""Acceptance tests for issue #61: Compile .iol files into HTML, CSS, and JS.

Acceptance criteria:
- Compiling a .iol file produces HTML output representing the defined structure.
- Compiling a .iol file produces CSS output representing the defined styles.
- Compiling a .iol file produces JavaScript output representing the defined state and handlers.
- Running compilation on a sample .iol file produces all three outputs (HTML, CSS, and JS).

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


def test_compile_iol_file_produces_html_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # Structure: heading and buttons with text content, no handler attributes leaked.
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    assert "onclick=" not in html


def test_compile_iol_file_produces_css_representing_styles(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compile_iol_file_produces_js_representing_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # Handlers
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_compiling_sample_iol_file_produces_all_three_outputs(tmp_path: Path) -> None:
    # Use the repository's sample .iol file as the end-to-end input.
    sample_src = REPO_ROOT / "examples" / "counter" / "counter.iol"
    assert sample_src.exists(), "expected sample examples/counter/counter.iol to exist"

    src = tmp_path / "counter.iol"
    src.write_text(sample_src.read_text(encoding="utf-8"), encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"

    assert html_path.exists(), "compile should produce an .html output"
    assert css_path.exists(), "compile should produce a .css output"
    assert js_path.exists(), "compile should produce a .js output"

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    # All three non-empty and representing their facets.
    assert html.strip(), "HTML output should not be empty"
    assert css.strip(), "CSS output should not be empty"
    assert js.strip(), "JS output should not be empty"

    # Structure
    assert "<h1>Counter</h1>" in html
    assert "<button" in html
    # Styles
    assert "padding" in css
    # State and handlers
    assert "state(0)" in js
    assert "addEventListener" in js


def test_default_transpile_emits_json_with_all_three_facets(tmp_path: Path) -> None:
    # The default `iolite <file.iol>` command also compiles/transpiles to all three.
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    res = run(iolite_cmd(str(src)))
    out = json.loads(res.stdout)

    assert set(out.keys()) == {"html", "css", "js"}
    assert "<h1>Counter</h1>" in out["html"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in out["css"]
    assert "let count = state(0)" in out["js"]
    assert 'addEventListener("click"' in out["js"]
