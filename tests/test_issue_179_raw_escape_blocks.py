"""Acceptance tests for issue #179: Add raw HTML/CSS/JS escape blocks.

Covers the issue acceptance criteria:
- The parser accepts a raw HTML escape block in a `.iol` source without errors.
- The parser accepts a raw CSS escape block in a `.iol` source without errors.
- The parser accepts a raw JS escape block in a `.iol` source without errors.
- Transpilation emits the contents of each raw escape block unchanged into the
  corresponding HTML, CSS, or JS output.
- Automated tests cover parsing and transpilation for each raw escape block kind
  (HTML, CSS, JS).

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


def test_parser_accepts_raw_html_escape_block() -> None:
    source = """<section>
  <p>Hello
#html
  <div class="raw"><span>1 &amp; 2</span></div>
  <!-- comment: {not interpolation} -->
"""
    res = parse_source(source, "issue179-parse-html.iol")
    assert res.returncode == 0, f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def test_parser_accepts_raw_css_escape_block() -> None:
    source = """<div>Hi
#css
  .raw { color: red; }
  /* comment with <tag> & {braces} */
"""
    res = parse_source(source, "issue179-parse-css.iol")
    assert res.returncode == 0, f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def test_parser_accepts_raw_js_escape_block() -> None:
    source = """<div>Hi
#js
  const msg = "<script> & {ok}";
  console.log(msg);
"""
    res = parse_source(source, "issue179-parse-js.iol")
    assert res.returncode == 0, f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def test_transpilation_emits_raw_html_block_unchanged() -> None:
    source = """<section>
  <p>Hello
#html
  <div class="raw"><span>1 &amp; 2</span></div>
  <!-- comment: {not interpolation} -->
"""
    out = transpile_source(source, "issue179-html.iol")
    html = out["html"]
    # Contents emitted unchanged (verbatim) into HTML output.
    assert '<div class="raw"><span>1 &amp; 2</span></div>' in html
    assert "<!-- comment: {not interpolation} -->" in html
    # No escaping/reinterpretation of the raw block content.
    assert "&amp;amp;" not in html
    # Directive marker must not leak.
    assert "#html" not in html
    # Surrounding markup still renders.
    assert "<section>" in html
    assert "<p>Hello</p>" in html


def test_transpilation_emits_raw_css_block_unchanged() -> None:
    source = """<div>Hi
#css
  .raw { color: red; }
  /* comment with <tag> & {braces} */
<style>
  .scoped { color: blue; }
</style>
"""
    out = transpile_source(source, "issue179-css.iol")
    css = out["css"]
    # Raw CSS block emitted verbatim into CSS output.
    assert ".raw { color: red; }" in css
    assert "/* comment with <tag> & {braces} */" in css
    # Existing style facet still emitted.
    assert ".scoped { color: blue; }" in css
    assert "#css" not in css


def test_transpilation_emits_raw_js_block_unchanged() -> None:
    source = """<div>Hi
#js
  const msg = "<script> & {ok}";
  console.log(msg);
<script>
  let x = 1
</script>
"""
    out = transpile_source(source, "issue179-js.iol")
    js = out["js"]
    # Raw JS block emitted verbatim into JS output.
    assert 'const msg = "<script> & {ok}";' in js
    assert "console.log(msg);" in js
    # Existing script facet still emitted.
    assert "let x = 1" in js
    assert "#js" not in js


def test_all_three_raw_escape_blocks_together() -> None:
    source = """<div>Hi
#html
  <pre data-x="a&amp;b">&lt;ok&gt; {raw}</pre>
#css
  .x::before { content: "<>&"; }
#js
  const s = "{not} <>&";
"""
    res = parse_source(source, "issue179-all-parse.iol")
    assert res.returncode == 0, f"expected parse success, got {res.returncode}\nstderr:\n{res.stderr}"

    out = transpile_source(source, "issue179-all.iol")
    assert '<pre data-x="a&amp;b">&lt;ok&gt; {raw}</pre>' in out["html"]
    assert '.x::before { content: "<>&"; }' in out["css"]
    assert "const s = \"{not} <>&\";" in out["js"]
