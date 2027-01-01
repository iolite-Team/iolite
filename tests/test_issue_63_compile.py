"""Acceptance tests for issue #63: Implement .iol compilation to HTML, CSS, and JS.

Acceptance criteria:
- Given a .iol file, the compiler emits HTML output representing the structure.
- Given a .iol file, the compiler emits CSS output representing the style.
- Given a .iol file, the compiler emits JavaScript output representing state and handlers.
- The HTML, CSS, and JavaScript outputs are produced from the same .iol input.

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


def test_given_iol_file_compiler_emits_html_representing_structure(tmp_path: Path) -> None:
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


def test_given_iol_file_compiler_emits_css_representing_style(tmp_path: Path) -> None:
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_given_iol_file_compiler_emits_js_representing_state_and_handlers(tmp_path: Path) -> None:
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


def test_html_css_js_outputs_are_produced_from_the_same_iol_input(tmp_path: Path) -> None:
    # Compile the same .iol source via file-output command and via the default
    # transpile (JSON) command; all three facets must come from that same input.
    src = tmp_path / "counter.iol"
    src.write_text(SAMPLE, encoding="utf-8")

    run(iolite_cmd("compile", str(src)))
    compiled = {
        "html": (tmp_path / "counter.html").read_text(encoding="utf-8"),
        "css": (tmp_path / "counter.css").read_text(encoding="utf-8"),
        "js": (tmp_path / "counter.js").read_text(encoding="utf-8"),
    }

    transpiled = json.loads(run(iolite_cmd(str(src))).stdout)

    assert set(transpiled.keys()) == {"html", "css", "js"}
    # Same source -> same three outputs.
    assert compiled == transpiled
    # And they are the expected facets of this input (not empty / not swapped).
    assert "<h1>Counter</h1>" in compiled["html"]
    assert "padding: .5rem 1rem" in compiled["css"]
    assert "let count = state(0)" in compiled["js"]
    assert 'addEventListener("click"' in compiled["js"]


def test_sample_iol_compiles_to_all_three_outputs(tmp_path: Path) -> None:
    sample_src = REPO_ROOT / "examples" / "counter" / "counter.iol"
    assert sample_src.exists(), "expected sample examples/counter/counter.iol to exist"

    src = tmp_path / "counter.iol"
    src.write_text(sample_src.read_text(encoding="utf-8"), encoding="utf-8")

    run(iolite_cmd("compile", str(src)))

    html = (tmp_path / "counter.html").read_text(encoding="utf-8")
    css = (tmp_path / "counter.css").read_text(encoding="utf-8")
    js = (tmp_path / "counter.js").read_text(encoding="utf-8")

    assert html.strip() and css.strip() and js.strip()
    assert "<h1>Counter</h1>" in html
    assert "padding" in css
    assert "state(0)" in js
    assert "addEventListener" in js
