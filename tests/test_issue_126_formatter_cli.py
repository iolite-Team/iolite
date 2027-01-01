"""Acceptance tests for issue #126: Add formatter CLI and diff mode.

Goal:
  Connect the canonical formatter to `iolite fmt` and expose check/diff
  behaviour: `fmt` formats in place, `--check` reports drift without
  rewriting, and CI can consume a machine-readable result (exit codes).

Acceptance criteria:
- `iolite fmt <file.iol>` rewrites the file with the canonical source.
- `iolite fmt --check <file.iol>` exits 0 when already formatted and exits
  1 (printing a diff) when drift is detected, without rewriting the file.
- `iolite fmt --diff <file.iol>` prints a unified diff of the changes.
- Exit codes are machine-readable: 0 = success/clean, 1 = drift or error,
  2 = usage error.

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


NON_CANONICAL = """props   title,   count   =   0

<div    class="card" id="main">
  <h1>{  title  }
"""

CANONICAL = """props title, count = 0

<div class="card" id="main">
  <h1>{title}
"""


def test_formats_in_place(tmp_path: Path) -> None:
    # `iolite fmt <file.iol>` rewrites the file with the canonical source.
    path = write_temp("in-place.iol", NON_CANONICAL, tmp_path)
    result = run(["fmt", str(path)])
    assert result.returncode == 0, (
        f"formatter should succeed\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.stdout == CANONICAL, f"stdout:\n{result.stdout}"
    assert path.read_text(encoding="utf-8") == CANONICAL, "file should be rewritten in place"


def test_formats_in_place_is_idempotent(tmp_path: Path) -> None:
    # Formatting an already-formatted file leaves it byte-for-byte unchanged.
    path = write_temp("idempotent.iol", CANONICAL, tmp_path)
    first = run(["fmt", str(path)]).stdout
    second = run(["fmt", str(path)]).stdout
    assert first == CANONICAL
    assert second == first
    assert path.read_text(encoding="utf-8") == CANONICAL


def test_check_clean_exits_zero(tmp_path: Path) -> None:
    # `--check` on an already-formatted file exits 0 and rewrites nothing.
    path = write_temp("clean.iol", CANONICAL, tmp_path)
    before = path.read_text(encoding="utf-8")
    result = run(["fmt", "--check", str(path)])
    assert result.returncode == 0, (
        f"`fmt --check` should exit 0 on clean input\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.stdout == ""
    assert result.stderr == ""
    assert path.read_text(encoding="utf-8") == before, "--check must not rewrite"


def test_check_reports_drift_and_exits_nonzero(tmp_path: Path) -> None:
    # `--check` on a non-canonical file exits 1 and prints a diff without rewriting.
    path = write_temp("drift.iol", NON_CANONICAL, tmp_path)
    before = path.read_text(encoding="utf-8")
    result = run(["fmt", "--check", str(path)])
    assert result.returncode == 1, (
        f"`fmt --check` should exit 1 on drift, got {result.returncode}\nstdout:\n{result.stdout}"
    )
    assert path.read_text(encoding="utf-8") == before, "--check must not rewrite"
    combined = result.stdout + result.stderr
    assert "-" in combined and "+" in combined, "stderr/stdout should contain a diff, got:\n{combined}"
    assert "props title, count = 0" in combined, "diff should show the canonical replacement"


def test_diff_prints_unified_diff_and_exits_zero(tmp_path: Path) -> None:
    # `--diff` prints a unified diff of the changes and exits 0.
    path = write_temp("diff.iol", NON_CANONICAL, tmp_path)
    result = run(["fmt", "--diff", str(path)])
    assert result.returncode == 0, (
        f"`fmt --diff` should exit 0, got {result.returncode}\nstderr:\n{result.stderr}"
    )
    assert result.stderr == ""
    assert result.stdout.startswith("--- a/"), f"unexpected diff output:\n{result.stdout}"
    assert "+++ b/" in result.stdout
    assert "@@ " in result.stdout
    assert "-props   title,   count   =   0" in result.stdout
    assert "+props title, count = 0" in result.stdout
    # The file must not be rewritten by `--diff`.
    assert path.read_text(encoding="utf-8") == NON_CANONICAL


def test_diff_clean_is_empty(tmp_path: Path) -> None:
    # `--diff` on an already-formatted file prints nothing and exits 0.
    path = write_temp("clean-diff.iol", CANONICAL, tmp_path)
    result = run(["fmt", "--diff", str(path)])
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""


def test_fmt_without_file_prints_usage_and_exits_2() -> None:
    result = run(["fmt"])
    assert result.returncode == 2
    combined = (result.stdout + result.stderr).lower()
    assert "usage" in combined
    assert "fmt" in combined


def test_check_missing_file_exits_nonzero() -> None:
    result = run(["fmt", "--check", "no-such-file-126.iol"])
    assert result.returncode == 1
    assert "cannot read" in result.stderr or "error" in result.stderr


def test_check_exit_codes_are_machine_readable(tmp_path: Path) -> None:
    # CI can consume the result purely through the exit code.
    clean = write_temp("clean.iol", CANONICAL, tmp_path)
    drift = write_temp("drift.iol", NON_CANONICAL, tmp_path)

    clean_result = run(["fmt", "--check", str(clean)])
    drift_result = run(["fmt", "--check", str(drift)])

    assert clean_result.returncode == 0
    assert drift_result.returncode == 1
