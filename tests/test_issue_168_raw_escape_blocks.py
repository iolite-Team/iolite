"""Acceptance tests for issue #168: Add raw HTML/CSS/JS escape blocks to the transpiler.

Covers:
- raw HTML escape block contents are emitted verbatim into generated HTML output
- raw CSS escape block contents are emitted verbatim into generated CSS output
- raw JS escape block contents are emitted verbatim into generated JS output
- transpiler does not alter, escape, or reinterpret contents inside raw escape blocks
- transpilation of programs without raw escape blocks remains unchanged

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


def transpile_source(source: str, name: str = "issue168.iol") -> dict[str, str]:
    p = REPO_ROOT / f".tmp-{name}"
    p.write_text(source, encoding="utf-8")
    try:
        res = run(iolite_cmd(str(p)))
    finally:
        if p.exists():
            p.unlink()
    return json.loads(res.stdout)


# A single source that includes raw HTML/CSS/JS escape blocks.
# Block contents include characters that would be escaped/altered if reinterpreted
# (&amp;, <, >, quotes, braces-like text in strings) to prove verbatim passthrough.
SOURCE_WITH_RAW_BLOCKS = """props title = "Demo"

<h1>{title}
#html
  <div class="raw"><span>1 &amp; 2</span></div>
  <!-- html comment: {not interpolation} -->
<p>after

#css
  .raw { color: red; }
  /* css comment with <tag> & {braces} */

#js
  const msg = "<script> & {ok}";
  console.log(msg);

<style>
  h1 { color: blue; }
</style>

<script>
  let x = 1
</script>
"""


def test_raw_html_escape_block_emitted_verbatim_in_html() -> None:
    out = transpile_source(SOURCE_WITH_RAW_BLOCKS, "issue168-html.iol")
    html = out["html"]
    # Raw HTML block content must appear verbatim (not escaped/reinterpreted).
    assert '<div class="raw"><span>1 &amp; 2</span></div>' in html
    assert "<!-- html comment: {not interpolation} -->" in html
    # It is placed in the HTML output alongside normal markup.
    assert "<h1>Demo</h1>" in html
    assert "<p>after</p>" in html
    # The raw content must not be HTML-escaped by the transpiler.
    assert "&amp;amp;" not in html
    # The raw block directive itself must not leak into output.
    assert "#html" not in html


def test_raw_css_escape_block_emitted_verbatim_in_css() -> None:
    out = transpile_source(SOURCE_WITH_RAW_BLOCKS, "issue168-css.iol")
    css = out["css"]
    # Raw CSS block content must appear verbatim.
    assert ".raw { color: red; }" in css
    assert "/* css comment with <tag> & {braces} */" in css
    # Existing style facet content is still emitted.
    assert "h1 { color: blue; }" in css
    # The raw block directive itself must not leak into output.
    assert "#css" not in css


def test_raw_js_escape_block_emitted_verbatim_in_js() -> None:
    out = transpile_source(SOURCE_WITH_RAW_BLOCKS, "issue168-js.iol")
    js = out["js"]
    # Raw JS block content must appear verbatim.
    assert 'const msg = "<script> & {ok}";' in js
    assert "console.log(msg);" in js
    # Existing script facet content is still emitted.
    assert "let x = 1" in js
    # The raw block directive itself must not leak into output.
    assert "#js" not in js


def test_raw_escape_blocks_do_not_alter_contents() -> None:
    # Use content that would be changed by escaping, entity encoding, or
    # interpolation/templating if the transpiler reinterpreted it.
    source = """#html
  <pre data-x="a&amp;b">&lt;ok&gt; {raw} \\n</pre>

#css
  .x::before { content: "<>&"; }

#js
  const s = "{not} <>& \\\\n";
"""
    out = transpile_source(source, "issue168-verbatim.iol")
    assert '<pre data-x="a&amp;b">&lt;ok&gt; {raw} \\n</pre>' in out["html"]
    assert '.x::before { content: "<>&"; }' in out["css"]
    assert "const s = \"{not} <>& \\\\n\";" in out["js"]


def test_programs_without_raw_escape_blocks_unchanged() -> None:
    # Existing counter-style program (no raw escape blocks) must transpile exactly
    # as before: same structure/style/handlers mapping.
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
    out = transpile_source(source, "issue168-unchanged.iol")
    html = out["html"]
    css = out["css"]
    js = out["js"]

    assert "<h1>Counter</h1>" in html
    assert "<p>Count:" in html
    assert "<button>+1</button>" in html
    assert "<button>Reset</button>" in html
    assert "onclick=" not in html

    assert "button { padding: .5rem 1rem; border-radius: .5rem; }" in css

    assert "let count = state(0)" in js
    assert "effect(() => { document.title = `${title}: ${count}` })" in js
    assert 'addEventListener("click"' in js
    assert "() => count++" in js
    assert "() => count = 0" in js
