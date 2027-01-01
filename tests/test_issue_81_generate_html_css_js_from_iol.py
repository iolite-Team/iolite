"""Acceptance tests for issue #81: Generate HTML, CSS, and JS from .iol files.

Acceptance criteria:
- Processing a `.iol` file generates HTML output representing structure.
- Processing a `.iol` file generates CSS output representing style.
- Processing a `.iol` file generates JavaScript output representing state and handlers.
- The generated HTML, CSS, and JavaScript outputs are produced from the same `.iol` source input.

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


def transpile_file(src: Path) -> dict[str, str]:
    result = run(iolite_cmd(str(src)))
    return json.loads(result.stdout)


def write_source(tmp_path: Path, name: str = "counter.iol") -> Path:
    src = tmp_path / name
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
    return src


def test_processing_iol_file_generates_html_representing_structure(tmp_path: Path) -> None:
    src = write_source(tmp_path)

    out = transpile_file(src)

    html = out["html"]
    # Structure from the .iol markup is represented as HTML.
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handler wiring is JS, not inline HTML attributes.
    assert "onclick=" not in html


def test_processing_iol_file_generates_css_representing_style(tmp_path: Path) -> None:
    src = write_source(tmp_path)

    out = transpile_file(src)

    css = out["css"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_processing_iol_file_generates_js_representing_state_and_handlers(tmp_path: Path) -> None:
    src = write_source(tmp_path)

    out = transpile_file(src)

    js = out["js"]
    # State from the .iol script facet is represented in JS.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # Handlers from markup events are represented as JS behavior.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_html_css_js_are_produced_from_the_same_iol_source_input(tmp_path: Path) -> None:
    src = write_source(tmp_path, name="same-source.iol")

    # Compile the single .iol source into three output files.
    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "same-source.html").read_text(encoding="utf-8")
    css = (tmp_path / "same-source.css").read_text(encoding="utf-8")
    js = (tmp_path / "same-source.js").read_text(encoding="utf-8")

    # All three outputs exist and came from that one source.
    assert html.strip()
    assert css.strip()
    assert js.strip()

    # Structure -> HTML
    assert "<h1>Counter</h1>" in html
    assert "<button>+1</button>" in html

    # Style -> CSS (targets an element present in HTML)
    assert "button {" in css
    assert "<button" in html

    # State + handlers -> JS (references state rendered in structure)
    assert "let count = state(0)" in js
    assert "count++" in js
    assert 'addEventListener("click"' in js

    # The single-source transpile command reports the same content.
    out = transpile_file(src)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
