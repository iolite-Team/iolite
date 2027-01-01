#!/usr/bin/env python3
"""Repeatable, offline token counter for the iolite benchmark programs.

Tokenizer approximation (stated): one token ~= one whitespace-delimited
word, i.e. ``len(source.split())`` on the raw file text. No network, no
API keys, and no external tokenizer are involved, so the same inputs
produce the same counts on any machine.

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
    ("fetch", "fetch/fetch.iol", "fetch/index.html"),
]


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
                "iol": iol_tokens,
                "html": html_tokens,
                "diff": html_tokens - iol_tokens,
            }
        )
    return rows


def render_markdown(rows: list[dict]) -> str:
    lines = [
        "# Benchmark token counts (v0.1.0 fixtures)",
        "",
        "Per-pair source token counts for the iolite benchmark programs",
        "(counter, todo, form, fetch-and-list): iolite ``.iol`` source",
        "versus the hand-written ``index.html`` equivalent.",
        "",
        "## Method",
        "",
        "Token counts are a local, offline approximation: **one token**",
        "approximates **one whitespace-delimited word**",
        "``(len(text.split()))`` on the raw file text, UTF-8 decoded.",
        "No network, no API keys, and no external tokenizer are involved, so",
        "the same inputs produce the same counts on any machine and",
        "re-running ``examples/count_tokens.py`` regenerates this file",
        "byte-for-byte.",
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
        "| Program | .iol tokens | index.html tokens | Δ (html − .iol) |",
        "|---------|-------------|-------------------|-----------------|",
    ]
    for row in rows:
        lines.append(
            f"| {row['name']} | {row['iol']} | {row['html']} | "
            f"{row['diff']:+d} |"
        )
    lines += [
        "",
        "## Files and reproduction",
        "",
        "Each example directory contains the ``.iol`` source and a hand-written",
        "``index.html`` (HTML/CSS/JS) comparison:",
        "",
        "- [counter/](counter/) — [`counter.iol`](counter/counter.iol), [`index.html`](counter/index.html)",
        "- [todo/](todo/) — [`todo.iol`](todo/todo.iol), [`index.html`](todo/index.html)",
        "- [form/](form/) — [`form.iol`](form/form.iol), [`index.html`](form/index.html) (hand-written comparison), plus generated outputs [`form.html`](form/form.html), [`form.css`](form/form.css), [`form.js`](form/form.js)",
        "- [fetch/](fetch/) — [`fetch.iol`](fetch/fetch.iol), [`index.html`](fetch/index.html) (hand-written comparison)",
        "  Build the example with: ``iolite build examples/fetch/fetch.iol``",
        "",
        "Regenerate the generated form outputs with:",
        "",
        "```sh",
        "cargo run -- build examples/form/form.iol",
        "# or, with an installed binary:",
        "iolite build examples/form/form.iol",
        "```",
        "",
        "Reproduce the token counts (regenerates this file):",
        "",
        "```sh",
        "python3 examples/count_tokens.py",
        "```",
        "",
        "## What this comparison does and does not prove",
        "",
        "- It **does** show the source-size baseline: how many tokens an agent",
        "  reads or writes for the iolite version versus a hand-written",
        "  HTML/CSS/JS equivalent of the same program.",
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
        description="Count benchmark program tokens and write examples/TOKENS.md"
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
            f"{row['name']}: .iol={row['iol']} "
            f"index.html={row['html']} Δ={row['diff']:+d}"
        )
    print(f"wrote {TOKENS_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
