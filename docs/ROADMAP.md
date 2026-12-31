# Iolite — roadmap

## Phase 0 — Name and spec (this repository)

- [x] Name chosen: **Iolite**, after the dichroic mineral
- [x] Draft spec with principles and open questions (`docs/SPEC.md`)
- [x] GitHub organisation `iolite-Team` created, repository moved under it
      (`iolite/iolite` — the plain `iolite` org name was already taken)
- [x] Default branch renamed `main` → `development`; org members get
      `write` by default; `development` blocks force-push and deletion
      (admins bypass), with no PR or status-check gate — agents push freely
- [x] Org + repo Actions workflow permissions set to `write`, with PR
      approval allowed (added `admin:org` scope to the same
      `Respectable-Octopus` login — no account switch)
- [ ] Grammar sketch frozen enough to implement against

## Phase 1 — Front end

- [ ] Lexer and parser for the frozen grammar sketch
- [ ] Canonical formatter — one program, one shape
- [ ] Editor grammar (syntax highlighting) for `.iol` files

## Phase 2 — Transpiler MVP

- [ ] `.iol` → HTML + CSS + JS for structure, style, state, handlers
- [ ] Raw HTML/CSS/JS escape blocks
- [ ] Benchmark programs (counter, todo, form) with token counts
      published against hand-written HTML + CSS + JS equivalents

## Phase 3 — Agent tooling

- [ ] `iolite check` with stable, machine-readable diagnostics
- [ ] LSP support so agents and editors share one parser
- [ ] Spec kept context-window-sized; changes versioned with the grammar

## Phase 4 — Ecosystem (only if Phase 2 earns it)

- [ ] Component/module conventions, package naming under the org
- [ ] Examples gallery, each with its token-cost comparison

## Implementation language

The compiler core (lexer, parser, AST, IR, code generators, CLI, formatter,
LSP) is implemented in **Rust**, not JavaScript (docs/plan.md invariant #10,
§D14). Only the runtime helper layer is authored JavaScript/TypeScript. Rust
sources live at the repo root (`Cargo.toml` + `src/`), and CI runs `cargo
test` against them.
