"""Acceptance tests for issue #191: Add support for raw HTML/CSS/JS escape blocks.

Acceptance criteria (from the issue):
- [ ] Raw HTML escape blocks are recognized and produce the expected raw HTML in output.
- [ ] Raw CSS escape blocks are recognized and produce the expected raw CSS in output.
- [ ] Raw JS escape blocks are recognized and produce the expected raw JS in output.
- [ ] Automated tests cover parsing and output behavior for raw HTML, CSS, and JS escape blocks.
- [ ] Existing content without raw escape blocks continues to be processed unchanged.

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


def transpile_source(source: str, name: str) -> dict[str, str]:
    p = REPO_ROOT / f".tmp-{name}"
    p.write_text(source, encoding="utf-8")
    try:
        res = run(iolite_cmd(str(p)))
    finally:
        if p.exists():
            p.unlink()
    return json.loads(res.stdout)


def test_raw_html_escape_block_recognized_and_emits_expected_raw_html() -> None:
    source = """<section>
  <p>Hello
#html
  <div class="raw"><span>1 &amp; 2</span></div>
  <!-- comment: {not interpolation} -->
"""
    # Parsing recognizes the raw HTML escape block.
    res = parse_source(source, "issue191-parse-html.iol")
    assert res.returncode == 0, (
        f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )

    out = transpile_source(source, "issue191-html.iol")
    html = out["html"]

    # Produces the expected raw HTML in output (verbatim, unescaped).
    assert '<div class="raw"><span>1 &amp; 2</span></div>' in html
    assert "<!-- comment: {not interpolation} -->" in html
    assert "&amp;amp;" not in html
    # Directive marker does not leak into output.
    assert "#html" not in html
    # Surrounding markup is still rendered normally.
    assert "<section>" in html
    assert "<p>Hello</p>" in html


def test_raw_css_escape_block_recognized_and_emits_expected_raw_css() -> None:
    source = """<div>Hi
#css
  .raw { color: red; }
  /* comment with <tag> & {braces} */
<style>
  .scoped { color: blue; }
</style>
"""
    res = parse_source(source, "issue191-parse-css.iol")
    assert res.returncode == 0, (
        f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )

    out = transpile_source(source, "issue191-css.iol")
    css = out["css"]

    # Produces the expected raw CSS in output (verbatim).
    assert ".raw { color: red; }" in css
    assert "/* comment with <tag> & {braces} */" in css
    # Existing style facet is preserved.
    assert ".scoped { color: blue; }" in css
    assert "#css" not in css


def test_raw_js_escape_block_recognized_and_emits_expected_raw_js() -> None:
    source = """<div>Hi
#js
  const msg = "<script> & {ok}";
  console.log(msg);
<script>
  let x = 1
</script>
"""
    res = parse_source(source, "issue191-parse-js.iol")
    assert res.returncode == 0, (
        f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )

    out = transpile_source(source, "issue191-js.iol")
    js = out["js"]

    # Produces the expected raw JS in output (verbatim).
    assert 'const msg = "<script> & {ok}";' in js
    assert "console.log(msg);" in js
    # Existing script facet is preserved.
    assert "let x = 1" in js
    assert "#js" not in js


def test_existing_content_without_raw_escape_blocks_unchanged() -> None:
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
    out = transpile_source(source, "issue191-unchanged.iol")
    html = out["html"]
    css = out["css"]
    js = out["js"]

    # Markup structure and prop interpolation unchanged.
    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    assert "onclick=" not in html

    # Style facet emitted unchanged.
    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    # Script and handler bindings emitted unchanged.
    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js

    # No raw-escape leakage.
    assert "#html" not in html
    assert "#css" not in css
    assert "#js" not in js
