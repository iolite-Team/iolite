"""Acceptance tests for issue #121: document frozen grammar coverage and add
a focused fixture suite for invalid constructs and recovery behavior.

The fixture suite lives in ``tests/fixtures/issue_121``:
- ``invalid/*.iol``: one file per invalid construct (grammar excludes,
  lexical errors, and well-formedness violations);
- ``recovery/recovery.iol``: a program with one invalid construct between
  valid markup, to check that parsing recovers and keeps the valid nodes;
- ``manifest.json``: the located diagnostics each invalid fixture must
  report (line, column, message prefix).

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "issue_121"
INVALID_DIR = FIXTURES / "invalid"
RECOVERY = FIXTURES / "recovery" / "recovery.iol"
COVERAGE_DOC = REPO_ROOT / "docs" / "GRAMMAR_COVERAGE.md"

BIN = REPO_ROOT / "target" / "debug" / "iolite"

DIAG_RE = re.compile(
    r"^(?P<file>.+):(?P<line>\d+):(?P<col>\d+): (?P<level>error|warning): (?P<msg>.*)$"
)


def iolite_cmd(*args: str) -> list[str]:
    # Prefer the built binary when present; fall back to cargo run for local runs.
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def parse_lines(path: Path) -> list[tuple[int, int, str]]:
    """Run `iolite parse <path>` and return (line, column, message) triples."""
    result = subprocess.run(
        iolite_cmd("parse", str(path)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0, (
        f"expected `iolite parse` to fail for invalid fixture {path}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    lines: list[tuple[int, int, str, str]] = []
    for text in (result.stderr + result.stdout).splitlines():
        match = DIAG_RE.match(text)
        assert match is not None, f"diagnostic without a file:line:col location: {text!r}"
        assert match.group("level") == "error", f"expected an error diagnostic: {text!r}"
        lines.append(
            (
                int(match.group("line")),
                int(match.group("col")),
                match.group("msg"),
            )
        )
    assert lines, f"no located diagnostics for {path}"
    return lines


def test_fixture_manifest_lists_every_invalid_fixture() -> None:
    manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    actual = sorted(p.name for p in INVALID_DIR.glob("*.iol"))
    assert sorted(manifest) == actual


def test_invalid_fixtures_report_the_expected_diagnostics() -> None:
    manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in sorted(manifest.items()):
        path = INVALID_DIR / name
        found = parse_lines(path)
        for spec in expected:
            assert any(
                line == spec["line"] and col == spec["column"] and spec["message"] in msg
                for (line, col, msg) in found
            ), (
                f"{name}: no diagnostic at {spec['line']}:{spec['column']} "
                f"with message containing {spec['message']!r}\nfound: {found}"
            )


def test_recovery_fixture_reports_the_invalid_construct() -> None:
    path = RECOVERY
    found = parse_lines(path)
    # The broken line is line 5: `<div x="1"/` never finds its closing `>`.
    assert any(
        line == 5 and col == 1 and "unterminated opening tag" in msg
        for (line, col, msg) in found
    ), f"recovery fixture: expected an unterminated opening tag at 5:1, found {found}"


def test_recovery_fixture_keeps_the_valid_constructs() -> None:
    result = subprocess.run(
        iolite_cmd(str(RECOVERY)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"best-effort transpile should succeed on a recovering source\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    payload = json.loads(result.stdout)
    html = payload["html"]
    # The two valid interpolation lines survive the parse error.
    assert "<p>first 1</p>" in html, html
    assert "<p>after 1</p>" in html, html


def test_frozen_grammar_coverage_doc_exists() -> None:
    assert COVERAGE_DOC.is_file(), f"missing coverage document: {COVERAGE_DOC}"
    text = COVERAGE_DOC.read_text(encoding="utf-8")
    assert "docs/GRAMMAR.md" in text
    for area in ("§1", "§2", "§3", "§4", "§5", "§7", "§8", "§10"):
        assert area in text, f"coverage document should mention {area}"
