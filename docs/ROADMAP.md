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
- [x] Grammar sketch frozen enough to implement against (`docs/GRAMMAR.md` v0.1.0, issue #19)

## Phase 1 — Front end

- [x] Lexer and parser for the frozen grammar sketch
- [x] Canonical formatter — one program, one shape (issue #118/#120)
- [x] Editor grammar (syntax highlighting) for `.iol` files

## Phase 2 — Transpiler MVP

- [x] `.iol` → HTML + CSS + JS for structure, style, state, handlers
- [ ] Raw HTML/CSS/JS escape blocks
- [x] Benchmark programs (counter, todo, form) with token counts
      published against hand-written HTML + CSS + JS equivalents

## Phase 3 — Agent tooling

- [ ] `iolite check` with stable, machine-readable diagnostics
- [ ] LSP support so agents and editors share one parser
- [ ] Spec kept context-window-sized; changes versioned with the grammar

## Phase 4 — Ecosystem (only if Phase 2 earns it)

- [ ] Component/module conventions, package naming under the org
- [ ] Examples gallery, each with its token-cost comparison
