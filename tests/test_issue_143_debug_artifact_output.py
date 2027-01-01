"""Acceptance tests for issue #143: v0.5.4 — Add debug artifact output.

Covers:
- debug output is opt-in: `iolite build --debug <file.iol>` additionally
  writes `<stem>.ast.json` (the parsed AST) and `<stem>.map.json` (the
  source-to-output mapping) next to the source,
- normal builds are unchanged (no debug artifacts, identical outputs),
- debug artifacts are deterministic (the same source gives the same bytes),
- the debug mode fails fast on invalid sources (exit 1, no files).

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"

SOURCE = 'props title = "Counter"\n\n<h1>{title}\n\n<style>\nh1 { color: red; }\n</style>\n'

OUTPUT_EXTS = ("html", "css", "js")
DEBUG_EXTS = ("ast.json", "map.json")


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


def build(source: Path, debug: bool = False) -> subprocess.CompletedProcess[str]:
    args = ["build"] + (["--debug"] if debug else []) + [str(source)]
    result = run(args)
    assert result.returncode == 0, (
        f"iolite build failed (rc={result.returncode}):\n"
        f"stderr:\n{result.stderr}\nstdout:\n{result.stdout}"
    )
    return result


def write_source(name: str = "app.iol", contents: str = SOURCE, tmp_path: Path | None = None) -> Path:
    path = (tmp_path or Path(".")) / name
    path.write_text(contents, encoding="utf-8")
    return path


def test_normal_build_writes_no_debug_artifacts(tmp_path: Path) -> None:
    source = write_source(tmp_path=tmp_path)
    build(source)
    for ext in OUTPUT_EXTS:
        assert (tmp_path / f"app.{ext}").is_file(), f"normal build must write app.{ext}"
    for ext in DEBUG_EXTS:
        assert not (tmp_path / f"app.{ext}").exists(), (
            f"debug artifacts must be opt-in: app.{ext} should not exist"
        )


def test_debug_build_writes_ast_and_map_alongside_outputs(tmp_path: Path) -> None:
    source = write_source(tmp_path=tmp_path)
    build(source, debug=True)

    for ext in (*OUTPUT_EXTS, *DEBUG_EXTS):
        assert (tmp_path / f"app.{ext}").is_file(), f"debug build must write app.{ext}"

    ast = json.loads((tmp_path / "app.ast.json").read_text(encoding="utf-8"))
    assert "markup" in ast, f"ast.json should contain the parsed AST: {ast}"
    nodes = ast["markup"]["nodes"]
    assert nodes, "ast.json should contain markup nodes"
    assert nodes[0]["kind"] == "Element", f"ast node kind: {nodes[0]}"

    mapping = json.loads((tmp_path / "app.map.json").read_text(encoding="utf-8"))
    assert mapping["version"] == 1, f"map version: {mapping}"
    assert mapping["source"] == str(source), f"map source: {mapping}"
    assert set(mapping["files"]) == {"html", "css", "js"}, f"map files: {mapping}"
    assert any(
        entry["kind"] == "markup" and entry["target"] == "html"
        for entry in mapping["mappings"]
    ), f"map mappings: {mapping['mappings']}"


def test_debug_build_outputs_match_normal_build(tmp_path: Path) -> None:
    normal_source = write_source("normal.iol", tmp_path=tmp_path)
    debug_source = write_source("debug.iol", tmp_path=tmp_path)

    build(normal_source)
    build(debug_source, debug=True)

    for ext in OUTPUT_EXTS:
        normal = (tmp_path / f"normal.{ext}").read_text(encoding="utf-8")
        debug = (tmp_path / f"debug.{ext}").read_text(encoding="utf-8")
        assert normal == debug, f"{ext} output must be unchanged by the debug mode"


def test_debug_build_is_deterministic(tmp_path: Path) -> None:
    source = write_source(tmp_path=tmp_path)
    build(source, debug=True)

    first = {
        ext: (tmp_path / f"app.{ext}").read_bytes()
        for ext in (*OUTPUT_EXTS, *DEBUG_EXTS)
    }
    build(source, debug=True)

    for ext in (*OUTPUT_EXTS, *DEBUG_EXTS):
        second = (tmp_path / f"app.{ext}").read_bytes()
        assert first[ext] == second, f"{ext} debug artifact must be deterministic"


def test_debug_build_on_invalid_source_exits_1_and_writes_nothing(tmp_path: Path) -> None:
    source = write_source("bad.iol", "", tmp_path=tmp_path)
    result = run(["build", "--debug", str(source)])
    assert result.returncode == 1, f"rc={result.returncode}"
    for ext in (*OUTPUT_EXTS, *DEBUG_EXTS):
        assert not (tmp_path / f"bad.{ext}").exists(), f"no artifact for failed build: bad.{ext}"
