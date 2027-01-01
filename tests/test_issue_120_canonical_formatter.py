"""Acceptance tests for issue #120: Implement canonical formatter with a single output shape.

Goal:
  Provide a canonical formatter for iolite so code is formatted by one program
  into one consistent, standardized shape.

Acceptance criteria:
- A single canonical formatter program is available for formatting iolite source files.
- The formatter produces one consistent output shape for the same input (no
  alternative style modes or configurations).
- Running the formatter repeatedly on already-formatted code produces no changes
  (idempotent).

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


def run_fmt(source: str, *, name: str = "sample.iol", tmp_path: Path) -> subprocess.CompletedProcess[str]:
    src = tmp_path / name
    src.write_text(source, encoding="utf-8")
    return subprocess.run(
        iolite_cmd("fmt", str(src)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def fmt_ok(source: str, *, name: str = "sample.iol", tmp_path: Path) -> str:
    result = run_fmt(source, name=name, tmp_path=tmp_path)
    assert result.returncode == 0, (
        f"formatter should succeed for valid input\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert result.stderr == ""
    return result.stdout


# A representative .iol source in a deliberately non-canonical shape.
NON_CANONICAL = """import   {  a,   b  as  c  }   from   "./util.iol"
props   title,   count   =   0

<div    class="card"   id="main"  >
  <h1>{  title  }
  <p>Count: {count}
#if    show
  <p>yes
#else
  <p>no
#for    item,    idx    in    items
  <li   key={item.id}   >{item.text}

<style>
.card { padding: 1rem; }
</style>

<script>
let count = state(0)
</script>
"""

# The single canonical shape for the same program.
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

<style>
.card { padding: 1rem; }
</style>

<script>
let count = state(0)
</script>
"""


def test_single_canonical_formatter_program_is_available(tmp_path: Path) -> None:
    # A single canonical formatter program is available for formatting iolite source files.
    formatted = fmt_ok(CANONICAL, name="canonical.iol", tmp_path=tmp_path)
    assert formatted == CANONICAL


def test_formatter_produces_one_consistent_output_shape(tmp_path: Path) -> None:
    # The formatter produces one consistent output shape for the same input
    # (no alternative style modes or configurations).
    outputs = [fmt_ok(NON_CANONICAL, name=f"run-{i}.iol", tmp_path=tmp_path) for i in range(3)]
    assert outputs[0] == CANONICAL
    assert outputs[0] == outputs[1] == outputs[2]

    # A differently-spaced but semantically equivalent source collapses to the same shape.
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

<style>
.card { padding: 1rem; }
</style>

<script>
let count = state(0)
</script>
"""
    assert fmt_ok(variant, name="variant.iol", tmp_path=tmp_path) == CANONICAL

    # No alternate formatting modes/config flags are exposed: only `fmt <file>`.
    helpish = subprocess.run(
        iolite_cmd("fmt"),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert helpish.returncode != 0
    assert "usage" in (helpish.stdout + helpish.stderr).lower()


def test_formatter_is_idempotent_on_already_formatted_code(tmp_path: Path) -> None:
    # Running the formatter repeatedly on already-formatted code produces no changes.
    once = fmt_ok(NON_CANONICAL, name="once.iol", tmp_path=tmp_path)
    twice = fmt_ok(once, name="twice.iol", tmp_path=tmp_path)
    thrice = fmt_ok(twice, name="thrice.iol", tmp_path=tmp_path)
    assert once == CANONICAL
    assert twice == once
    assert thrice == once


def test_real_example_files_format_idempotently(tmp_path: Path) -> None:
    # Real repo .iol files are stable under the canonical formatter.
    for rel in [
        "examples/counter/counter.iol",
        "examples/todo/todo.iol",
        "examples/form/form.iol",
    ]:
        source = (REPO_ROOT / rel).read_text(encoding="utf-8")
        once = fmt_ok(source, name=Path(rel).name, tmp_path=tmp_path)
        twice = fmt_ok(once, name=f"again-{Path(rel).name}", tmp_path=tmp_path)
        assert once == twice
