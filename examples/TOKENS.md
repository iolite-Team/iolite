# Benchmark counts (v0.1.0 fixtures)

Per-pair source size for the iolite benchmark programs
(counter, todo, form): iolite ``.iol`` source versus the
hand-written ``index.html`` equivalent.

## Method

Counts are local, offline approximations — no network, no API keys,
and no external tokenizer — so the same inputs produce the same
counts on any machine and re-running
``examples/count_tokens.py`` regenerates this file byte-for-byte:

- **source count** — lines of source (``len(text.splitlines())``)
- **character count** — Unicode code points (``len(text)``)
- **token count** — whitespace-delimited words
  (``len(text.split())``), one token ~= one word

Reproducible commands (run from the repository root):

    python3 examples/count_tokens.py          # regenerate TOKENS.md
    python3 examples/count_tokens.py --check  # CI: exit non-zero if stale

This is a **source-size baseline only**: it compares ``.iol``
source against hand-written HTML/CSS/JS equivalents. It does not
measure emitted transpiler output, agent task cost, generated
tokens, context read, or retries (``docs/design.md`` §9).
Emitted-output and agent-task benchmarks come with the transpiler
(Phase 2) and are out of scope here.

## Results

| Program | .iol lines | .iol chars | .iol tokens | HTML lines | HTML chars | HTML tokens | Δ tokens (html − .iol) |
|---------|------------|------------|-------------|------------|------------|-------------|------------------------|
| counter | 15 | 305 | 41 | 36 | 645 | 72 | +31 |
| todo | 26 | 446 | 57 | 49 | 1029 | 119 | +62 |
| form | 28 | 579 | 66 | 47 | 1072 | 113 | +47 |

## What this comparison does and does not prove

- It **does** show the source-size baseline: how many source lines,
  characters, and tokens an agent reads or writes for the iolite
  version versus a hand-written HTML/CSS/JS equivalent of the same
  program.
- It **does not** prove transpiler output is smaller, since no
  transpiler exists yet and emitted output is not compared here.
- It **does not** measure agent task cost (generated tokens,
  context read, retries — ``docs/design.md`` §9); those benchmarks
  arrive with the transpiler in Phase 2.

