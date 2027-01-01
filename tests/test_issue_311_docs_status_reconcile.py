"""Docs status reconciliation for issue #311.

Acceptance criteria:
- README status/layout reflect reality (commands, examples/editors paths that exist).
- ROADMAP checkboxes match shipped behavior (raw escape blocks, benchmarks, check)
  and remaining items stay unchecked with reasons.
- No behavior/code changes; docs-only PR. Verify every referenced path/command exists.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_readme_status_reflects_shipped_cli() -> None:
    readme = read("README.md")
    lower = readme.lower()

    # Stale Phase-0/no-compiler claims must be gone.
    assert "no compiler yet" not in lower
    assert "no source code exists yet" not in lower
    assert "phase 0 — design only" not in lower

    # README should mention the shipped CLI commands.
    for command in [
        "iolite parse",
        "iolite check",
        "iolite build",
        "iolite fmt",
    ]:
        assert command in readme, f"README missing command: {command}"

    # Usage should mention the real build/compile alias and fmt modes.
    assert "compile" in lower
    assert "--check" in readme
    assert "--diff" in readme
    assert "--debug" in readme


def test_readme_referenced_paths_exist() -> None:
    readme = read("README.md")

    # Paths explicitly referenced by README/docs layout/usage.
    referenced = [
        "docs/GRAMMAR.md",
        "docs/SPEC.md",
        "docs/ROADMAP.md",
        "docs/COMPILATION.md",
        "CONTRIBUTING.md",
        "LICENSE",
        "Cargo.toml",
        "src",
        "tests",
        "examples",
        "editors",
        "harness",
        ".github",
        "examples/counter/counter.iol",
        "examples/todo/todo.iol",
        "examples/form/form.iol",
        "examples/TOKENS.md",
        "editors/iolite.tmLanguage.json",
        "editors/language-configuration.json",
        "editors/package.json",
    ]
    for rel in referenced:
        assert (ROOT / rel).exists(), f"README references missing path: {rel}"

    # Every markdown link target that is a local repo path should exist.
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", readme):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        path = target.split("#", 1)[0]
        if not path:
            continue
        assert (ROOT / path).exists(), f"README link target missing: {target}"


def test_roadmap_checkboxes_match_shipped_behavior() -> None:
    roadmap = read("docs/ROADMAP.md")

    # Shipped behaviors named by the issue.
    assert re.search(
        r"^- \[x\] Raw HTML/CSS/JS escape blocks\b", roadmap, re.MULTILINE
    ), "raw escape blocks should be marked shipped"
    assert re.search(
        r"^- \[x\] Benchmark programs \(counter, todo, form, fetch-and-list\) with token counts",
        roadmap,
        re.MULTILINE,
    ), "benchmarks should remain marked shipped"
    assert re.search(
        r"^- \[x\] `iolite check`.*diagnostic", roadmap, re.MULTILINE
    ), "iolite check should be marked shipped"

    # Remaining items stay unchecked, with reasons.
    remaining = {
        "LSP support so agents and editors share one parser": r"not started",
        "Spec kept context-window-sized; changes versioned with the grammar": r"ongoing",
        "Component/module conventions, package naming under the org": r"deferred",
        "Examples gallery, each with its token-cost comparison": r"only|so far",
    }
    for label, reason_pattern in remaining.items():
        # Find the unchecked item line for this label.
        m = re.search(
            r"^- \[ \] (" + re.escape(label) + r".*)$",
            roadmap,
            re.MULTILINE,
        )
        assert m is not None, f"expected remaining item to stay unchecked: {label}"
        # Reason may be on the same line or the following indented continuation line.
        idx = m.end()
        tail = roadmap[idx : idx + 200]
        block = m.group(1) + "\n" + tail
        assert re.search(reason_pattern, block, re.IGNORECASE), (
            f"unchecked item missing reason ({reason_pattern}): {label}"
        )
