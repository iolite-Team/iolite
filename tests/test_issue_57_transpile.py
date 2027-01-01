"""Acceptance tests for issue #57: Generate HTML, CSS, and JS outputs from .iol files.

Covers:
- a .iol source produces HTML output for structure
- a .iol source produces CSS output for style
- a .iol source produces JS output for state and handlers
- the generated HTML, CSS, and JS outputs are produced from the same .iol source

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"


def run_transpile(source: str) -> dict:
    p = REPO_ROOT / ".tmp-issue57.iol"
    p.write_text(source, encoding="utf-8")
    try:
        cmd = [str(BIN), str(p)] if BIN.exists() else ["cargo", "run", "-q", "--", str(p)]
        res = subprocess.run(
            cmd,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
    finally:
        if p.exists():
            p.unlink()
    return json.loads(res.stdout)


COUNTER = """props title = "Counter"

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


def test_outputs_produced_from_same_source() -> None:
    out = run_transpile(COUNTER)
    assert set(out.keys()) == {"html", "css", "js"}
    assert out["html"]
    assert out["css"]
    assert out["js"]


def test_html_output_contains_structure() -> None:
    out = run_transpile(COUNTER)
    html = out["html"]
    # structure from markup
    assert "<h1>Counter</h1>" in html
    assert "<p>" in html
    assert "Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # event handlers are not emitted as HTML attributes; they belong in JS
    assert "onclick=" not in html


def test_css_output_contains_style() -> None:
    out = run_transpile(COUNTER)
    css = out["css"]
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css


def test_js_output_contains_state_and_handlers() -> None:
    out = run_transpile(COUNTER)
    js = out["js"]
    # state/effect from script facet
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    # handlers from markup
    assert "addEventListener(\"click\"" in js
    assert "() => count++" in js
    assert "() => count = 0" in js


def test_deterministic_output() -> None:
    out1 = run_transpile(COUNTER)
    out2 = run_transpile(COUNTER)
    assert out1 == out2
