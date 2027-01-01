"""Acceptance tests for issue #309: stable, machine-readable diagnostics for `iolite check`.

Goal:
  `iolite check --format json <file.iol>` emits a single JSON document on stdout
  with a stable shape: `ok`, `diagnostics` (each with `code`, `message`,
  `severity`, `span` carrying line/column/byte), and a `summary` of
  errors/warnings. Exit codes are machine-readable: 0 = ok, 1 = diagnostics,
  2 = usage error, 1 = IO/read error.

Acceptance criteria:
- `iolite check --format json <file.iol>` emits structured diagnostics.
- Human-readable default output is unchanged.
- Exit codes are documented and tested (ok vs diagnostics vs usage/IO error).
- JSON shape pinned for at least one lexer diagnostic and one parser diagnostic.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"


def iolite_cmd(*args: str) -> list[str]:
    # Prefer the built binary when present; fall back to cargo run for local runs.
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        iolite_cmd(*args),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def write_temp(name: str, contents: str, tmp_path: Path) -> Path:
    path = tmp_path / name
    path.write_text(contents, encoding="utf-8")
    return path


def parse_json(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.returncode in (0, 1), (
        f"unexpected exit code {result.returncode}\nstderr:\n{result.stderr}"
    )
    return json.loads(result.stdout)


# ---------------------------------------------------------------------------
# ok path
# ---------------------------------------------------------------------------


def test_check_json_valid_exits_zero_and_reports_ok(tmp_path: Path) -> None:
    path = write_temp("valid.iol", "<p>Hello\n<style>\na{}\n</style>\n", tmp_path)
    result = run(["check", "--format", "json", str(path)])
    assert result.returncode == 0, (
        f"expected exit 0 for valid input\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    report = parse_json(result)
    assert report["ok"] is True
    assert report["diagnostics"] == []
    assert report["summary"] == {"errors": 0, "warnings": 0}


# ---------------------------------------------------------------------------
# parser diagnostic (empty module)
# ---------------------------------------------------------------------------


def test_check_json_parser_diagnostic_pins_shape(tmp_path: Path) -> None:
    # Empty source is a parser error (W1 / empty module).
    path = write_temp("empty.iol", "", tmp_path)
    result = run(["check", "--format", "json", str(path)])
    assert result.returncode == 1, (
        f"expected exit 1 for invalid input\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    report = parse_json(result)
    assert report["ok"] is False
    assert report["summary"] == {"errors": 1, "warnings": 0}
    diags = report["diagnostics"]
    assert len(diags) >= 1
    d = diags[0]
    assert d["code"] == "parser.empty-module", d
    assert d["severity"] == "error"
    assert "empty module" in d["message"]
    span = d["span"]
    assert span["start"]["line"] == 1
    assert isinstance(span["start"]["column"], int)
    assert isinstance(span["start"]["offset"], int)
    assert isinstance(span["end"]["line"], int)
    assert isinstance(span["end"]["column"], int)
    assert isinstance(span["end"]["offset"], int)


# ---------------------------------------------------------------------------
# lexer diagnostic (unterminated string)
# ---------------------------------------------------------------------------


def test_check_json_lexer_diagnostic_pins_shape(tmp_path: Path) -> None:
    path = write_temp(
        "str.iol", 'props title = "unterminated\n', tmp_path
    )
    result = run(["check", "--format", "json", str(path)])
    assert result.returncode == 1, (
        f"expected exit 1 for invalid input\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    report = parse_json(result)
    assert report["ok"] is False
    assert report["summary"]["errors"] >= 1
    codes = {d["code"] for d in report["diagnostics"]}
    assert "lexer.unterminated-string" in codes, codes
    lexer_diag = next(d for d in report["diagnostics"] if d["code"] == "lexer.unterminated-string")
    assert lexer_diag["severity"] == "error"
    assert "unterminated string" in lexer_diag["message"]
    span = lexer_diag["span"]
    assert span["start"]["line"] == 1
    assert isinstance(span["start"]["column"], int)
    assert isinstance(span["start"]["offset"], int)


# ---------------------------------------------------------------------------
# exit codes
# ---------------------------------------------------------------------------


def test_check_json_missing_file_exits_one(tmp_path: Path) -> None:
    result = run(["check", "--format", "json", "no-such-file-309.iol"])
    assert result.returncode == 1, (
        f"expected exit 1 for missing file, got {result.returncode}\nstderr:\n{result.stderr}"
    )
    assert "cannot read" in result.stderr or "error" in result.stderr


def test_check_json_without_file_exits_two() -> None:
    result = run(["check", "--format", "json"])
    assert result.returncode == 2, (
        f"expected exit 2 for missing file argument, got {result.returncode}"
    )
    assert "usage" in result.stderr


def test_check_json_bad_format_exits_two() -> None:
    result = run(["check", "--format", "yaml", "/tmp/opencode/nonexistent-309.iol"])
    assert result.returncode == 2, (
        f"expected exit 2 for bad --format value, got {result.returncode}"
    )


# ---------------------------------------------------------------------------
# human-readable default output unchanged in spirit
# ---------------------------------------------------------------------------


def test_check_default_human_readable_unchanged(tmp_path: Path) -> None:
    path = write_temp("empty.iol", "", tmp_path)
    result = run(["check", str(path)])
    assert result.returncode == 1
    stderr = result.stderr
    assert "error" in stderr
    assert ":1:" in stderr
    assert str(path) in stderr


def test_check_valid_default_exits_zero(tmp_path: Path) -> None:
    path = write_temp("valid.iol", "<p>Hello\n", tmp_path)
    result = run(["check", str(path)])
    assert result.returncode == 0
