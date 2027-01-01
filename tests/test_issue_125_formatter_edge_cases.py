"""Acceptance tests for issue #125: handle formatter edge cases.

Goal:
  Cover comments, indentation, nested expressions, strings, props, directives,
  and raw facet boundaries.

Acceptance criteria:
- Edge-case fixtures pass and formatted output remains valid and parse-equivalent:
  the formatter succeeds, is idempotent, and `parse(format(source))` parses cleanly.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"


def iolite_cmd(*args: str) -> list[str]:
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def run_fmt(source: str, *, name: str = "sample.iol", tmp_path: Path) -> str:
    src = tmp_path / name
    src.write_text(source, encoding="utf-8")
    result = subprocess.run(
        iolite_cmd("fmt", str(src)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"formatter should succeed for valid input\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.stderr == ""
    return result.stdout


def run_parse(source: str, *, name: str = "sample.iol", tmp_path: Path) -> None:
    src = tmp_path / name
    src.write_text(source, encoding="utf-8")
    result = subprocess.run(
        iolite_cmd("parse", str(src)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"formatted output should parse cleanly\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def assert_edge_case(source: str, *, name: str = "sample.iol", tmp_path: Path) -> str:
    formatted = run_fmt(source, name=name, tmp_path=tmp_path)
    # Idempotent: formatting again produces the same bytes.
    again = run_fmt(formatted, name=f"again-{name}", tmp_path=tmp_path)
    assert again == formatted, f"formatter not idempotent:\n{formatted}\n{again}"
    # Valid: formatted output parses cleanly.
    run_parse(formatted, name=name, tmp_path=tmp_path)
    return formatted


# Comments: whole-line `//` comments are trivia (dropped); `//` inside text
# is literal and preserved.
COMMENTS = r"""// top of file
import "./x.iol"
// between import and props
props title = "hi"
// between props and markup
<h1>{title}
// literal // in text is kept, not a comment
<p>{title} // not a comment
// between siblings
<p>bye
// before style

<style>
  .a { color: red; }
</style>
// between style and script

<script>
  let x = 1
</script>
"""

# Indentation: deep nesting, dedent to an ancestor level, siblings.
INDENTATION = r"""<div>
  <section>
    <article>
      <p>deep
      <span>deeper
  <p>sibling
<p>top
"""

# Nested expressions: arrow fn, increment, nested brackets/calls, template.
NESTED_EXPRESSIONS = r"""<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset
<div x={a[b[c]] + foo(bar(baz))}>x
<p>{`${a} ${b}`}
<p>{"{"}
"""

# Strings: single-quoted normalized to double-quoted; escapes survive.
# Canonical module order: imports → props → markup (one `props` decl).
STRINGS = r"""import './util.iol'
props name = 'quoted', label = "he said \"hi\""
<input value="x">
<p>{name}
"""

# Props: required mixed with defaults, array/object defaults.
PROPS = r"""props title, count = 0, label = "hi", items = [1, 2], coords = {x: 1, y: 2}
<h1>{title}
<p>{count}
"""

# Directives: #if/#else nested in #for, inline #html.
DIRECTIVES = r"""#for item, idx in items
  #if item.show
    <li key={item.id}>{idx}: {item.text}
  #else
    <li>{item.fallback}
#if ready
  <p>ready
#else
  <p>pending
#html rawHtml
"""

# Raw facet boundaries: verbatim <style>/<script> with interior blank lines.
RAW_FACETS = r"""<p>hi

<style>
  .a { color: red; }

  .b { color: blue; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = count })
</script>
"""

# Raw escape blocks: #html/#css/#js verbatim, re-indented, blanks preserved.
RAW_ESCAPES = r"""#html
  <div>
    <span>x</span>
  </div>
#css
  .a { color: red; }
#js
  console.log(1);
<p>after
"""


def test_comments_edge_case(tmp_path: Path) -> None:
    assert_edge_case(COMMENTS, name="comments.iol", tmp_path=tmp_path)


def test_indentation_edge_case(tmp_path: Path) -> None:
    assert_edge_case(INDENTATION, name="indentation.iol", tmp_path=tmp_path)


def test_nested_expressions_edge_case(tmp_path: Path) -> None:
    assert_edge_case(NESTED_EXPRESSIONS, name="nested-expressions.iol", tmp_path=tmp_path)


def test_strings_edge_case(tmp_path: Path) -> None:
    assert_edge_case(STRINGS, name="strings.iol", tmp_path=tmp_path)


def test_props_edge_case(tmp_path: Path) -> None:
    assert_edge_case(PROPS, name="props.iol", tmp_path=tmp_path)


def test_directives_edge_case(tmp_path: Path) -> None:
    assert_edge_case(DIRECTIVES, name="directives.iol", tmp_path=tmp_path)


def test_raw_facets_edge_case(tmp_path: Path) -> None:
    assert_edge_case(RAW_FACETS, name="raw-facets.iol", tmp_path=tmp_path)


def test_raw_escapes_edge_case(tmp_path: Path) -> None:
    assert_edge_case(RAW_ESCAPES, name="raw-escapes.iol", tmp_path=tmp_path)


def test_crlf_normalized_to_lf(tmp_path: Path) -> None:
    source = "<p>hi\r\n<style>\r\n.a {}\r\n</style>\r\n<script>\r\nlet x = 1\r\n</script>\r\n"
    formatted = assert_edge_case(source, name="crlf.iol", tmp_path=tmp_path)
    assert "\r" not in formatted, "CRLF must be normalized to LF"


def test_no_trailing_newline_gets_one(tmp_path: Path) -> None:
    formatted = assert_edge_case("<p>hi", name="no-newline.iol", tmp_path=tmp_path)
    assert formatted == "<p>hi\n"
