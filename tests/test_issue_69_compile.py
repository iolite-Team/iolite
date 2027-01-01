"""Acceptance tests for issue #69: Compile .iol files to HTML, CSS, and JS.

Covers the roadmap acceptance criteria:
- A .iol file compiles to HTML output representing structure.
- A .iol file compiles to CSS output representing style.
- A .iol file compiles to JavaScript output representing state and handlers.
- Given the same .iol source, the compiler produces the corresponding HTML, CSS, and JS outputs.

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


def test_iol_file_compiles_to_html_representing_structure(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # event handlers belong in JS, not as HTML attributes
    assert "onclick=" not in html


def test_iol_file_compiles_to_css_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_iol_file_compiles_to_js_representing_state_and_handlers(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    js = (tmp_path / "counter.js").read_text(encoding="utf-8")
    # state
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # handlers
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_same_iol_source_produces_corresponding_html_css_js_outputs(tmp_path: Path) -> None:
    """Given the same .iol source, the compiler produces the corresponding HTML, CSS, and JS outputs."""
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    # File-output compilation from the same source
    run(iolite_cmd("compile", str(src)))
    compiled = {
        "html": (tmp_path / "counter.html").read_text(encoding="utf-8"),
        "css": (tmp_path / "counter.css").read_text(encoding="utf-8"),
        "js": (tmp_path / "counter.js").read_text(encoding="utf-8"),
    }

    # Default transpile (JSON) from the same source
    transpiled = json.loads(run(iolite_cmd(str(src))).stdout)

    assert set(transpiled.keys()) == {"html", "css", "js"}
    # Same source -> same corresponding outputs.
    assert compiled == transpiled

    # Outputs correspond to this source's structure/style/state+handlers.
    assert "<h1>Counter</h1>" in compiled["html"]
    assert "<p>" in compiled["html"]
    assert "Count:" in compiled["html"]
    assert "<button>+1</button>" in compiled["html"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in compiled["css"]
    assert "let count = state(0)" in compiled["js"]
    assert 'addEventListener("click"' in compiled["js"]
    assert "() => count++" in compiled["js"]
