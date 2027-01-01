"""Acceptance tests for issue #118: Implement canonical formatter with one consistent output shape.

Goal:
  Provide a canonical formatter for iolite so that each program is formatted
  into one consistent shape.

Acceptance criteria:
- A single canonical formatter is available for iolite programs.
- Running the formatter on the same valid program input produces identical output every time.
- Running the formatter on already canonically formatted code produces no changes.
- The formatter outputs one canonical shape for a given program, with no alternate formatting modes.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"


def iolite_cmd(*args: str) -> list[str]:
    # Prefer the built binary when present; fall back to cargo run for local runs.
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
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert result.stderr == ""
    return result.stdout


# A small but representative valid program (imports/props/markup/style/script)
# written in a non-canonical shape (extra spaces, odd spacing around braces).
NON_CANONICAL = """import   {  a,   b  as  c  }   from   "./util.iol"
props   title,   count   =   0

<div    class="card"    id="main"   >
  <h1>{  title  }
  <p>Count: {count}
#if    show
  <p>yes
#else
  <p>no
#for    item,    idx    in    items
  <li   key={item.id}   >{item.text}
#html    rawHtml

<style>
.card { padding: 1rem; }
</style>

<script>
let count = state(0)
</script>
"""

CANONICAL = """import { a, b as c } from "./util.iol"
props title, count = 0

<div class="card" id="main">
  <h1>{title}
  <p>Count: {count}
#if show
  <p>yes
#else
  <p>no
#for item, idx in items
  <li key={item.id}>{item.text}
#html rawHtml

<style>
.card { padding: 1rem; }
</style>

<script>
let count = state(0)
</script>
"""


def test_canonical_formatter_is_available_via_cli(tmp_path: Path) -> None:
    # A single canonical formatter is available for iolite programs.
    formatted = run_fmt(CANONICAL, name="canonical.iol", tmp_path=tmp_path)
    assert formatted == CANONICAL


def test_formatter_is_deterministic_same_input_identical_output(tmp_path: Path) -> None:
    # Running the formatter on the same valid program input produces identical output every time.
    first = run_fmt(NON_CANONICAL, name="a.iol", tmp_path=tmp_path)
    second = run_fmt(NON_CANONICAL, name="b.iol", tmp_path=tmp_path)
    assert first == second
    assert first == CANONICAL


def test_formatter_is_idempotent_on_already_canonical_code(tmp_path: Path) -> None:
    # Running the formatter on already canonically formatted code produces no changes.
    once = run_fmt(CANONICAL, name="once.iol", tmp_path=tmp_path)
    twice = run_fmt(once, name="twice.iol", tmp_path=tmp_path)
    assert once == CANONICAL
    assert twice == once


def test_formatter_outputs_one_canonical_shape_no_modes(tmp_path: Path) -> None:
    # The formatter outputs one canonical shape for a given program, with no
    # alternate formatting modes. A differently-spaced but semantically
    # equivalent source formats to the same canonical shape.
    variant = """import {a,b as c} from "./util.iol"
props title,count=0

<div class="card" id="main">
  <h1>{ title }
  <p>Count: {count}
#if show
  <p>yes
#else
  <p>no
#for item,idx in items
  <li key={item.id}>{ item.text }
#html rawHtml

<style>
.card { padding: 1rem; }
</style>

<script>
let count = state(0)
</script>
"""
    assert run_fmt(NON_CANONICAL, name="v1.iol", tmp_path=tmp_path) == CANONICAL
    assert run_fmt(variant, name="v2.iol", tmp_path=tmp_path) == CANONICAL
    # Running with no alternate mode flags: only `fmt <file>` is supported.
    result = subprocess.run(
        iolite_cmd("fmt"),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    combined = (result.stdout + result.stderr).lower()
    assert "usage" in combined
    assert "fmt" in combined


def test_formatter_formats_real_example_canonically(tmp_path: Path) -> None:
    # Real repo examples format to a stable canonical shape (idempotent).
    for rel in [
        "examples/counter/counter.iol",
        "examples/todo/todo.iol",
        "examples/form/form.iol",
    ]:
        source = (REPO_ROOT / rel).read_text(encoding="utf-8")
        once = run_fmt(source, name=Path(rel).name, tmp_path=tmp_path)
        twice = run_fmt(once, name=f"again-{Path(rel).name}", tmp_path=tmp_path)
        assert once == twice
