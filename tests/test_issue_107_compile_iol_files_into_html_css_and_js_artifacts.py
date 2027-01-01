"""Acceptance tests for issue #107: Compile .iol files into HTML, CSS, and JS artifacts.

Goal:
  Enable compilation of `.iol` source files into web artifacts, producing HTML
  for structure, CSS for style, and JavaScript for state and handlers.

Acceptance criteria:
- A `.iol` source file can be compiled to produce an HTML artifact representing structure.
- A `.iol` source file can be compiled to produce a CSS artifact representing style.
- A `.iol` source file can be compiled to produce a JavaScript artifact representing state and handlers.
- Running compilation on a sample `.iol` input produces the expected HTML, CSS, and JS outputs.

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


SAMPLE_IOL = """props title = "Counter"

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


def test_compile_iol_produces_html_artifact_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handlers belong in JS, not inline in the HTML structure.
    assert "onclick=" not in html


def test_compile_iol_produces_css_artifact_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_compile_iol_produces_js_artifact_representing_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # State from the <script> facet.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # Handlers from markup compiled as JS event bindings.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_sample_iol_compilation_produces_expected_html_css_js_outputs(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE_IOL, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # Expected HTML structure.
    assert html == (
        "<h1>Counter</h1>\n"
        "<p>Count: {count}</p>\n"
        "<button>+1</button>\n"
        "<button>Reset</button>\n"
    )

    # Expected CSS style.
    assert css == "  button { padding: .5rem 1rem; border-radius: .5rem; }\n"

    # Expected JS state + handlers.
    assert js == (
        "  let count = state(0)\n"
        "  effect(() => { document.title = `${title}: ${count}` })\n"
        "\n"
        "// iol event bindings\n"
        'document.querySelectorAll("button")[0].addEventListener("click", () => count++);\n'
        'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);\n'
    )

    # The same source transpiled via JSON mode yields the same artifacts.
    result = run(iolite_cmd(str(src)))
    out = json.loads(result.stdout)
    assert out == {"html": html, "css": css, "js": js}
