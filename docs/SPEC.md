# Iolite — draft specification

Phase 0 draft. This document records principles and open questions.
The grammar sketch is **frozen at v0.1.0 in [docs/GRAMMAR.md](GRAMMAR.md)**
(enough syntax to implement the Phase 1 lexer/parser against); there is
still **no implementation**, and semantics/runtime output remain draft.
Any other syntax shown anywhere in this repository is illustrative and
superseded by GRAMMAR.md where they differ.

## 1. Purpose

Iolite is a language for writing web UI (and the logic behind it) that an
AI agent can produce, read, patch, and review using as few tokens as
possible — without becoming unreadable to a human.

The language transpiles a single `.iol` source file into three outputs:

| Source concern        | Compiles to | Examples                      |
| --------------------- | ----------- | ----------------------------- |
| Structure / content   | HTML        | elements, text, attributes    |
| Style / presentation  | CSS         | layout, colour, typography    |
| Behaviour / state     | JavaScript  | state, handlers, computed UI  |
| Anything else         | raw passthrough | embedded HTML/CSS/JS blocks |

Compilation output is defined by concern:

- `.iol` structure compiles to HTML.
- `.iol` style compiles to CSS.
- `.iol` state compiles to JavaScript.
- `.iol` handlers compile to JavaScript.

## 2. Design principles

### 2.1 Token economy is a correctness criterion

A construct earns its tokens only if it saves more than it costs across
whole programs. Concretely:

- No semicolons, no braces-with-boilerplate, no closing tags restated.
- Types, imports, entry points, and file skeletons are inferred or
  generated — never written when they are predictable.
- Keywords are as short as they can be while staying unambiguous
  (`fn`, not `define_a_new_function`).
- One statement per line, so a change is one line and a diff is cheap.
- A fact is stated once. If structure says `<button>+1`, styling and
  behaviour attach to that same element instead of re-naming it in
  two other files.

### 2.2 Readability is the floor, not the goal

Brevity stops where a reader has to guess:

- Control flow and state get full, obvious words/symbols.
- No single-letter keywords, no positional magic, no syntax that only
  makes sense after memorising a table.
- If two spellings are equally short, the more common one wins.
- If a program needs a comment to be understood, the program — not the
  comment — is wrong.

### 2.3 One way to write it

- A canonical formatter (`iolite fmt`, planned) normalises every program
  to a single shape. Agents spend zero tokens on style choices.
- Equivalent constructs are not both kept: synonyms are a token tax paid
  on every read, forever.
- Output of the transpiler is deterministic: same source, same bytes.

### 2.4 Agent ergonomics

- **Small spec.** The whole language should fit in one context window.
  New features must argue against this budget.
- **Patch-friendly.** Small, local edits; no global boilerplate to update
  when one thing changes.
- **Machine-readable diagnostics (planned).** Stable error codes plus
  source spans, so an agent can fix an error without re-reading the file.
- **Predictable generation.** The transpiler never invents names, classes,
  or structure the source did not state.

### 2.5 Escape hatches stay open

Anything the language cannot express concisely today must be embeddable
as raw HTML, CSS, or JS. A transpiled language that traps its users
will be abandoned for the languages it transpiles to.

## 3. Non-goals

- No general-purpose systems programming (that is not what browsers run).
- No runtime framework dependency: output is plain HTML/CSS/JS.
- No cleverness for its own sake — golfed syntax that humans cannot read
  fails principle 2.2.
- No backward compatibility promises yet: the spec is draft, and breaking
  *semantic* changes are expected until the final freeze. The v0.1.0
  *syntax* in GRAMMAR.md is frozen; changing it follows GRAMMAR.md §13.

## 4. Success metric (to be measured, not claimed)

For a set of benchmark programs (counter, todo list, form, fetch-and-list),
the `.iol` source should cost measurably fewer tokens than the equivalent
hand-written HTML + CSS + JS, with no loss of readability. Publishing those
numbers is a roadmap item — until measured, token savings are a goal,
not a claim.

## 5. Open questions

The syntax-level answers are frozen in GRAMMAR.md v0.1.0: blocks are
indentation-delimited; state is explicit (`state`/`derived` calls in the
script facet); one public component per file with capitalised imported
tags and one slot mechanism; file-per-module with named imports and a
`#js`/`#css` facet selector; raw blocks are the `<style>`/`<script>`
facets plus the `#html` directive. The semantics behind those spellings
remain open until the design §6/§9 gates pass. The bullets below are the
historical questions as first posed; they are retained for provenance, and
only their semantic residue remains open.

- Blocks: indentation, or a single-character delimiter? (Token cost vs.
  patch stability when lines move.)
- Reactivity: is state declared explicitly, or inferred from use?
- Components: how does a reusable piece of UI/state get defined in the
  fewest tokens?
- Modules: file-per-module already; what replaces imports?
- Naming: how short can keywords get before principle 2.2 objects?
- Raw blocks: exact sigils for embedded HTML/CSS/JS.

## 6. Naming facts

- Language: **Iolite** (eye-oh-lite), after the dichroic mineral —
  one crystal, different colours from different angles; one source,
  three outputs.
- Source extension: `.iol`
- Planned CLI: `iolite build|fmt|check` (does not exist yet)
- Organisation: `iolite-Team` on GitHub — `github.com/iolite-Team/iolite`
  (the plain `iolite` org name was already taken)
- Default branch: `development`
