#!/usr/bin/env python3
"""Repeatable, offline benchmark counter for the iolite benchmark programs.

Reports source (line), character, and token counts for each benchmark
program's ``.iol`` source versus its hand-written ``index.html`` equivalent.

Counting approximations (stated): one source line is one newline-terminated
line (``len(text.splitlines())``), one character is one Unicode code point
(``len(text)``), and one token ~= one whitespace-delimited word
(``len(text.split())``). No network, no API keys, and no external tokenizer
are involved, so the same inputs produce the same counts on any machine.

Run:

    python3 examples/count_tokens.py

This regenerates ``examples/TOKENS.md`` byte-for-byte on every run. Pass
``--check`` to verify ``TOKENS.md`` is up to date without rewriting it
(CI-friendly).

This is a source-size baseline only: it compares ``.iol`` source against
hand-written HTML/CSS/JS. It does not measure emitted transpiler output,
agent task cost, generated tokens, context read, or retries
(``docs/design.md`` §9). Emitted-output and agent-task benchmarks come
with the transpiler (Phase 2) and are out of scope here.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = REPO_ROOT / "examples"
TOKENS_PATH = EXAMPLES / "TOKENS.md"

# (program name, .iol source, hand-written equivalent)
PAIRS = [
    ("counter", "counter/counter.iol", "counter/index.html"),
    ("todo", "todo/todo.iol", "todo/index.html"),
    ("form", "form/form.iol", "form/index.html"),
]


def count_lines(text: str) -> int:
    """Source line count: one line per newline-terminated line."""
    return len(text.splitlines())


def count_characters(text: str) -> int:
    """Character count: one Unicode code point per character (``len(text)``)."""
    return len(text)


def count_tokens(text: str) -> int:
    """Whitespace/word-count approximation of the token count."""
    return len(text.split())


def build_rows() -> list[dict]:
    rows = []
    for name, iol_rel, html_rel in PAIRS:
        iol_text = (EXAMPLES / iol_rel).read_text(encoding="utf-8")
        html_text = (EXAMPLES / html_rel).read_text(encoding="utf-8")
        iol_tokens = count_tokens(iol_text)
        html_tokens = count_tokens(html_text)
        rows.append(
            {
                "name": name,
                "iol_lines": count_lines(iol_text),
                "iol_chars": count_characters(iol_text),
                "iol_tokens": iol_tokens,
                "html_lines": count_lines(html_text),
                "html_chars": count_characters(html_text),
                "html_tokens": html_tokens,
                "token_delta": html_tokens - iol_tokens,
            }
        )
    return rows


def render_markdown(rows: list[dict]) -> str:
    lines = [
        "# Benchmark counts (v0.1.0 fixtures)",
        "",
        "Per-pair source size for the iolite benchmark programs",
        "(counter, todo, form): iolite ``.iol`` source versus the",
        "hand-written ``index.html`` equivalent.",
        "",
        "## Method",
        "",
        "Counts are local, offline approximations — no network, no API keys,",
        "and no external tokenizer — so the same inputs produce the same",
        "counts on any machine and re-running",
        "``examples/count_tokens.py`` regenerates this file byte-for-byte:",
        "",
        "- **source count** — lines of source (``len(text.splitlines())``)",
        "- **character count** — Unicode code points (``len(text)``)",
        "- **token count** — whitespace-delimited words",
        "  (``len(text.split())``), one token ~= one word",
        "",
        "Reproducible commands (run from the repository root):",
        "",
        "    python3 examples/count_tokens.py          # regenerate TOKENS.md",
        "    python3 examples/count_tokens.py --check  # CI: exit non-zero if stale",
        "",
        "This is a **source-size baseline only**: it compares ``.iol``",
        "source against hand-written HTML/CSS/JS equivalents. It does not",
        "measure emitted transpiler output, agent task cost, generated",
        "tokens, context read, or retries (``docs/design.md`` §9).",
        "Emitted-output and agent-task benchmarks come with the transpiler",
        "(Phase 2) and are out of scope here.",
        "",
        "## Results",
        "",
        "| Program | .iol lines | .iol chars | .iol tokens | HTML lines | HTML chars | HTML tokens | Δ tokens (html − .iol) |",
        "|---------|------------|------------|-------------|------------|------------|-------------|------------------------|",
    ]
    for row in rows:
        lines.append(
            f"| {row['name']} | {row['iol_lines']} | {row['iol_chars']} | "
            f"{row['iol_tokens']} | {row['html_lines']} | {row['html_chars']} | "
            f"{row['html_tokens']} | {row['token_delta']:+d} |"
        )
    lines += [
        "",
        "## What this comparison does and does not prove",
        "",
        "- It **does** show the source-size baseline: how many source lines,",
        "  characters, and tokens an agent reads or writes for the iolite",
        "  version versus a hand-written HTML/CSS/JS equivalent of the same",
        "  program.",
        "- It **does not** prove transpiler output is smaller, since no",
        "  transpiler exists yet and emitted output is not compared here.",
        "- It **does not** measure agent task cost (generated tokens,",
        "  context read, retries — ``docs/design.md`` §9); those benchmarks",
        "  arrive with the transpiler in Phase 2.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Count benchmark program source/character/token counts and write examples/TOKENS.md"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit non-zero if TOKENS.md is stale; do not rewrite it",
    )
    args = parser.parse_args(argv)

    rows = build_rows()
    content = render_markdown(rows)

    if args.check:
        actual = (
            TOKENS_PATH.read_text(encoding="utf-8")
            if TOKENS_PATH.exists()
            else ""
        )
        if actual != content:
            print(
                "examples/TOKENS.md is stale; rerun examples/count_tokens.py",
                file=sys.stderr,
            )
            return 1
        print("examples/TOKENS.md is up to date.")
        return 0

    TOKENS_PATH.write_text(content, encoding="utf-8")
    for row in rows:
        print(
            f"{row['name']}: .iol={row['iol_lines']}L/{row['iol_chars']}c/"
            f"{row['iol_tokens']}t  index.html={row['html_lines']}L/"
            f"{row['html_chars']}c/{row['html_tokens']}t  "
            f"Δ tokens={row['token_delta']:+d}"
        )
    print(f"wrote {TOKENS_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
