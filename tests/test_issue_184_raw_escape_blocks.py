"""Acceptance tests for issue #184: Support raw HTML/CSS/JS escape blocks.

Acceptance criteria (from the issue):
- [ ] Raw HTML blocks can be authored and are rendered as unescaped HTML in output.
- [ ] Raw CSS blocks can be authored and are included as unescaped CSS in output.
- [ ] Raw JS blocks can be authored and are included as unescaped JavaScript in output.
- [ ] Existing non-raw content continues to be processed/escaped with no change in behavior.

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


def transpile_source(source: str, name: str) -> dict[str, str]:
    p = REPO_ROOT / f".tmp-{name}"
    p.write_text(source, encoding="utf-8")
    try:
        res = run(iolite_cmd(str(p)))
    finally:
        if p.exists():
            p.unlink()
    return json.loads(res.stdout)


def parse_source(source: str, name: str) -> subprocess.CompletedProcess[str]:
    p = REPO_ROOT / f".tmp-{name}"
    p.write_text(source, encoding="utf-8")
    try:
        return subprocess.run(
            iolite_cmd("parse", str(p)),
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
    finally:
        if p.exists():
            p.unlink()


def test_raw_html_block_authored_and_rendered_unescaped() -> None:
    source = """<section>
  <p>Hello
#html
  <div class="raw"><span>1 &amp; 2</span></div>
  <!-- comment: {not interpolation} -->
"""
    # The parser accepts the raw HTML escape block.
    res = parse_source(source, "issue184-parse-html.iol")
    assert res.returncode == 0, (
        f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )

    out = transpile_source(source, "issue184-html.iol")
    html = out["html"]

    # Rendered as unescaped HTML in output (verbatim).
    assert '<div class="raw"><span>1 &amp; 2</span></div>' in html
    assert "<!-- comment: {not interpolation} -->" in html
    # No double-escaping / reinterpretation.
    assert "&amp;amp;" not in html
    # Directive marker does not leak.
    assert "#html" not in html
    # Normal markup still renders.
    assert "<section>" in html
    assert "<p>Hello</p>" in html


def test_raw_css_block_authored_and_included_unescaped() -> None:
    source = """<div>Hi
#css
  .raw { color: red; }
  /* comment with <tag> & {braces} */
<style>
  .scoped { color: blue; }
</style>
"""
    res = parse_source(source, "issue184-parse-css.iol")
    assert res.returncode == 0, (
        f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )

    out = transpile_source(source, "issue184-css.iol")
    css = out["css"]

    # Included as unescaped CSS in output (verbatim).
    assert ".raw { color: red; }" in css
    assert "/* comment with <tag> & {braces} */" in css
    # Existing style facet still emitted.
    assert ".scoped { color: blue; }" in css
    # Directive marker does not leak.
    assert "#css" not in css


def test_raw_js_block_authored_and_included_unescaped() -> None:
    source = """<div>Hi
#js
  const msg = "<script> & {ok}";
  console.log(msg);
<script>
  let x = 1
</script>
"""
    res = parse_source(source, "issue184-parse-js.iol")
    assert res.returncode == 0, (
        f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )

    out = transpile_source(source, "issue184-js.iol")
    js = out["js"]

    # Included as unescaped JavaScript in output (verbatim).
    assert 'const msg = "<script> & {ok}";' in js
    assert "console.log(msg);" in js
    # Existing script facet still emitted.
    assert "let x = 1" in js
    # Directive marker does not leak.
    assert "#js" not in js


def test_existing_non_raw_content_unchanged() -> None:
    # A program with no raw escape blocks must be processed/escaped exactly as before.
    source = """props title = "Counter"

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
    out = transpile_source(source, "issue184-unchanged.iol")
    html = out["html"]
    css = out["css"]
    js = out["js"]

    # Structure emitted as HTML, prop interpolation resolved/escaped as before.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    # Handlers remain bound in JS, not emitted as HTML attributes.
    assert "onclick=" not in html

    # Style facet emitted as CSS.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # Script/state/handlers emitted as JS.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js

    # No raw-escape leakage in a non-raw program.
    assert "#html" not in html
    assert "#css" not in css
    assert "#js" not in js
