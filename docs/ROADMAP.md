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
- [x] Raw HTML/CSS/JS escape blocks (`#html` / `#css` / `#js` passthrough)
- [x] Benchmark programs (counter, todo, form, fetch-and-list) with token counts published against hand-written HTML + CSS + JS equivalents

## Phase 3 — Agent tooling

- [x] `iolite check` command with machine-readable `file:line:col` diagnostics
      (diagnostic schema is still evolving; not yet versioned as a stable contract)
- [ ] LSP support so agents and editors share one parser (not started)
- [ ] Spec kept context-window-sized; changes versioned with the grammar
      (ongoing as the language evolves)

## Phase 4 — Ecosystem (only if Phase 2 earns it)

- [ ] Component/module conventions, package naming under the org (deferred until Phase 2 semantics settle)
- [ ] Examples gallery, each with its token-cost comparison (counter/todo/form/fetch-and-list benchmarks exist so far)
