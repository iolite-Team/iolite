# Iolite — complete system design

**Status: pre-freeze.** This document is a design proposal, not a finally
frozen specification. No runtime output (HTML/CSS/JS shape), CLI behaviour,
or tooling contract is frozen yet. **§6 (prototypes) and §9 (benchmark) still
gate freezing:** nothing is declared *finally* frozen until both pass. The
v0.1.0 syntax *sketch* is frozen in `docs/GRAMMAR.md` (issue #16) for
Phase 1 to implement against; that sketch freeze is not the final freeze.

This document lives next to `docs/plan.md` (issue #5 / PR #6), which it
assumes has been reviewed, and is related to `docs/SPEC.md` (language
principles and open questions) and `docs/ROADMAP.md` (build phases).

## 1. Purpose

Iolite is a language for writing web UI and the logic behind it that an AI
agent can produce, read, patch, and review using as few tokens as possible —
without becoming unreadable to a human. One `.iol` source file transpiles into
three outputs: HTML (structure/content), CSS (presentation), and JS
(behaviour/state). Anything that does not fit the three concerns is passed
through raw.

This design covers the transpiler, its command-line interface, and the
agent-facing tooling (formatter, LSP, editor grammar). It does not cover
implementing the compiler or language (out of scope for this phase), and it
does not decide the remaining §8.1 product items.

## 2. Scope and non-goals

In scope:

- Lexer and parser for the frozen v0.1.0 grammar sketch (`docs/GRAMMAR.md`)
- Semantic analysis and diagnostics with stable error codes and source spans
- Code generation emitting plain HTML, CSS, and JS (no framework dependency)
- Canonical formatter (`iolite fmt`) producing one deterministic shape
- CLI: `iolite build | fmt | check`
- Raw HTML/CSS/JS escape blocks
- Editor grammar (syntax highlighting) for `.iol` files
- LSP support so agents and editors share one parser

Non-goals:

- General-purpose systems programming (browsers do not run it)
- A runtime framework dependency; output is plain HTML/CSS/JS
- Backward-compatibility promises yet; breaking *semantic* changes are
  expected until the final freeze (the v0.1.0 syntax sketch is frozen —
  see `docs/GRAMMAR.md` §13)
- Cleverness for its own sake; golfed syntax that humans cannot read fails
  the readability principle
- Deciding the remaining §8.1 product items (out of scope here)

## 3. Design principles (carried from docs/SPEC.md)

- **Token economy is a correctness criterion.** A construct earns its tokens
  only if it saves more than it costs across whole programs.
- **Readability is the floor.** Brevity stops where a reader has to guess;
  control flow and state get full, obvious words.
- **One way to write it.** A canonical formatter normalises every program to
  a single shape; equivalent constructs are not both kept.
- **Agent ergonomics.** Small spec that fits in one context window, patch-friendly
  local edits, machine-readable diagnostics, predictable generation (the
  transpiler never invents names, classes, or structure the source did not
  state).
- **Escape hatches stay open.** Anything the language cannot express
  concisely embeds as raw HTML, CSS, or JS.

## 4. System overview

```
.iol source
   |
   v
+------------+     +--------------+     +-------------------+
| Lexer      | --> | Parser       | --> | Semantic analysis |
+------------+     +--------------+     +-------------------+
   tokens             CST/AST           typed IR + diagnostics
                                                   |
                                                   v
                                        +-------------------+
                                        | Code generator    |
                                        +-------------------+
                                         /          |          \
                                        v           v           v
                                    HTML          CSS           JS
```

The system is a transpiler, not a compiler to machine code: source is parsed
into a concrete syntax tree, lowered into a typed intermediate representation
(IR), checked semantically, then emitted as three independent text files plus
a machine-readable diagnostic report when `check` is used.

Concerns are separated so each output can be tested in isolation: the parser
produces an AST independent of the emitter, and each emitter (HTML, CSS, JS)
takes the same IR and produces one file.

## 5. Language surface (sketch frozen v0.1.0; final freeze pending)

The concrete syntax is normative in `docs/GRAMMAR.md`: the grammar
sketch frozen at v0.1.0 by issue #16, which Phase 1 implements against.
That freezes the *sketch* only — the final freeze of grammar, runtime,
and tooling contracts below still requires §6 (prototypes) and §9
(benchmark) to pass, and any syntax change they force goes through the
version-bump procedure in `docs/GRAMMAR.md` §13. This section summarises
the frozen sketch:

- Indentation-delimited markup blocks (`docs/GRAMMAR.md` §5); the
  `<style>`/`<script>` facets retain their delimiter lines (§7/§8 there)
- Contextual words only where unambiguous (`props`, directives, facets);
  `state`/`derived`/`ref`/`effect` are script-facet call forms (§8 there)
- One statement per line; a fact stated once, with styling and behaviour
  attaching to the same line as the element
- Raw escape blocks for embedded HTML/CSS/JS
- No semicolons, no braces-with-boilerplate, no repeated closing tags
- Entry points, types, imports, and file skeletons inferred or generated

The syntax spellings are frozen in `docs/GRAMMAR.md` v0.1.0; the semantics
behind them (including the reactivity model) remain open pending the §6
prototypes.

## 6. Prototypes — first freeze gate

Before anything is frozen, two prototypes must be built and reviewed:

1. **Parser prototype.** A hand-written or generated lexer/parser for the
   grammar sketch, exercised against the benchmark programs, proving the
   syntax is parseable and the error messages carry stable codes and source
   spans.
2. **Emitter prototype.** The HTML/CSS/JS code generator driven by the IR,
   proving one `.iol` file produces all three outputs and that raw escape
   blocks round-trip unchanged.

Gate criteria (all must pass):

- The parser accepts every benchmark program without crashing.
- Diagnostics carry stable error codes and source spans (machine-readable).
- Emitted output is deterministic: same source, same bytes.
- No invented names, classes, or structure appear in output.

Until these prototypes pass, the grammar and runtime output remain unfrozen.

## 7. Tooling

- **Canonical formatter (`iolite fmt`).** Normalises every program to one
  deterministic shape so agents spend zero tokens on style choices and diffs
  stay tiny. Output is deterministic.
- **Editor grammar.** Syntax highlighting for `.iol` files, kept in sync with
  the frozen grammar.
- **LSP.** One parser shared by agents and editors; supports diagnostics,
  go-to-definition, and patch-friendly edits.
- **`iolite check`.** Stable, machine-readable diagnostics with source spans
  so an agent can fix an error without re-reading the file.

Tooling is versioned with the grammar; changes to the grammar are reflected
in the formatter, editor grammar, and LSP in the same change.

## 8. CLI

Planned CLI (does not exist yet):

- `iolite build <file.iol>` — transpile to HTML + CSS + JS
- `iolite fmt <file.iol>` — canonical format in place or to stdout
- `iolite check <file.iol>` — emit machine-readable diagnostics, no output files

Exit codes and output formats (JSON for `check`) are specified once the CLI
is implemented; until then they are not frozen.

## 9. Benchmark — second freeze gate

A set of benchmark programs (counter, todo list, form, fetch-and-list) is
implemented in Iolite and in equivalent hand-written HTML + CSS + JS.

Gate criteria:

- Token count of `.iol` source is measurably lower than the hand-written
  equivalent for each benchmark program, with no loss of readability.
- Results are published as numbers (goal until measured, not a claim).
- The benchmark harness is deterministic and runnable in CI.

Until these numbers are published and reviewed, token savings remain a goal,
not a claim, and the design remains unfrozen.

## 10. Freeze status

**Pre-freeze — not frozen (final).**

The grammar *sketch* is frozen at v0.1.0 in `docs/GRAMMAR.md` (issue
#16; the roadmap item is checked) — stable enough for Phase 1 to
implement against. The *final* freeze is still pending. The following
remain unfrozen and may change:

- Any syntax change the §6 prototypes or §9 benchmark force (via the
  version-bump procedure in `docs/GRAMMAR.md` §13)
- Reactivity model (explicit vs. inferred state) — the semantics behind
  the frozen `state`/`derived` spellings
- Component/module conventions beyond the frozen sketch
- CLI flags, exit codes, and `check` output format
- Formatter rules and emitted HTML/CSS/JS shape

**What gates the final freeze:** §6 (prototypes) and §9 (benchmark). Both
must pass and be reviewed before the grammar, runtime output, CLI, or
tooling contracts
are declared finally frozen. No final grammar/runtime decisions are frozen
ahead of the §6 prototype gates; the v0.1.0 sketch freeze above is the
implement-against baseline, not that final freeze.

## 11. Related documents

- `docs/plan.md` — reviewed plan this design is produced from (issue #5 /
  PR #6); this design references it.
- `docs/SPEC.md` — language principles, targets, and open design questions.
- `docs/ROADMAP.md` — phases from spec to transpiler.

## 12. Open questions (carried from SPEC §5)

- Blocks: indentation, or a single-character delimiter?
- Reactivity: is state declared explicitly, or inferred from use?
- Components: how does a reusable piece of UI/state get defined in the
  fewest tokens?
- Modules: file-per-module already; what replaces imports?
- Naming: how short can keywords get before readability objects?
- Raw blocks: exact sigils for embedded HTML/CSS/JS.

## 13. Implementation language

The compiler core — lexer, parser, AST, IR, code generators, CLI (`build` /
`fmt` / `check`), formatter and LSP — is implemented in **Rust**, not
JavaScript. Only the runtime helper layer (signals/effects/list
reconciliation/shared stores) is authored JavaScript/TypeScript and embedded
as a versioned asset (docs/plan.md §D14), and small scripts may use Python.
This is invariant #10 in docs/plan.md §3 ("Rust-first implementation").

Rust sources live at the repository root: `Cargo.toml` plus `src/`. CI builds
and tests them with `cargo test` after installing the Rust toolchain; the
Python test suite in `tests/` runs alongside it.
