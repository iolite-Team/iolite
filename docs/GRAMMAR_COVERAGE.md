# Iolite — frozen grammar coverage (v0.1.0)

**Grammar version:** 0.1.0 (frozen in `docs/GRAMMAR.md`)
**Status:** coverage record for the Phase 1 lexer/parser
(`src/lexer.rs`, `src/parser.rs`).

This document records which parts of the frozen grammar are covered by the
lexer/parser, and which are rejected by a positioned diagnostic. It does
not change the grammar: syntax stays frozen in `docs/GRAMMAR.md`, and any
change to accepted syntax is a grammar version bump per §13.

How to read a row:

- **Covered** — the construct is accepted and parsed (or, for host
  language fragments, captured verbatim).
- **Rejected** — the construct violates the frozen grammar; the lexer or
  parser emits a positioned **error** diagnostic.
- **Excluded** — superseded syntax (GRAMMAR.md §11); the parser does not
  implement it, so it is parsed as ordinary markup text.
- **Deferred** — documented in the grammar (`docs/GRAMMAR.md` §10/§12)
  but not yet enforced by the lexer/parser; a later pass must turn the
  listed constraints into diagnostics.

The executable record of the rejected rows is the fixture suite
(`tests/fixtures/issue_121`): `manifest.json` pins the located
diagnostics each invalid fixture must report, and
`tests/test_issue_121_frozen_grammar_coverage.py` runs it.

## §1 File structure

| Construct | Status | Notes |
| --- | --- | --- |
| `import_decl*` (only before props/markup) | Covered | Namespace (`*`) imports are rejected. |
| `props_decl?` (only in markup modules) | Covered | Duplicate `props` and a bare `props` are rejected. |
| `markup?` (elements, directives, text lines) | Covered | |
| `style_facet?` / `script_facet?` (only style, then script) | Covered | Duplicate facets, wrong facet order, and unclosed facets are rejected. |
| Fixed module order: imports → props → markup → style → script | Covered | An `import` or `props` line after markup is reported as an order violation ("imports and `props` must appear before markup"). |
| A module with none of markup/style/script content | Rejected | W1: "empty module … (W1)". |

## §2 Lexical rules

| Construct | Status | Notes |
| --- | --- | --- |
| Identifiers (JS contexts), tag/attribute names (ASCII rules) | Covered | |
| Single/double quoted strings with escape decoding | Covered | |
| Numeric literals | Covered | |
| Operators/punctuation (longest match first) | Covered | |
| `//` line comments (trivia outside style/script content) | Covered | |
| `/* … */` block comments (prologue) | Covered | Unterminated block comment is rejected. |
| Tab in markup indentation | Rejected | "tabs are not allowed in markup indentation". |
| Raw newline in a quoted string | Rejected | Reported as an unterminated string literal. |
| Unterminated string literal (import specifier, attribute value, prop default) | Rejected | Positioned at the opening quote. |
| Unterminated block comment | Rejected | Positioned at the `/*`. |
| Unterminated `{…}` interpolation / attribute expression / spread | Rejected | Missing `}` is an error. |
| Empty `{…}` interpolation | Rejected | "empty interpolation: expected a JavaScript expression". |
| Unterminated template literal | Rejected | "unterminated template literal: missing closing backtick" (detected in lexer contexts, e.g. prop defaults). |

## §3 Imports

| Construct | Status | Notes |
| --- | --- | --- |
| `"import" string` (side-effect import) | Covered | |
| `"import" identifier "from" string` (default import) | Covered | |
| `"import" { import_spec ("," …)* [","] } "from" string` | Covered | Newlines inside the braces are insignificant. |
| `"import" identifier "," { … } "from" string` | Covered | |
| `import_spec ::= identifier ["as" identifier]` | Covered | Missing `as` name is rejected. |
| Trailing `;` | Covered (optional) | |
| Namespace imports (`import * as …`) | Rejected | "namespace imports … are not supported in v0.1.0". |
| Import clause missing `from` / missing specifier string | Rejected | Positioned diagnostics. |

## §4 Props

