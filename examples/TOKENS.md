# Benchmark token counts (v0.1.0 fixtures)

Per-pair source token counts for the iolite benchmark programs
(counter, todo, form): iolite ``.iol`` source versus the
hand-written ``index.html`` equivalent.

## Method

Token counts are a local, offline approximation: **one token**
approximates **one whitespace-delimited word**
``(len(text.split()))`` on the raw file text, UTF-8 decoded.
No network, no API keys, and no external tokenizer are involved, so
the same inputs produce the same counts on any machine and
re-running ``examples/count_tokens.py`` regenerates this file
byte-for-byte.

This is a **source-size baseline only**: it compares ``.iol``
source against hand-written HTML/CSS/JS equivalents. It does not
measure emitted transpiler output, agent task cost, generated
tokens, context read, or retries (``docs/design.md`` §9).
Emitted-output and agent-task benchmarks come with the transpiler
(Phase 2) and are out of scope here.

## Results

| Program | .iol tokens | index.html tokens | Δ (html − .iol) |
|---------|-------------|-------------------|-----------------|
| counter | 41 | 72 | +31 |
| todo | 57 | 119 | +62 |
| form | 66 | 113 | +47 |

## What this comparison does and does not prove

- It **does** show the source-size baseline: how many tokens an agent
  reads or writes for the iolite version versus a hand-written
  HTML/CSS/JS equivalent of the same program.
- It **does not** prove transpiler output is smaller, since no
  transpiler exists yet and emitted output is not compared here.
- It **does not** measure agent task cost (generated tokens,
  context read, retries — ``docs/design.md`` §9); those benchmarks
  arrive with the transpiler in Phase 2.

