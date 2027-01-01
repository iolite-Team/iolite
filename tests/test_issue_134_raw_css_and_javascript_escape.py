"""Acceptance tests for issue #134: Add raw CSS and JavaScript escape support.

Covers the issue acceptance criteria:
- The parser accepts a raw CSS escape block in a `.iol` source without errors.
- The parser accepts a raw JS escape block in a `.iol` source without errors.
- Transpilation emits the contents of each raw escape block unchanged into the
  corresponding CSS or JS output.
- The `#css`/`#js` directive markers do not leak into the outputs.
- Existing `<style>`/`<script>` facet content is still emitted alongside.
- Transpilation is deterministic: same source, same output bytes.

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


def test_parser_accepts_raw_css_escape_block() -> None:
    source = """#css
  .raw { color: red; }
  /* comment with <tag> & {braces} */
"""
    res = parse_source(source, "issue134-parse-css.iol")
    assert res.returncode == 0, f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def test_parser_accepts_raw_js_escape_block() -> None:
    source = """#js
  const msg = "<script> & {ok}";
  console.log(msg);
"""
    res = parse_source(source, "issue134-parse-js.iol")
    assert res.returncode == 0, f"expected parse success, got {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def test_transpilation_emits_raw_css_block_verbatim_in_css() -> None:
    source = """#css
  .raw { color: red; }
  /* comment with <tag> & {braces} */
"""
    out = transpile_source(source, "issue134-css.iol")
    css = out["css"]
    # Raw CSS block content must appear verbatim (not escaped or reinterpreted).
    assert ".raw { color: red; }" in css
    assert "/* comment with <tag> & {braces} */" in css
    # The raw block directive itself must not leak into the CSS output.
    assert "#css" not in css


def test_transpilation_emits_raw_js_block_verbatim_in_js() -> None:
    source = """#js
  const msg = "<script> & {ok}";
  console.log(msg);
"""
    out = transpile_source(source, "issue134-js.iol")
    js = out["js"]
    # Raw JS block content must appear verbatim.
    assert 'const msg = "<script> & {ok}";' in js
    assert "console.log(msg);" in js
    # The raw block directive itself must not leak into the JS output.
    assert "#js" not in js


def test_raw_css_and_js_contents_are_not_altered() -> None:
    # Content that would be changed by escaping, entity encoding, or
    # interpolation/templating if the transpiler reinterpreted it.
    source = """#css
  .x::before { content: "<>&"; }
#js
  const s = "{not} <>&";
"""
    out = transpile_source(source, "issue134-verbatim.iol")
    assert '.x::before { content: "<>&"; }' in out["css"]
    assert 'const s = "{not} <>&";' in out["js"]
    assert "&amp;" not in out["css"]
    assert "&lt;" not in out["css"]


def test_raw_css_and_js_alongside_style_and_script_facets() -> None:
    source = """#css
  .raw { color: red; }
#js
  const msg = "raw";
<style>
  h1 { color: blue; }
</style>
<script>
  let x = 1
</script>
"""
    out = transpile_source(source, "issue134-facets.iol")
    # Existing style/script facet content is still emitted.
    assert "h1 { color: blue; }" in out["css"]
    assert "let x = 1" in out["js"]
    # Raw block content is emitted verbatim into the matching output.
    assert ".raw { color: red; }" in out["css"]
    assert 'const msg = "raw";' in out["js"]
    # No leakage of the raw block directives.
    assert "#css" not in out["css"]
    assert "#js" not in out["js"]


def test_transpilation_is_deterministic() -> None:
    source = """#css
  .raw { color: red; }
#js
  const msg = "<script> & {ok}";
"""
    out1 = transpile_source(source, "issue134-det1.iol")
    out2 = transpile_source(source, "issue134-det2.iol")
    assert out1 == out2
    assert ".raw { color: red; }" in out1["css"]
    assert 'const msg = "<script> & {ok}";' in out1["js"]
