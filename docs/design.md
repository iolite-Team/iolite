# Iolite — complete system design

**Status: pre-freeze (final freeze).** This document is a design proposal,
not a finally frozen specification. The grammar *sketch* alone is frozen
at v0.1.0 for syntax only in `docs/GRAMMAR.md` (initial freeze issue #16,
review pass issue #19; accepted syntax will not change for milestone
v0.1.0 except under that document's §13 procedure) for Phase 1 to
implement against; no runtime output (HTML/CSS/JS shape), CLI behaviour,
or tooling contract is frozen yet, and the *final* freeze of
grammar-plus-runtime-plus-tooling is not frozen. **§6 (prototypes) and
§9 (benchmark) still gate freezing** (of that final freeze): nothing is
declared *finally* frozen until both pass — that sketch freeze is not
the final freeze.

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

- Lexer and parser for the frozen v0.1.0 grammar sketch
  (`docs/GRAMMAR.md`; frozen for syntax only there, final freeze gated
  by §6/§9)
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
- Backward-compatibility promises yet; the v0.1.0 syntax sketch is frozen
  (changes via `docs/GRAMMAR.md` §13), but breaking *semantic* changes are
  expected until the final freeze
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

## 5. Language surface (sketch frozen v0.1.0; final freeze gated)

The concrete syntax is normative in `docs/GRAMMAR.md` (originally drawn
from `docs/SPEC.md` and `docs/README.md`): the grammar sketch frozen at
v0.1.0 by issue #16, reviewed for implementation in issue #19, which
Phase 1 implements against. That freezes the *sketch* only — the final
freeze of grammar, runtime, and tooling contracts below still requires
§6 (prototypes) and §9 (benchmark) to pass, and any syntax change they
force goes through the version-bump procedure in `docs/GRAMMAR.md` §13.
This section summarises the frozen sketch (final freeze still gated by
§6/§9 below):

- Indentation-delimited markup blocks (`docs/GRAMMAR.md` §5, decided for
  the sketch there); the `<style>`/`<script>` facets retain their
  delimiter lines (§7/§8 there)
- Contextual words only where unambiguous (`props`, directives, facets);
  `state`/`derived`/`ref`/`effect` are script-facet call forms (§8 there)
- One statement per line; a fact stated once, with styling and behaviour
  attaching to the same line as the element
- Raw escape blocks for embedded HTML/CSS/JS
- No semicolons, no braces-with-boilerplate, no repeated closing tags
- Entry points, types, imports, and file skeletons inferred or generated

The syntax spellings — the exact grammar and sigils for raw blocks —
are frozen for the sketch in `docs/GRAMMAR.md` v0.1.0; the semantics
behind them (beyond the frozen explicit spelling, including the
reactivity model) remain an open question pending the §6 prototypes.

## 6. Prototypes — final freeze gate

The final freeze (grammar beyond the frozen sketch, runtime output,
CLI, tooling) requires two prototypes to be built and reviewed:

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

Until these prototypes pass, the final freeze remains unfrozen.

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

## 9. Benchmark — final freeze gate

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

**Pre-freeze — not frozen** (final freeze; see the sketch exception below).

The grammar *sketch* is frozen at v0.1.0 in `docs/GRAMMAR.md` (issue
#16; the roadmap item is checked) — stable enough for Phase 1 to
implement against. The v0.1.0 syntax sketch alone is frozen there for
syntax only (issue #19 review pass): accepted syntax — block
delimiting, raw-block sigils, keywords — will not change for milestone
v0.1.0 except under `docs/GRAMMAR.md` §13. The *final* freeze is still
pending. The following final-freeze items remain unfrozen and may
change:

- Any syntax change the §6 prototypes or §9 benchmark force (via the
  version-bump procedure in `docs/GRAMMAR.md` §13)
- Runtime semantics and emitted HTML/CSS/JS shape (syntax excepted, above)
- Reactivity model beyond the frozen explicit `state`/`derived` spelling
  (explicit vs. inferred state) — the semantics behind the frozen
  `state`/`derived` spellings
- Component/module conventions beyond the frozen sketch
- CLI flags, exit codes, and `check` output format
- Formatter rules and emitted HTML/CSS/JS shape

**What gates the final freeze:** §6 (prototypes) and §9 (benchmark). Both
must pass and be reviewed before the grammar (beyond the frozen sketch),
runtime output, CLI, or tooling contracts are declared finally frozen.
No final grammar/runtime decisions are frozen ahead of the §6 prototype
gates; the v0.1.0 syntax sketch frozen in `docs/GRAMMAR.md` is the
sole exception — the implement-against baseline above, not that final
freeze — recorded in `docs/ROADMAP.md` Phase 0.

## 11. Related documents

- `docs/plan.md` — reviewed plan this design is produced from (issue #5 /
  PR #6); this design references it.
- `docs/SPEC.md` — language principles, targets, and open design questions.
- `docs/ROADMAP.md` — phases from spec to transpiler.

## 12. Open questions (carried from SPEC §5)

The syntax-level answers to these questions are frozen for the sketch in
`docs/GRAMMAR.md` v0.1.0 (indentation blocks, explicit state, one slot
mechanism, named facet-selecting imports, `<style>`/`<script>` facets plus
`#html`); what remains open here is the semantics behind those spellings,
gated by §6/§9.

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