| Construct | Status | Notes |
| --- | --- | --- |
| `props prop ("," prop)*` | Covered | |
| A bare `props` line | Rejected | "a bare `props` declaration is not allowed: at least one prop is required". |
| Duplicate prop names | Rejected | "duplicate prop `x`: prop names must be unique". |
| Invalid prop name (first char not an identifier start) | Rejected | |
| Stray comma / empty segment | Rejected | "expected a prop name before/after the comma". |
| Unexpected token after a prop name | Rejected | "unexpected … after prop name; props are `name` or `name = expression`". |
| Prop default with a lexical error (unterminated string literal or template) | Rejected | The default is lexed, so the error is reported at its position. |
| Prop default referencing later props (D7/W6) | Deferred | |

## §5 Markup

| Construct | Status | Notes |
| --- | --- | --- |
| Blocks: relative indentation | Covered | An unexpected indentation is reported; a tab in the indentation is rejected. |
| Element: `<` tag_name attribute* `>` | Covered | Tag name must start with a lowercase HTML name or an uppercase component name; `<style>`/`<script>` in markup are rejected. |
| Attributes: bare name, `name = string`, `name = {expr}`, `{...spread}` | Covered | Unquoted values are rejected; duplicate attribute names are rejected. |
| Inline content: text chunks and `{expr}` interpolations | Covered | `\{` and `\\` text escapes; unterminated or empty interpolation are rejected. |
| Child block after an element line | Covered | An element with both inline content and a block is rejected; void elements with content are rejected. |
| Self-closing `/>` | Rejected | |
| Closing tags in markup | Rejected | |
| HTML comments `<!-- … -->` | Rejected | "HTML comments are not part of the grammar". |
| `#if` / `#else` / `#for` / `#html` directives | Covered | Unknown `#word` directives are rejected; `#else if` is rejected; directive blocks must be non-empty; `#html` takes no block; `#for` requires the `in` keyword. |
| Bare tag with quoted text, `->` handler arrow, `@variable` interpolation | Excluded | Superseded by §11 of `docs/GRAMMAR.md`; the parser does not reject them (they are parsed as ordinary markup text). |

## §6 Components and slots

| Construct | Status | Notes |
| --- | --- | --- |
| Capitalised tag names (component usages), `<slot>` | Covered | Tag name classification. |
| `slot="name"` and `<slot name="header">` | Covered | Syntax only. |
| Invalid `slot=` assignment / `<slot>` `name` combinations (W3) | Rejected | `slot=` must be a static string; `<slot name>` must be a static string; `slot` on `<slot>` is rejected. |
| W4: a capitalised tag must resolve to an imported binding or the module's own public name | Deferred | |

## §7 / §8 Style and script facets

| Construct | Status | Notes |
| --- | --- | --- |
| `<style>` / `<script>` opener line, raw CSS/JS capture, closing tag | Covered | The content is captured verbatim; no Iolite syntax is recognized inside. |
| Unclosed `<style>` / `<script>` facet | Rejected | "unclosed `<style>` facet …" / "unclosed `<script>` facet …". |
| Duplicate facet, style after script | Rejected | |
| W5/W8 script-facet host restrictions (§8): no `import` declarations inside<br>the script facet, no top-level `await`, no dynamic `import()`, no<br>`import.meta`, no JSX/TypeScript syntax, and no redeclaration of the<br>built-in names `state`/`derived`/`ref`/`effect` | Rejected | Positioned diagnostics (W5/W8); see `tests/fixtures/issue_317`. |

## §10 Well-formedness constraints

Enforced by the lexer/parser today (parse-time errors):

W1 (empty module, `props` outside a markup module), W2 (inline content plus
block, void element with content, non-empty `#if`/`#for`/`#else` blocks,
`#html` without a block, `#else` pairing), W3 (duplicate attribute,
duplicate prop name, `slot`/`name` on `<slot>` and `slot=` assignment must
be static strings), W7 (`key={…}` only on direct `#for` body children;
scalar `ref={…}` inside a `#for` body), W5 (no `import` declarations inside
the script facet; built-in names `state`/`derived`/`ref`/`effect` are not
redeclared as `let`/`const` bindings), W8 (top-level `await`, dynamic
`import()`, `import.meta`, JSX and TypeScript syntax in the script facet),
and the lexical rejections above.

Deferred (must become diagnostics in a later pass):

W4 (component resolution), the rest of W5 (top-level-only placement and
single-identifier binding of the `state`/`derived`/`ref`/`effect` forms, and
assignment to derived, prop, imported, or ref bindings), and W6 (prop
defaults may reference only earlier props).
