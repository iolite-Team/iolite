# Iolite — grammar sketch (frozen for v0.1.0)

**Grammar version:** 0.1.0
**Status:** Frozen sketch — the syntax Phase 1 (lexer/parser) implements
against. Introduced by issue #19; merging that change is the reviewer
confirmation that no breaking changes to this syntax are expected for
v0.1.0 (see §13 for the change procedure if that expectation ever fails).

Coverage record for this grammar (what the Phase 1 lexer/parser cover,
and what is rejected): `docs/GRAMMAR_COVERAGE.md`.

Scope of the freeze is **syntax only**: lexical rules, facet structure,
and the constructs below. Runtime semantics, emitted HTML/CSS/JS shape,
CLI/LSP contracts, the human-expanded presentation form, and the final
language freeze remain governed by `docs/design.md` §6 (prototypes) and
§9 (benchmark) and `docs/plan.md` D1–D16. Where this document cites a
plan decision (D2, D6, …), that decision supplies the semantics; this
document supplies the spelling. This document supersedes every earlier
illustrative syntax sketch (README, `docs/SPEC.md`, `docs/design.md` §5).

Review record: the sketch was reviewed (2026-12-31) and marked frozen for v0.1.0;
the accepted syntax is stable for
Phase 1 (lexer/parser) implementation, with no syntax change expected before the v0.1.0
milestone freeze (see §13). No placeholder or open
syntax decision remains for v0.1.0: every construct in §1–§11 is fixed,
so a Phase 1 lexer/parser can be implemented against this document as
written without breaking changes.

## 1. File structure

One `.iol` file is one module. Facet order is fixed and each facet
occurs at most once:

```text
module       ::= import_decl* props_decl? markup? style_facet? script_facet?
props_decl   ::= (only in markup modules; see §4)
markup       ::= node+                    (absent in utility/style-only modules)
style_facet  ::= "<style>"  raw_css  "</style>"     (§7)
script_facet ::= "<script>" raw_js   "</script>"    (§8)
```

Module kinds are derived from which facets are present: markup present
→ markup module (exactly one public component, D2); only a script facet
→ utility module; only imports + style → style-only module. A module
with none of markup/style/script content is invalid (W1, §10).

Only the canonical AI-minimal profile (§9 examples) is in this grammar.
The human-expanded form is a generated view of the same AST, not a
second syntax to parse (D11).

Blank and `//` comment lines (§2) may appear between top-level
constructs (imports, props, markup, facets) as trivia; they are never
emitted and, outside style/script facet content, carry no structure.

## 2. Lexical rules

- **Encoding/lines.** UTF-8 (one optional leading BOM is stripped).
  LF and CRLF line endings are both accepted. A final newline is
  optional in source.
- **Indentation (markup only).** Leading whitespace of a markup line is
  spaces only — a tab in leading indentation is an error. Only
  *relative* depth matters: greater than the parent line opens a block,
  equal is a sibling, less must exactly match an ancestor level or it
  is an error (see the block algorithm in §5.1). The canonical
  formatter emits two spaces per level; parsers must not require a
  fixed unit.
- **Blank lines** carry no structure (ignored in markup; literal inside
  style/script facet content).
- **Comments.** A markup comment is a whole line whose first
  non-space characters are `//`; it is trivia (never emitted) and does
  not affect indentation. Whole-line `//` comments are trivia anywhere
  outside the style/script facets (prologue, between facets, and
  markup). `//` and `/* … */` comments are also trivia
  inside JS contexts (imports, props defaults, expressions, script
  facet), per the host grammar. `//` inside markup *text* is literal
  text — only line-initial `//` comments.
- **Identifiers.** In JS contexts (script facet, expressions, props
  names/defaults, loop variables) identifiers follow the host
  ECMAScript `IdentifierName` rules. Tag and attribute names use the
  ASCII rules in §5.2/§5.3.
- **Strings.** Attribute values, import specifiers, and slot names use
  single- or double-quoted strings with ECMAScript escape rules and no
  raw newline. Template literals are not allowed in those positions;
  use an `{expr}` value instead. Strings inside expressions/facets
  follow the host (JS/CSS) rules.
