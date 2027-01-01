"""Acceptance tests for issue #65: Implement .iol compilation to HTML, CSS, and JS.

Covers the roadmap acceptance criteria:
- Compiling a .iol file produces HTML output representing structure.
- Compiling a .iol file produces CSS output representing style.
- Compiling a .iol file produces JavaScript output representing state and handlers.
- A single .iol input can be transformed into the corresponding HTML, CSS, and JS outputs.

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


def test_single_iol_input_transforms_to_html_css_js(tmp_path: Path) -> None:
    """A single .iol input can be transformed into corresponding HTML, CSS, JS outputs."""
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    # compile command writes all three outputs from the one source
    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # all three produced from the same single input
    assert html.strip(), "HTML output must be produced"
    assert css.strip(), "CSS output must be produced"
    assert js.strip(), "JS output must be produced"


def test_compiling_produces_html_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")
    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    # structure: heading, paragraph, buttons
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # event handlers belong in JS, not HTML attributes
    assert "onclick=" not in html


def test_compiling_produces_css_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")
    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compiling_produces_js_representing_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")
    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # state
    assert "let count = state(0)" in js
    # effect/logic from script facet
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # handlers from markup
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_transpile_cli_returns_all_three_outputs_for_single_input(tmp_path: Path) -> None:
    """Default CLI mode transforms a single .iol input into HTML/CSS/JS JSON."""
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    res = run(iolite_cmd(str(src)))
    out = json.loads(res.stdout)

    assert set(out.keys()) == {"html", "css", "js"}
    assert "<h1>Counter</h1>" in out["html"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in out["css"]
    assert "let count = state(0)" in out["js"]
    assert 'addEventListener("click"' in out["js"]


def test_compile_real_example_end_to_end(tmp_path: Path) -> None:
    """Compile the shipped counter example as a real single-input end-to-end case."""
    sample_src = REPO_ROOT / "examples" / "counter" / "counter.iol"
    assert sample_src.exists()

    src = tmp_path / "counter.iol"
    src.write_text(sample_src.read_text(encoding="utf-8"), encoding="utf-8")
    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    assert "<h1>Counter</h1>" in html
    assert "<button" in html
    assert "padding" in css
    assert "state(0)" in js
    assert "addEventListener" in js
