"""Acceptance tests for issue #319: minimal form benchmark/example.

Goal:
  Ensure the form benchmark promised by roadmap/spec exists as a real,
  reproducible example (source `.iol` plus hand-written/expected HTML+CSS+JS
  comparison or generated output) with token-count notes.

Acceptance criteria:
- A form example `.iol` compiles with `iolite build`.
- Equivalent hand-written HTML/CSS/JS is present for comparison (or clearly
  documented generated output location).
- Docs/README or benchmarks doc links the example and states measured token
  counts or the exact command to reproduce them.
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
FORM = EXAMPLES / "form"
TOKENS = EXAMPLES / "TOKENS.md"


def iolite_cmd(*args: str) -> list[str]:
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def run(cmd: list[str], *, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def test_form_source_exists_and_is_the_benchmark_source() -> None:
    src = FORM / "form.iol"
    assert src.is_file(), "missing examples/form/form.iol"
    text = src.read_text(encoding="utf-8")
    # Minimal form benchmark markers (structure + style + state/handler).
    assert "props " in text
    assert "<form" in text
    assert "<style>" in text
    assert "<script>" in text
    assert "state(" in text


def test_form_compiles_with_iolite_build(tmp_path: Path) -> None:
    # Build in a temp copy so the test is self-contained and does not depend on
    # committed generated artifacts being writable.
    work = tmp_path / "form"
    work.mkdir()
    shutil.copy(FORM / "form.iol", work / "form.iol")

    result = run(iolite_cmd("build", str(work / "form.iol")))
    assert result.returncode == 0, (
        f"iolite build failed (rc={result.returncode})\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )

    for ext in ("html", "css", "js"):
        out = work / f"form.{ext}"
        assert out.is_file(), f"iolite build did not produce {out.name}"
        assert out.read_text(encoding="utf-8").strip(), f"{out.name} is empty"

    html = (work / "form.html").read_text(encoding="utf-8")
    css = (work / "form.css").read_text(encoding="utf-8")
    js = (work / "form.js").read_text(encoding="utf-8")
    # Structure -> HTML, style -> CSS, state/handlers -> JS.
    assert "<form" in html
    assert "label { display: block;" in css
    assert "let name = state(" in js
    assert "addEventListener" in js


def test_hand_written_html_css_js_comparison_exists() -> None:
    hand = FORM / "index.html"
    assert hand.is_file(), "missing hand-written comparison examples/form/index.html"
    text = hand.read_text(encoding="utf-8").lower()
    # Single-file hand-written equivalent contains HTML + CSS + JS.
    assert "<html" in text
    assert "<style" in text
    assert "<script" in text
    assert "<form" in text


def test_generated_outputs_are_present_and_match_build(tmp_path: Path) -> None:
    # The example includes generated outputs (title/issue asks for them) and they
    # must match what `iolite build` produces for the committed source.
    for ext in ("html", "css", "js"):
        committed = FORM / f"form.{ext}"
        assert committed.is_file(), (
            f"missing generated output {committed.relative_to(REPO_ROOT)}; "
            f"run: iolite build examples/form/form.iol"
        )

    work = tmp_path / "form"
    work.mkdir()
    shutil.copy(FORM / "form.iol", work / "form.iol")
    result = run(iolite_cmd("build", str(work / "form.iol")))
    assert result.returncode == 0, result.stderr

    for ext in ("html", "css", "js"):
        built = (work / f"form.{ext}").read_text(encoding="utf-8")
        committed = (FORM / f"form.{ext}").read_text(encoding="utf-8")
        assert committed == built, (
            f"examples/form/form.{ext} is stale; regenerate with "
            f"`iolite build examples/form/form.iol`"
        )


def test_benchmarks_doc_links_form_and_states_reproduction() -> None:
    assert TOKENS.is_file(), "missing examples/TOKENS.md"
    text = TOKENS.read_text(encoding="utf-8")
    lower = text.lower()
    # Links the example and states measured token counts / reproduction.
    assert "form" in lower
    assert "form/form.iol" in text
    assert "form/index.html" in text
    assert "iolite build examples/form/form.iol" in text
    assert "python3 examples/count_tokens.py" in text
    # Measured counts row is present.
    assert "| form |" in text


def test_form_readme_documents_source_comparison_and_generated_outputs() -> None:
    readme = FORM / "README.md"
    assert readme.is_file(), "missing examples/form/README.md"
    text = readme.read_text(encoding="utf-8")
    lower = text.lower()
    assert "form.iol" in text
    assert "index.html" in text
    assert "hand-written" in lower
    assert "generated" in lower
    assert "iolite build examples/form/form.iol" in text
    assert "python3 examples/count_tokens.py" in text