- **Brace matching.** An `{expr}` interpolation, attribute expression,
  or spread may contain nested `{}`, strings (`'`, `"`, `` ` `` —
  including `${…}` inside template literals), and comments. Scanners
  must match braces with a stack that honours strings and comments, so
  e.g. `onclick={() => count++}` does not end the tag at the `>` of
  `=>`. The element tag likewise ends at the first `>` at brace depth
  0 outside any string.
- **Contextual words** (not global keywords): `props`, `import`,
  `export`, `from`, `as`, `in`, `#if`, `#else`, `#for`, `#html`, and
  the facet/element names `style`, `script`, `slot`. `state`,
  `derived`, `effect`, `ref` are built-in call names in the script
  facet (§8), not keywords, and must not be redeclared (W5).

## 3. Imports (module prologue)

Imports are ECMAScript import declarations and appear only before
`props`/markup. Exactly these forms are in v0.1.0 (no namespace `*`
imports — one way to import, D10):

```text
import_decl   ::= "import" string [";"]
                | "import" import_clause "from" string [";"]
import_clause ::= identifier                                (default: the
                                                             module's single
                                                             public component)
                | "{" [import_spec ("," import_spec)* [","]] "}"
                | identifier "," "{" [import_spec ("," import_spec)* [","]] "}"
import_spec   ::= identifier ["as" identifier]
```

Whitespace, including newlines inside the import-clause braces, is
insignificant here; a declaration ends after its specifier string (with
the optional `;` consumed if present).

The specifier string is a relative (`./`, `../`), project-root (`/`), or
bare package specifier. A facet selector is the literal suffix `#js` or
`#css` appended inside the specifier string, e.g.
`import { theme } from "./theme.iol#css"` restricts the import to that
facet (D10); resolution rules are semantic, not syntactic.

## 4. Props declaration

```text
props_decl ::= "props" prop ("," prop)*        (one logical line)
prop       ::= identifier ["=" js_expression]
```

The declaration ends at a newline at bracket depth 0 (commas and
newlines inside `()`, `[]`, `{}`, strings, or comments do not split or
end it). The grammar requires at least one prop: a bare `props` line is
a parse error — omit the declaration instead.
A default expression runs to the next comma at bracket depth 0
or to that terminating newline. A prop without `=` is required; with
`=` the expression is its
per-instance default (evaluation order and reference restrictions: D7,
W6). There is no type annotation syntax in v0.1.0 (D15).

## 5. Markup

### 5.1 Blocks

A *block* is a run of lines indented more than their owning line. The
parser maintains an indentation stack: a line indented deeper than the
previous line is a child of that line; equal lines are siblings; a
dedent must land exactly on an ancestor's level. Blank and comment
lines do not touch the stack. An element line either has inline
content (§5.4) **or** a child block, never both, and directives
`#if`/`#for` require a non-empty child block. No closing tags and no
`/>` exist in markup — a tag line with neither inline content nor a
following deeper-indented block is an empty element.

```text
block   ::= node+           (lines indented deeper than the owning line;
                             blank and comment lines are skipped)
node    ::= element | directive | text_line
directive ::= "#if" js_expression block ["#else" block]
            | "#for" identifier ["," identifier] "in" js_expression block
            | "#html" js_expression
text_line ::= (text_chunk | interpolation)+
```

`block` is used by `element` (§5.2) and by `#if`/`#for` (§5.5).
`node` is the markup content referenced by `markup ::= node+` in §1.

### 5.2 Elements and components

```text
element     ::= "<" tag_name attribute* ">" [inline_content] [block]
tag_name    ::= html_name | component_name
html_name   ::= [a-z][A-Za-z0-9_.:-]*        (lowercase initial letter;
                                                 camelCase SVG names allowed)
component_name ::= [A-Z][A-Za-z0-9_$]*          (ASCII identifier shape,
                                                 capitalised initial — the
                                                 production is normative)
```

The opening tag is exactly one line. The first letter selects the kind:
lowercase names are HTML/SVG/MathML/custom elements (unknown lowercase
names pass through unchecked — there is no tag whitelist to parse
against); capitalised names are component usages of an imported binding
or the module's own public name for recursion (D2/D7, W4). The names
`style` and `script` are facets (§1), not markup elements: an indented
`<style>`/`<script>` in markup is an error. `<slot>` is special (§6).

Void elements (`area base br col embed hr img input link meta param
source track wbr`) take no inline content and no block.

### 5.3 Attributes

```text
attribute   ::= attr_name
              | attr_name "=" (string | "{" js_expression "}")
              | "{" "..." js_expression "}"          (spread, D7)
attr_name   ::= [A-Za-z_][A-Za-z0-9_.:-]*            (incl. data-*, aria-*,
                                                      on* event attributes)
```

Attributes are space-separated on the tag line; unquoted values are not
allowed. A bare `attr_name` is a boolean attribute. Event handlers are
ordinary attributes with expression values, e.g. `onclick={toggle}` or
`onclick={() => count++}` — there is no separate handler syntax.
`key={expr}` and `ref={identifier}` are contextual attributes with
compiler meaning (§5.5, §8); `slot="name"` is defined in §6.

### 5.4 Text and interpolation

Inline content after `>` may begin immediately after the `>` (as in
`<p>Count: {count}`) or after spaces; any spaces after `>` and trailing
spaces are stripped. Standalone text lines (a block line whose first
non-space characters are not `<`, `#`, or a `//` comment) are likewise
sequences of text chunks and interpolations to end-of-line — including
an interpolation-only line beginning with `{`, which is a child node
by itself:

```text
inline_content ::= (text_chunk | interpolation)+
interpolation  ::= "{" js_expression "}"
text_chunk     ::= character+        ("{" must be escaped, below)
```

In text, `\{` is a literal `{` and `\\` is a literal backslash; any
other backslash is literal. `<` inside inline/text content is literal
text — nested elements cannot appear on a parent's line, only in its
indented block (one canonical shape). An interpolation-only line is a
child node by itself.

Mixed content — text standing beside child elements — uses the block
form, never a mixture on one line: standalone text and interpolation
lines appear as siblings of element lines in the indented block
(normative example in §9). A standalone text line's content is
stripped of its indentation and trailing spaces, like inline content.
A block line beginning with `#` must be a §5.5 directive.

### 5.5 Directives

Directives are block-level nodes on their own line; the rest of the
line (to end-of-line at bracket depth 0) is handed to the host
expression parser.

```text
"#if"  js_expression block ["#else" block]
"#for" identifier ["," identifier] "in" js_expression block
"#html" js_expression
```

- `#if` — one conditional construct with its canonical `#else` (D4).
  `#else` takes no expression (`#else if` is not in v0.1.0; nest
  another `#if` in the else block) and must be the next directive at
  the same indentation after the if-block (blank/comment lines may
  intervene). Both blocks must be non-empty.
- `#for` — the one rendering loop (D4). The first identifier is the
  item, the optional second is its index; the separator is the first
  `in` after the binding list, and the remainder of the line is the
  iterable expression. A direct child of the loop body may carry
  `key={expr}` as its reconciliation key; without it, identity is by
  index (D6 — key validation is semantic, W7).
- `#html` — renders the string value of its expression as raw HTML.
  It is the one explicit dangerous construct (D12) and takes no block.

A block line beginning with `#` that is none of `#if`/`#else`/`#for`/
`#html` is a parse error (no guessed directives); `#else` pairing is
checked under W2.

## 6. Components and slots (syntax)

A component usage is a capitalised element (§5.2) whose children are
slot content. Slot assignment reuses an ordinary attribute: a direct
child carrying `slot="name"` (static string) is assigned to that named
slot; all other children form the default slot. Inside a component,
`<slot>` marks the default slot position and `<slot name="header">`
a named one; the slot element's own inline content/block is fallback
content. One mechanism covers default and named slots (D7); there is
no slot-props syntax in v0.1.0. Attribute fallthrough, class/style
merging, and spread precedence are semantic (D7), not syntactic.

## 7. Style facet

```text
style_facet ::= "<style>"  line raw_css  "</style>" line
```

The opener is a line containing only `<style>` (trailing spaces
allowed) at indentation 0, after markup. Everything up to the first
line containing only `</style>` (optional leading indentation and
trailing spaces) is raw CSS
handed to the host CSS parser — no Iolite syntax is recognised inside,
and scoping of selectors/classes is a semantic/codegen concern (D9).
The content is captured verbatim. (As in HTML, a literal `</style>`
line inside CSS text cannot be represented; authors concatenate in
code that generates CSS instead.) End of file before the closer is a
parse error.

## 8. Script facet and reactive declarations

```text
script_facet ::= "<script>" line raw_js "</script>" line
```

Delimiting works exactly as in §7 with `</script>`. The content is an
ECMAScript module (host grammar: ECMAScript 2024 module syntax;
top-level `await`, `import()`, `import.meta`, JSX, and TypeScript
syntax are rejected — D5). Everything except the language-owned forms
below is ordinary JavaScript, including `export` declarations.
`import` declarations are not allowed inside the script facet; all
imports live in the §3 prologue (W5).

The compiler recognises these top-level call forms; they are ordinary
JS syntax with compiler-chosen meaning, and bare reads/writes of the
declared name are ordinary JS identifiers the compiler rewrites (D6):

```text
["export"] "let"   identifier "=" "state"   "(" [js_expression] ")"
["export"] "const" identifier "=" "derived" "(" js_expression ")"
             "const" identifier "=" "ref"     "(" [js_expression] ")"
             "effect" "(" js_expression ")"      (expression statement;
                                                  argument is the effect
                                                  function, optionally
                                                  taking a signal)
```

`let` + `state(…)` is mutable reactive state, `const` + `derived(…)`
is a read-only computed value, `ref(…)` is a DOM ref cell bindable via
`ref={identifier}` (§5.3). Only `state`/`derived` may carry `export`
(utility-module shared stores, §9); `ref` takes no `export`, as refs are
per-instance DOM cells. The `ref` and `effect` forms take no
`export`; the productions above are the only declaration spellings.
Placement: top level of the script facet only, never nested in
functions or conditionals (W5). No other
declaration spellings exist — `state`/`derived`/`ref` used any other
way are plain JS calls to (absent) user functions and will fail
checking under W5's no-redeclaration rule.

## 9. Worked examples (normative for syntax)

Counter — props, interpolation, handlers, style and script facets,
explicit `state`:

```iolite
props title = "Counter"

<h1>{title}
<p>Count: {count}
<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<style>
  button { padding: .5rem 1rem; border-radius: .5rem; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = `${title}: ${count}` })
</script>
```

Loop, key, conditional, component and named slot:

```iolite
import TodoItem from "./TodoItem.iol"

props items = []

#for item, idx in items
  <TodoItem key={item.id} item={item}>
    <span slot="label">{item.text}

#if items.length == 0
  <p>No items yet
#else
  <p>{items.length} items
```

Utility module (shared store, D6) — script facet only:

```iolite
<script>
  export let count = state(0)
  export const doubled = derived(() => count * 2)
  export function increment(step = 1) { count += step }
</script>
```

Mixed content — text lines beside a child element, in block form:

```iolite
<p>
  Hello
  <b>world
  !
```

## 10. Well-formedness constraints (checker, beyond parsing)

The parser accepts the syntax above; these constraints are checked
after parsing and must be diagnostics, not silent acceptance:

- **W1** Facet order/uniqueness (§1); props only in markup modules; a
  module needs markup, style, or script content.
- **W2** Directive/element block rules (§5.1/§5.5): `#else` pairing,
  non-empty directive blocks, no inline-content-plus-block elements,
  no content in void elements.
- **W3** No duplicate attribute on one element; no duplicate prop name;
  `slot`/`name` on `<slot>` and `slot=` assignment are static strings.
- **W4** A capitalised tag must resolve to an imported binding or the
  module's own public component name (recursion, D2).
- **W5** `state`/`derived`/`ref`/`effect` forms only at script-facet
  top level with a single-identifier binding; the built-in names are
  not redeclared; no `import` declarations in the script facet;
  assignment to derived, prop, imported, or ref bindings is rejected
  (D6/D7, diagnostic codes are a later spec item).
- **W6** Prop defaults may reference only earlier props (D7).
- **W7** `key={…}` is meaningful only on direct children of a `#for`
  body; a scalar `ref={…}` inside a `#for` body is rejected (D6).
- **W8** Script-facet host rejections (§8, D5): top-level `await`,
  dynamic `import()`, `import.meta`, JSX, and TypeScript syntax are
  diagnostics, not accepted JavaScript.

## 11. Not part of this grammar (superseded sketches)

The following appeared in earlier illustrative sketches and are
deliberately excluded — parsers must reject them, and the formatter
never emits them: the `app "…"` wrapper; bare tags with quoted text
(`button "+1"`); the `->` handler arrow and `@variable` interpolation;
the keyword `style`/`state` blocks with `body: font …` declarations;
self-closing `/>` in markup; closing tags for markup elements (the
`<style>`/`<script>` facet closers are the only closing tags);
namespace (`*`) imports; `#else if`.

## 12. Deferred decisions (do not block the parser)

These are explicitly *not* frozen here and must not be guessed by the
parser: the concrete JS parser choice behind the §8 host grammar;
CSS grammar details; runtime/output shape, scoping and ID rewriting,
document-head handling (D9/D12); CLI, LSP, diagnostic codes and the
human-expanded form's spelling (D11/D13); and tree-shaking/package
contracts (D10). A choice in any of these that needs different
*syntax* is a grammar change under §13, never a silent parser drift.

## 13. Freeze and change procedure

Grammar **0.1.0** above is frozen for milestone v0.1.0: Phase 1 work
implements against it as written, and no breaking change to it is
expected. A *breaking* change is any change to accepted syntax —
lexical rules, facet order, constructs, contextual names, or the
delimiting/scanning rules of §2/§7/§8. Breaking changes require a
grammar version bump (next minor, e.g. 0.2.0), an update to this
document in the same PR, and reviewer approval recorded on that PR;
non-breaking clarifications (wording, examples, error-message text)
may land as patch clarifications without a bump. Amendments append a
dated entry here rather than rewriting history:

- 0.1.0 (issue #19): initial freeze, reconciling `docs/SPEC.md`,
  `docs/plan.md` D1–D16, and `docs/design.md` §5 into one syntax.
- 0.1.0 clarifications (issue #16): facet-closer trailing whitespace
  and EOF error, mixed-content block form, W8 host-facet rejections,
  and cross-document consistency — clarifications only, no construct
  added or removed and no version bump.
- 0.1.0 patch clarifications (issue #19 review pass, no version bump):
  trivia comments in the prologue, multi-line import clauses, at least
  one prop required, inline content may abut `>`, interpolation-only
  text lines, unknown `#` directives are parse errors, and `ref` takes
  no `export`. Wording only — no accepted syntax changed.
- 0.1.0 patch clarification (issue #19 follow-up, no version bump):
  explicit `block`/`node` productions defined in §5.1. Wording only —
  no accepted syntax changed.

## 14. Grammar production index

All EBNF productions from §1–§8, consolidated in one place so a Phase 1
lexer/parser can be implemented against this document without hunting
through sections. Lexical tokens (`string`, `character`, whitespace) and
host-language expressions (`js_expression`) follow §2 and the host
grammars (§7 CSS, §8 ECMAScript); they are not redefined here.

```text
module       ::= import_decl* props_decl? markup? style_facet? script_facet?
import_decl   ::= "import" string [";"]
              | "import" import_clause "from" string [";"]
import_clause ::= identifier
              | "{" [import_spec ("," import_spec)* [","]] "}"
              | identifier "," "{" [import_spec ("," import_spec)* [","]] "}"
import_spec   ::= identifier ["as" identifier]
props_decl   ::= "props" prop ("," prop)*
prop         ::= identifier ["=" js_expression]
markup       ::= node+
block        ::= node+
node         ::= element | directive | text_line
element      ::= "<" tag_name attribute* ">" [inline_content] [block]
tag_name     ::= html_name | component_name
html_name    ::= [a-z][A-Za-z0-9_.:-]*
component_name ::= [A-Z][A-Za-z0-9_$]*
attribute    ::= attr_name
              | attr_name "=" (string | "{" js_expression "}")
              | "{" "..." js_expression "}"
attr_name    ::= [A-Za-z_][A-Za-z0-9_.:-]*
inline_content ::= (text_chunk | interpolation)+
interpolation  ::= "{" js_expression "}"
text_chunk     ::= character+
text_line      ::= (text_chunk | interpolation)+
directive    ::= "#if" js_expression block ["#else" block]
              | "#for" identifier ["," identifier] "in" js_expression block
              | "#html" js_expression
style_facet  ::= "<style>" raw_css "</style>"
script_facet ::= "<script>" raw_js "</script>"
```

`raw_css` and `raw_js` are verbatim host-language captures (§7, §8);
no Iolite syntax is recognised inside them. `js_expression` is a host
ECMAScript expression (§8), parsed by the chosen JS parser (§12).
