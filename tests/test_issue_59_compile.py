"""Acceptance tests for issue #59: Compile .iol files to HTML, CSS, and JS.

Covers:
- compiling a .iol file produces an HTML output representing structure
- compiling a .iol file produces a CSS output representing style
- compiling a .iol file produces a JavaScript output representing state and handlers
- a sample .iol input can be compiled end-to-end to produce all three outputs (HTML, CSS, and JS)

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


def test_compile_command_writes_html_css_js_files(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html_path = tmp_path / "counter.html"
    css_path = tmp_path / "counter.css"
    js_path = tmp_path / "counter.js"

    assert html_path.exists(), "compile should produce an .html output file"
    assert css_path.exists(), "compile should produce a .css output file"
    assert js_path.exists(), "compile should produce a .js output file"

    html = html_path.read_text(encoding="utf-8")
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    # structure
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    assert "onclick=" not in html

    # style
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # state and handlers
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_compile_sample_end_to_end_produces_all_three_outputs(tmp_path: Path) -> None:
    # Use the repository sample .iol as the end-to-end input.
    sample_src = REPO_ROOT / "examples" / "counter" / "counter.iol"
    assert sample_src.exists(), "expected sample examples/counter/counter.iol to exist"

    src = tmp_path / "counter.iol"
    src.write_text(sample_src.read_text(encoding="utf-8"), encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    outputs = {
        "html": (tmp_path / "counter.html").read_text(encoding="utf-8"),
        "css": (tmp_path / "counter.css").read_text(encoding="utf-8"),
        "js": (tmp_path / "counter.js").read_text(encoding="utf-8"),
    }

    # all three outputs produced
    assert outputs["html"].strip(), "HTML output should not be empty"
    assert outputs["css"].strip(), "CSS output should not be empty"
    assert outputs["js"].strip(), "JS output should not be empty"

    # represent structure / style / state+handlers
    assert "<h1>Counter</h1>" in outputs["html"]
    assert "<button" in outputs["html"]
    assert "padding" in outputs["css"]
    assert "state(0)" in outputs["js"]
    assert "addEventListener" in outputs["js"]


def test_default_cli_transpile_outputs_json_with_html_css_js(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    res = run(iolite_cmd(str(src)))
    out = json.loads(res.stdout)

    assert set(out.keys()) == {"html", "css", "js"}
    assert "<h1>Counter</h1>" in out["html"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in out["css"]
    assert "let count = state(0)" in out["js"]
    assert 'addEventListener("click"' in out["js"]


def test_compile_missing_file_exits_nonzero() -> None:
    res = subprocess.run(
        iolite_cmd("compile", "no-such-issue59.iol"),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "cannot read" in res.stderr or "error" in res.stderr


def test_compile_without_file_argument_prints_usage() -> None:
    res = subprocess.run(
        iolite_cmd("compile"),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 2
    assert "usage:" in res.stderr
