"""Acceptance tests for issue #310: publish fetch-and-list §9 benchmark with token counts.

Goal:
  Complete the docs/design.md §9 benchmark set (counter, todo, form exist):
  add a fetch-and-list program in Iolite plus an equivalent hand-written
  HTML/CSS/JS comparison, and publish measured token counts.

Acceptance criteria:
- The fetch `.iol` example compiles/builds with `iolite build`.
- Equivalent hand-written HTML/CSS/JS is present under examples/fetch/.
- examples/TOKENS.md documents the fetch pair and its measured counts, and
  the counts are reproducible (examples/count_tokens.py --check).
- Readme/benchmark docs link the fetch example and state the comparison
  honestly (goal measured, not claimed beyond evidence).
- No behavior regressions; tests pass.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"
EXAMPLES = REPO_ROOT / "examples"
FETCH = EXAMPLES / "fetch"
TOKENS = EXAMPLES / "TOKENS.md"


def iolite_cmd(*args: str) -> list[str]:
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def run(cmd: list[str], *, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def test_fetch_source_exists_and_is_the_benchmark_source() -> None:
    src = FETCH / "fetch.iol"
    assert src.is_file(), "missing examples/fetch/fetch.iol"
    text = src.read_text(encoding="utf-8")
    # Fetch-and-list benchmark markers (props, loop, remote fetch, state,
    # effect, style and script facets).
    assert "props " in text
    assert "<ul" in text
    assert "#for" in text
    assert "fetch(" in text
    effect_lines = [line for line in text.splitlines() if "effect(" in line]
    assert effect_lines, "expected a top-level effect(...) in fetch.iol"
    assert "state(" in text
    assert "<style>" in text
    assert "<script>" in text


def test_fetch_compiles_with_iolite_build(tmp_path: Path) -> None:
    # Build in a temp copy so the test is self-contained and does not depend on
    # committed generated artifacts being writable.
    work = tmp_path / "fetch"
    work.mkdir()
    shutil.copy(FETCH / "fetch.iol", work / "fetch.iol")

    result = run(iolite_cmd("build", str(work / "fetch.iol")))
    assert result.returncode == 0, (
        f"iolite build failed (rc={result.returncode})\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )

    for ext in ("html", "css", "js"):
        out = work / f"fetch.{ext}"
        assert out.is_file(), f"iolite build did not produce {out.name}"
        assert out.read_text(encoding="utf-8").strip(), f"{out.name} is empty"

    html = (work / "fetch.html").read_text(encoding="utf-8")
    css = (work / "fetch.css").read_text(encoding="utf-8")
    js = (work / "fetch.js").read_text(encoding="utf-8")
    # Structure -> HTML, style -> CSS, state/handlers -> JS.
    assert "<ul" in html
    assert "li {" in css and "margin: .25rem 0;" in css
    assert "fetch(" in js and "state([])" in js


def test_generated_outputs_match_iolite_build(tmp_path: Path) -> None:
    # Committed generated outputs must match what `iolite build` produces for
    # the committed source, so the published benchmark output stays in sync.
    for ext in ("html", "css", "js"):
        committed = FETCH / f"fetch.{ext}"
        assert committed.is_file(), (
            f"missing generated output {committed.relative_to(REPO_ROOT)}; "
            f"run: iolite build examples/fetch/fetch.iol"
        )

    work = tmp_path / "fetch"
    work.mkdir()
    shutil.copy(FETCH / "fetch.iol", work / "fetch.iol")

    result = run(iolite_cmd("build", str(work / "fetch.iol")))
    assert result.returncode == 0, (
        f"iolite build failed (rc={result.returncode})\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )

    for ext in ("html", "css", "js"):
        built = (work / f"fetch.{ext}").read_text(encoding="utf-8")
        committed = (FETCH / f"fetch.{ext}").read_text(encoding="utf-8")
        assert committed == built, (
            f"examples/fetch/fetch.{ext} is stale; regenerate with "
            f"`iolite build examples/fetch/fetch.iol`"
        )


def test_hand_written_html_css_js_comparison_exists() -> None:
    hand = FETCH / "index.html"
    assert hand.is_file(), "missing hand-written comparison examples/fetch/index.html"
    text = hand.read_text(encoding="utf-8").lower()
    # Single-file hand-written equivalent contains HTML + CSS + JS.
    assert "<html" in text
    assert "<body" in text
    assert "<style" in text
    assert "<script" in text
    # It is the fetch-and-list equivalent of fetch.iol.
    assert "<ul" in text
    assert "fetch(" in text


def test_benchmarks_doc_links_fetch_and_states_reproduction() -> None:
    assert TOKENS.is_file(), "missing examples/TOKENS.md"
    text = TOKENS.read_text(encoding="utf-8")
    lower = text.lower()
    # Links the example and states measured token counts / reproduction.
    assert "fetch" in lower
    assert "fetch/fetch.iol" in text
    assert "fetch/index.html" in text
    assert "iolite build examples/fetch/fetch.iol" in text
    assert "python3 examples/count_tokens.py" in text
    # Measured counts row is present.
    assert "| fetch |" in text


def test_fetch_readme_documents_source_comparison_and_generated_outputs() -> None:
    readme = FETCH / "README.md"
    assert readme.is_file(), "missing examples/fetch/README.md"
    text = readme.read_text(encoding="utf-8")
    lower = text.lower()
    assert "fetch.iol" in text
    assert "index.html" in text
    assert "hand-written" in lower
    assert "iolite build examples/fetch/fetch.iol" in text
    assert "python3 examples/count_tokens.py" in text
