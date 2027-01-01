"""Acceptance tests for issue #318: `iolite build` emits stable machine-readable
errors on failure.

Build failures (parse/IO) report file + span + message on stderr using the same
contract as `iolite check` (`<file>:<line>:<col>: <level>: <message>`), and use
stable exit codes: 0 success, 1 diagnostics/IO error, 2 usage error. Successful
build output (`{html, css, js}` files written next to the source) is unchanged.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"

LOCATED_ERROR_RE = re.compile(r":\d+:\d+: error: ")


def iolite_cmd(*args: str) -> list[str]:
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


def write_source(tmp_path: Path, name: str = "app.iol", contents: str = "") -> Path:
    path = tmp_path / name
    path.write_text(contents, encoding="utf-8")
    return path


def artifacts_exist(tmp_path: Path, stem: str) -> bool:
    return all(
        (tmp_path / f"{stem}.{ext}").exists() for ext in ("html", "css", "js")
    )


def test_build_parse_failure_exits_one_with_located_diagnostic(
    tmp_path: Path,
) -> None:
    # An empty module is a parse error.
    source = write_source(tmp_path, "app.iol", "")

    result = run(["build", str(source)])

    assert result.returncode == 1, f"rc={result.returncode}"
    # Same structured contract as `iolite check`: <file>:<line>:<col>: error: <message>
    assert re.search(
        re.escape(str(source)) + LOCATED_ERROR_RE.pattern,
        result.stderr,
    ), (
        "stderr should contain a located file:line:col error diagnostic, got:\n"
        f"{result.stderr}"
    )
    assert "empty module" in result.stderr, f"stderr: {result.stderr}"
    # No artifact set may be left behind for a failed build.
    assert not artifacts_exist(tmp_path, "app"), "no artifact for failed build"


def test_build_missing_file_exits_one(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-issue318.iol"
    result = run(["build", str(missing)])

    assert result.returncode == 1, f"rc={result.returncode}"
    assert (
        "cannot read" in result.stderr or "error" in result.stderr.lower()
    ), f"stderr should report the read error, got:\n{result.stderr}"


def test_build_without_file_argument_exits_two() -> None:
    result = run(["build"])
    assert result.returncode == 2, f"rc={result.returncode}"
    assert "usage:" in result.stderr, (
        f"stderr should show usage, got:\n{result.stderr}"
    )


def test_build_diagnostics_match_check(tmp_path: Path) -> None:
    # `iolite build` must align with the `iolite check` diagnostics contract.
    source = write_source(tmp_path, "app.iol", "")

    build_err = run(["build", str(source)]).stderr
    check_err = run(["check", str(source)]).stderr

    build_lines = [line for line in build_err.splitlines() if ": error: " in line]
    check_lines = [line for line in check_err.splitlines() if ": error: " in line]
    assert build_lines == check_lines, (
        "build and check should emit the same located diagnostics:\n"
        f"build stderr:\n{build_err}\ncheck stderr:\n{check_err}"
    )


def test_build_success_exits_zero_and_writes_artifacts(tmp_path: Path) -> None:
    source = write_source(
        tmp_path,
        "app.iol",
        "props title = \"Counter\"\n<h1>{title}\n<style>\nbutton { padding: .5rem; }\n</style>\n<script>\nlet count = state(0)\n</script>\n",
    )

    result = run(["build", str(source)])
    assert result.returncode == 0, (
        f"rc={result.returncode}\nstderr:\n{result.stderr}\nstdout:\n{result.stdout}"
    )
    assert artifacts_exist(tmp_path, "app")
