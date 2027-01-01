"""Acceptance tests for issue #82: Compile .iol to HTML, CSS, and JS for structure, style, state, handlers.

Acceptance criteria:
- A `.iol` input with structure definitions produces HTML output representing that structure.
- A `.iol` input with style definitions produces CSS output representing that style.
- A `.iol` input with state definitions produces JavaScript output implementing that state.
- A `.iol` input with handler definitions produces JavaScript output implementing those handlers.
- Processing a `.iol` file that includes structure, style, state, and handlers yields HTML, CSS, and JS outputs.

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


def test_structure_definitions_produce_html_output(tmp_path: Path) -> None:
    src = tmp_path / "structure.iol"
    src.write_text(
        """<section>
  <h1>Hello
  <p>World
""",
        encoding="utf-8",
    )

    out = transpile_file(src)

    html = out["html"]
    assert "<section>" in html
    assert "<h1>Hello</h1>" in html
    assert "<p>World</p>" in html
    assert "</section>" in html
    # Only structure was defined; style/js outputs are empty.
    assert out["css"] == ""
    assert out["js"] == ""


def test_style_definitions_produce_css_output(tmp_path: Path) -> None:
    src = tmp_path / "style.iol"
    src.write_text(
        """<style>
  .card { padding: 1rem; color: navy; }
</style>
""",
        encoding="utf-8",
    )

    out = transpile_file(src)

    assert out["html"] == ""
    assert ".card { padding: 1rem; color: navy; }" in out["css"]
    assert out["js"] == ""


def test_state_definitions_produce_javascript_output(tmp_path: Path) -> None:
    src = tmp_path / "state.iol"
    src.write_text(
        """<p>Count: {count}

<script>
  let count = state(0)
</script>
""",
        encoding="utf-8",
    )

    out = transpile_file(src)

    # State definition from the script facet is present in JS output.
    assert "let count = state(0)" in out["js"]
    # The structure that displays state is rendered as HTML.
    assert "<p>" in out["html"]
    assert "Count:" in out["html"]


def test_handler_definitions_produce_javascript_output(tmp_path: Path) -> None:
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

    out = transpile_file(src)

    js = out["js"]
    # Handler definitions become JS behavior (event bindings), not HTML attributes.
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js
    assert "onclick=" not in out["html"]
    # Bindings target the rendered button elements.
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js


def test_processing_iol_file_with_structure_style_state_and_handlers_yields_html_css_js(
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

    # Processing the .iol file via the compile command yields three outputs.
    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    # Structure -> HTML
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    assert "onclick=" not in html

    # Style -> CSS
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # State -> JS
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js

    # Handlers -> JS
    assert 'document.querySelectorAll("button")[0].addEventListener("click", () => count++);' in js
    assert 'document.querySelectorAll("button")[1].addEventListener("click", () => count = 0);' in js

    # The same file also transpiles to the same trio (single-source consistency).
    out = transpile_file(src)
    assert out["html"] == html
    assert out["css"] == css
    assert out["js"] == js
