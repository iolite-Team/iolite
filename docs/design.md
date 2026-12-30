# Agent-First Web Language — Complete System Design

> **Document Status:** Pre-freeze architecture and specification design derived from [plan.md](plan.md).
> **Readiness Verdict:** **Not frozen.** Surface grammar, runtime internals, and production implementation remain gated by the engineering prototypes (§12.1), the pre-registered AI-agent benchmark (§12.2), and open user/product decisions (§13.2).
>
> **Claim-Labeling Legend:** Every significant claim in this document carries an explicit provenance label:
> - **`[settled]`** — Locked by [plan.md](plan.md) (invariants, D1–D16 core rules, D1 frontend-only boundary).
> - **`[proposed]`** — Concrete design specification fulfilling a `plan.md` §8.2 requirement or `plan.md` §7 architecture seam.
> - **`[provisional]`** — Candidate syntax, crate, runtime mechanism, or threshold gated by a `plan.md` §6 prototype or `plan.md` §9 benchmark.
> - **`[user decision]`** — Reserved to the project owner under `plan.md` §8.1; options and a recommended default are provided without deciding.

---

## 1. Executive Summary and Readiness

### 1.1 Scope and Architecture Overview

This document specifies the complete design for an AI-first, human-usable frontend web programming language and Rust toolchain transpiling to plain HTML, CSS, and modern ECMAScript modules **`[settled]`**. Consistent with the complete-project mandate, there is no MVP and no reduced initial release: compiler, formatter, human-expanded AST views, static-MPA prerendering and hydration, reactive runtime, CLI, LSP server, VS Code extension, secondary LSP clients, two-tier test runner, standard library discovery manifests, and package consumption resolution all belong to the final system **`[settled]`**.

The architecture rests on five interlocking principles:

1. **Single-AST Dual Profile:** AI agents author and repositories store one compact canonical source profile; humans view (and via CLI can convert) a losslessly derived expanded presentation over the exact same AST **`[settled]`**.
2. **Small Language Delta Over Host Standards:** Markup borrows HTML elements and attributes, styling borrows CSS, and logic runs under a strict ES2024 ESM host contract. Only reactivity (`state`, `derived`, `effect`, `ref`), `props`, `<slot>`, control flow (`#if`, `#for`), interpolation, events, named imports, and explicit safety/MPA directives (`#html`, `<head>`, `#client-only`, `#no-fallthrough`) are language-owned **`[settled]`** **`[proposed]`**.
3. **Automatic Compiler-Managed Scoping and Safety:** Deterministic module/package scoping, per-instance ID and IDREF rewriting, CSS at-rule confinement, contextual output encoding, and obfuscation-resistant URL sanitization remove whole defect classes without author boilerplate **`[settled]`** **`[provisional]`**.
4. **Static-MPA Prerendering and Client Hydration:** Build-time execution in isolated per-page JS sandboxes emits static HTML with hoisted HTML-namespace document heads and escaped JSON state payloads that client JS hydrates deterministically **`[settled]`** **`[proposed]`**.
5. **Agent Economics and Self-Correction:** A modular Rust core exposes fast `check`, compact `describe` JSON, structured diagnostics, debug manifests, and a two-tier unit/real-browser test runner to minimize total agent task cost rather than raw character count **`[settled]`** **`[proposed]`**.

### 1.2 Design Status Summary

- **Settled Product Boundary (D1):** Frontend-only scope is confirmed by the user. Request-time SSR, backend handlers, databases, and API servers are excluded; build-time static prerendering and hydration are part of the frontend baseline **`[settled]`**.
- **Specified `plan.md` §8.2 Semantics:** This design specifies the ES2024 script host contract and guaranteed static analyses, reactivity/batching/`AbortSignal` async-effect semantics, ref lifecycle timing, keyed/unkeyed DOM reconciliation across fragments/primitives/tables/SVG/MathML/components, read-only shared store bindings, subtree context via `std/context`, document-head hoisting and merge precedence, prerender sandbox and deterministic hydration alignment, controlled forms across all input types, full contextual escaping and URL sanitization, compiler/LSP/`describe`/diagnostic/debug schemas, and package consumption resolution **`[proposed]`** **`[provisional]`**.
- **Gated Decisions:** Indentation-only markup vs. explicit closing tags, facet-selector spellings, JS/CSS parser crate choices, per-instance ID scoping stability, prerender VM and hydration protocol, editable virtual-document workflow, private local components, and test-runner engines remain **`[provisional]`** until passing §12 gates.

### 1.3 Freeze Readiness Verdict

The grammar, runtime ABI, and compiler implementation **must not freeze yet** **`[settled]`**. Freezing requires:
1. Passing all gated engineering prototypes (§12.1).
2. Completing the 24-task, multi-model pre-registered syntax benchmark (§12.2).
3. Resolving the `plan.md` contract ambiguities identified in §13.4.
4. Recording user choices on `plan.md` §8.1 product items where naming, licensing, or deliverable boundaries affect public artifacts (§13.2).

---

## 2. Goals, Non-Goals, and Invariants

### 2.1 Optimization Criterion: Total AI-Agent Task Cost

The language optimizes expected total cost for an AI agent to complete web tasks accurately, rather than minimizing source character count alone **`[settled]`**:

$$\text{Total Agent Cost} = T_{\text{gen}} + T_{\text{read}} + T_{\text{docs}} + \mathbb{E}[R_{\text{retry}}] + C_{\text{risk}}$$

where $T_{\text{gen}}$ is generated output tokens, $T_{\text{read}}$ is source and manifest tokens read back into context, $T_{\text{docs}}$ is language/library documentation tokens required, $\mathbb{E}[R_{\text{retry}}]$ is expected diagnostic, tool-round, and regeneration cost, and $C_{\text{risk}}$ is the downstream cost of subtle correctness, security, or accessibility bugs **`[settled]`**.

Architectural consequences **`[settled]`**:
1. **Transfer learning beats syntactic novelty:** Reusing HTML, CSS, and ECMAScript idioms leverages existing model priors and minimizes $T_{\text{docs}}$.
2. **Tokenizer realism:** Common English keywords tokenize as single tokens; cryptic abbreviations often save zero tokens while inflating $\mathbb{E}[R_{\text{retry}}]$.
3. **Zero synonym entropy:** One canonical construct per concept eliminates decision branches where models emit mixed idioms.
4. **Fast, structured feedback:** Machine-readable diagnostics and compact `describe` queries shrink $T_{\text{read}}$ and $\mathbb{E}[R_{\text{retry}}]$.
5. **Single-file locality:** Co-locating a component's markup, scoped CSS, and reactive state reduces multi-file context reads for routine edits.

### 2.2 Explicit Non-Goals

- **No request-time SSR, backend endpoints, databases, or server runtime** in the guaranteed project (D1) **`[settled]`**.
- **No dynamic route segments or SPA client router** in the baseline; adding either requires explicit user approval under `plan.md` §8.1 (D12) **`[settled]`** **`[user decision]`**.
- **No independent second stored dialect** for humans (D11) **`[settled]`**.
- **No mandatory or canonical static type annotations** in stored source (D15) **`[settled]`**.
- **No two-way form binding syntax** (`bind:value`) in baseline (D12) **`[settled]`**.
- **No implicit library globals** or magic auto-imports (Invariant 7) **`[settled]`**.
- **No automatic polyfill injection** beyond the pinned Widely Available browser baseline (D12) **`[settled]`**.
- **No reduced-scope MVP** omitting LSP, testing, prerendering, expanded views, or package resolution **`[settled]`**.

### 2.3 Non-Negotiable Invariants and Consistency Audit

| # | Invariant (`plan.md` §3) | Provenance | Audit & Reconciliation |
|---|---|---|---|
| 1 | One canonical stored AI-minimal form; human-expanded form is derived | **`[settled]`** | Preserved. Even if editable virtual documents pass Prototype 5 and gain user approval, only canonical minimal source persists on disk. |
| 2 | Minimal and expanded forms compile from one AST with identical semantics | **`[settled]`** | Preserved by strictly separating syntactic formatting (`wl-fmt`) from semantic metadata (shown via LSP inlay hints, never injected comments). |
| 3 | Tiny language-owned construct set; host languages carry the rest | **`[settled]`** | Preserved by implementing subtree context (`std/context`) and iteration helpers (`std/iter`) as imported libraries over minimal runtime hooks. |
| 4 | No boilerplate for ordinary projects | **`[settled]`** | **Reconciled with D10:** Markup modules require no purity boilerplate; utility modules default safely to retained effects unless declared pure (§6.5, §13.4). |
| 5 | Automatic compiler-managed scoping; authors do not invent prefixes | **`[settled]`** | Preserved. Un-scoped dynamic class strings are diagnosed statically rather than silently leaking globally. |
| 6 | Named/granular imports always; tree-shaking only under declared side-effect contract | **`[settled]`** | Preserved. Side effects are never heuristically inferred from arbitrary JS. |
| 7 | No implicit access to pre-made library functionality | **`[settled]`** | Preserved. Language primitives (`state`, `derived`, `effect`, `ref`), browser APIs, and HTML shell generation are explicit language/platform semantics, not implicit libraries. |
| 8 | Readable, deterministic generated output | **`[settled]`** | Preserved. Normal builds emit unminified HTML/CSS/JS, deterministic scope/hydration IDs, and source maps. |
| 9 | Machine-readable diagnostics and compact API discovery | **`[settled]`** | Preserved via versioned JSON schemas for `check`, `build`, `describe`, and `test`. |
| 10 | Rust-first core implementation and multi-platform behavior | **`[settled]`** | Preserved. Logical paths are normalized and verified case-sensitively against actual disk entries on Windows/macOS/Linux. |
| 11 | Complete final project scope; ordering is dependency-driven, not an MVP cut | **`[settled]`** | Preserved across the 13-stage build sequence (§11.3). |

---

## 3. Language Design

> **Working Placeholders:** Because language name and file extension are open **`[user decision]`** / **`[provisional]`** items (`plan.md` §8.1, `plan.md` §8.3.1), examples below use `.wl` as a placeholder source extension and `wl` as a placeholder CLI command name (likewise `wl.config.json`, `wl.pkg.json`, `wl.lock`, `wl.manifest.json`, `WL*` diagnostic codes, `__wl_*`, and `data-wl-*` prefixes inherit this placeholder).

### 3.1 Surface Profiles and Canonical Rule

- **AI-Minimal Canonical Profile:** The sole canonical stored representation on disk **`[settled]`**. Formatters, VCS diffs, `wl check`, and `wl build` operate natively on this representation **`[settled]`**.
- **Human-Expanded Profile:** A deterministic, lossless AST presentation (`wl fmt --profile=expanded`, read-only editor virtual view) **`[settled]`**. It renders explicit element/block closers, multi-line `props (...)` blocks, one-attribute-per-line wrapping, and expanded CSS/JS whitespace without altering AST semantics **`[proposed]`**.
- **Single-Profile Rule:** Mixing expanded closers into minimal canonical source triggers canonical formatter normalization or syntax diagnostics **`[settled]`**.

### 3.2 Module Kinds, File Prologue, and Facet Ordering

Every source file is one module obeying a strict five-slot top-to-bottom facet order **`[settled]`**:

1. **Imports** (zero or more)
2. **Optional `props` / prologue directives** (markup modules only)
3. **Markup** (markup modules only)
4. **Optional `<style>` facet**
5. **Optional `<script>` facet**

To keep one uniform CST parser and eliminate per-kind grammar exceptions, all `.wl` modules retain `<style>...</style>` and `<script>...</script>` facet delimiters **`[proposed]`** (omitting `<script>` wrappers in utility/test modules is recorded as a minor §12.2 syntax alternative if needed). Out-of-order facets or empty modules emit `WL1001`; using facets disallowed for the module kind emits `WL1002` (or `WL1003` in `.test.wl` files) **`[proposed]`**.

| Module Kind | Filename Rule | Allowed Facets | Export & Naming Semantics |
|---|---|---|---|
| **Markup Component** | `<name>.wl` **`[provisional]`** | Imports, optional `props`/`#client-only`/`#no-fallthrough`, Markup, optional `<style>`, optional `<script>` | Exports **one public component** (no `export` statements in `<script>`; `WL2021`). Default name: normalized basename in PascalCase (`user_card.wl` -> `UserCard`); `badge/index.wl` -> `Badge`; project-root `index.wl` -> configured project PascalCase or `App` **`[settled]`** **`[proposed]`**. |
| **Page Component** | `pages/**/<name>.wl` or explicit build entry **`[settled]`** | Same as Markup Component | Compiled as a standalone static MPA route entry (`pages/index.wl` -> `IndexPage` / `/index.html`, non-importable as a library widget unless disambiguated in metadata; `pages/404.wl` -> `/404.html`). |
| **Utility Module** | `<name>.wl` containing only Imports + `<script>` **`[proposed]`** | Imports, `<script>` (no `props`, markup, or `<style>`) | Exports multiple named JS utilities, read-only shared `state`/`derived` stores, and mutators; optional module-lifetime `effect(...)` runs client-only under the D10 side-effect contract **`[settled]`**. |
| **Style Module** | `<name>.wl` containing only Imports + `<style>` **`[proposed]`** | Imports, `<style>` (no `props`, markup, or `<script>`) | Exports named scoped CSS class tokens (imported via `#css` for use in `class={token}`), scoped keyframes, and custom properties; `:global(...)` / `:global { ... }` rules apply on bare `#css` import **`[settled]`** **`[proposed]`**. |
| **Test Module** | `<name>.test.wl` **`[provisional]`** | Imports, `<script>` (`props`, markup, `<style>` rejected `WL1003`) | Script-only test suite importing modules under test + `std/test` **`[settled]`**. |

**Lexical Scope vs. Facet Order (`[proposed]`):**
- Step 1 (Imports) is in scope for `props` defaults, Markup, and `<script>`.
- Step 2 (`props`) is in scope for Markup and `<script>`, never `<style>`. Prop defaults may reference Step 1 Imports and **earlier** declared `props` only; they cannot reference Step 5 `<script>` locals, `state`, `derived`, or `effect` **`[settled]`** **`[proposed]`**.
- Step 3 (Markup) has read visibility to Imports, `props`, and top-level Step 5 `<script>` declarations (`const`, `let`, `function`, `state`, `derived`), hoisted cleanly in the compiler IR **`[settled]`**.

**Private Local Components (`[settled]` baseline / `[provisional]` slot):**
Per D2 and `plan.md` §8.3.4, reusable subcomponents are separate `.wl` files in the baseline; private local components inside the same markup file are **excluded** unless a future grammar/ownership prototype and `plan.md` §9 benchmark demonstrate net agent-cost savings over separate files + private `<script>` helpers **`[settled]`**.

### 3.3 Lexical Grammar, Tokens, Keywords, and Delimiters

- **Prologue Keywords (`[provisional]`):** `import`, `from`, `as`, `props`
- **Markup Directives (`[provisional]`):** `#if`, `#else if`, `#else`, `#for`, `of`, `by`, `#html`, `#client-only`, `#no-fallthrough`
- **Special Compiler-Handled Elements (`[proposed]`):** `<slot>`, `<fragment>`, `<head>`
- **Reserved `<script>` Primitives (`[settled]` / `[proposed]`):** `state`, `derived`, `effect`, `ref`
- **Compiler Intrinsics (`[provisional]`):** `scopedClass`, `globalClass` (explicit CSS scope helpers validated at compile time, §6.7; not implicit library globals)
- **Delimiters (`[provisional]`):**
  - Expression / attribute interpolation: `{` ... `}`
  - Object spread in opening tags: `{...expr}`
  - Facet blocks: `<style>` ... `</style>`, `<script>` ... `</script>`
  - Import facet selector: `#js`, `#css` (benchmark-gated spelling from D10)

### 3.4 Markup Syntax: Indentation-Only vs. Explicit Closing Tags

Both markup candidates parse into the identical Markup AST and remain **`[provisional]`** pending the §12.2 benchmark **`[settled]`**.

#### Candidate A: Indentation-Only Markup (Hypothesis) **`[provisional]`**
1. **Opening Tag Termination:** An opening tag `<tag ...>` ends at its unquoted closing `>` using JS-lexer-aware `{...}` balancing (ignoring `>` and `}` inside nested objects, strings, template literals, comments, and regex literals inside `{...}`). Multi-line attributes indent inside the opening tag until `>`.
2. **Void & Self-Closing Tags:** Self-closing `<Tag ... />`, `<slot ... />`, and the 13 standard HTML void tags (`area`, `base`, `br`, `col`, `embed`, `hr`, `img`, `input`, `link`, `meta`, `source`, `track`, `wbr`, plus deprecated legacy `param`) never accept child nodes; indented lines beneath them produce syntax error `WL1004`.
3. **Children, Inline Mixed Content & Dedent:** Inline content after `>` (`<h2>{title}`) closes at end-of-line. Multi-line children indent strictly deeper than the parent tag/directive (formatter normalizes to 2 spaces). Dedenting back to or left of the parent's column closes the parent cleanly. **Inline mixed content rule (benchmark-tested):** to express `<p>Hello <strong>{name}</strong>!` without violating the single-profile rule, Candidate A explicitly permits same-line balanced closing tags *solely* for inline elements opened inside a single-line text run (never spanning lines); otherwise authors use indented child lines plus `{" "}` spacing.
4. **Line-Start Disambiguation:** Inside markup, `<!--` begins an HTML comment, lines beginning with `<` open elements, lines beginning with `#` start directives, and all other indented lines (including `{expr}` at line start) are text/interpolation nodes. Literal leading `<` or `#` (including inside `<pre>` / `<textarea>`) is written as `&lt;` or `&#35;`.
5. **Facet Boundary:** Column-0 `<style>` and `<script>` end markup and retain explicit `</style>` / `</script>` closing tags **`[settled]`**. Arbitrary inline `<script>` or `<style>` tags inside component markup (including inside `<head>`) are compile-time diagnostics (`WL1005`) **`[proposed]`**.

#### Candidate B: Explicit Closing Tags (Automatic Baseline Fallback) **`[provisional]`**
- Standard HTML balanced closing tags (`</h2>`, `</Card>`) and explicit block closers (`</#if>`, `</#for>`). Indentation carries zero syntactic meaning and is normalized by `wl-fmt`.
- Under `plan.md` §9, Candidate B remains the baseline unless Candidate A passes all correctness, security, and accessibility gates and clears the §12.2 improvement threshold **`[settled]`**.

### 3.5 Whitespace and Context Semantics

Before grammar freeze, whitespace rules hold uniformly across both markup candidates **`[settled]`** **`[proposed]`**:

| Context | Semantics (`[proposed]`) |
|---|---|
| **Inline & Block Text** | Leading and trailing whitespace adjacent to element/block boundaries trims; internal whitespace and newline runs collapse to one ASCII space (`0x20`), matching HTML rendering. Explicit preserved spaces use `{" "}` or `&nbsp;`. |
| **Mixed Content** | In `<p>Hello <strong>{name}</strong>!`, space before `<strong>` and punctuation after `</strong>` preserve faithfully. Adjacent text/inline-tag lines inside one element join with a single collapsed space unless placed immediately adjacent on one line (`<strong>{a}</strong><span>{b}</span>`). |
| **Multi-line Attributes** | Free newlines and indentation inside `<Tag ... >` do not affect child indentation base column; child indentation measures against the tag's starting column. |
| **Control Flow (`#if`, `#for`)** | Directives emit zero wrapper DOM nodes and strip structural indentation; child whitespace inherits the enclosing element context. |
| **Preformatted & Raw Text** | Inside `<pre>` (including nested `<code>`) and `<textarea>`, source newlines and relative indentation beyond the element's child column (Candidate A) or tag inner content (Candidate B) preserve verbatim without whitespace collapsing. `<textarea>` permits static initial text only; dynamic content uses `value={expr}` rather than `{expr}` children. |
| **Tables** | Compiler validates direct parent-child structure (`<table>` -> `<thead>`/`<tbody>`/`<tfoot>`/`<tr>`/`<caption>`/`<colgroup>`; `<colgroup>` -> `<col>`; `<tbody>`/`<thead>`/`<tfoot>` -> `<tr>`; `<tr>` -> `<td>`/`<th>`) across slots/fragments; runtime builds DOM nodes directly inside parent table elements via `document.createElement` (never `innerHTML`), preventing browser foster-parenting corruption **`[settled]`**. |
| **SVG & MathML** | `<svg>` switches element construction to namespace `http://www.w3.org/2000/svg` (returning to HTML inside `<foreignObject>`); `<math>` switches to `http://www.w3.org/1998/Math/MathML`. Case-sensitive SVG tag/attribute names (`viewBox`, `linearGradient`, `preserveAspectRatio`) are preserved verbatim. |

### 3.6 Interpolation, Attributes, Events, Refs, Spread, and Raw HTML

- **Text Interpolation:** `{expr}` evaluates `expr`, renders `null`/`undefined` as empty text `""`, and coerces other values via `String(val)` using `textContent` / escaped text **`[proposed]`**.
- **Attributes (`[proposed]`):**
  - Static string: `class="btn"`
  - Dynamic expression: `disabled={isDisabled}`, `class={btnClass}` (no `{disabled}` attribute shorthand synonym per D4). `null`/`undefined` removes the attribute.
  - Static boolean presence: bare `disabled` sets attribute `disabled=""` (`true`).
  - **HTML Boolean vs. Enumerated / ARIA Attributes:** Native HTML boolean attributes (`disabled`, `hidden`, `checked`, `readonly`, `required`, `open`, `multiple`, `novalidate`, `autofocus`, `controls`, `loop`, `muted`, `playsinline`, `selected`, `inert`, `defer`, `async`, `allowfullscreen`, `formnovalidate`, `nomodule`, `reversed`, `ismap`) emit `""` (present) when truthy and remove the attribute when falsy. Enumerated / ARIA boolean-ish attributes (`aria-expanded`, `aria-hidden`, `aria-checked`, `aria-selected`, `aria-pressed`, `aria-disabled`, `aria-invalid`, `aria-modal`, `aria-busy`, `aria-current`, `draggable`, `spellcheck`, `contenteditable`, `data-*`) serialize booleans strictly as string `"true"` or `"false"` (never empty `""`).
  - **Single `class` / `style` Value Form:** Baseline `class` and `style` take string expressions only (CSS declaration string for `style`; no React-style `style={{}}` object or Vue array/object `class` synonyms per D4). Dynamic string composition uses standard JS template literals (`href={`/items/${id}`}`) so `{expr}` remains the single interpolation form.
- **Events (D4, D12):** Canonical lowercase `on<event>={handler}` (`onclick={save}`, `oninput={update}`). Compiles exclusively to `addEventListener("<event>", handler)` passing the native DOM `Event` object; never emits inline `on*` string attributes **`[settled]`**. Modifier suffixes (`.prevent`, `.stop`) are omitted per D4; handlers invoke `event.preventDefault()` directly **`[proposed]`**.
- **Refs (D6):** Declared via `const el = ref()` in `<script>` and bound via `ref={el}` on native DOM elements **`[proposed]`**.
- **Spread (D7):** `{...attrs}` inside an opening element or component tag **`[proposed]`**.
- **Raw HTML Escape (D6, D12):** `#html expr` renders unescaped HTML into a DOM anchor range; rejected inside `<head>`, `<textarea>`, `<title>`, `<option>`, `<svg>`, or `<math>` (`WL3010`), likewise rejecting `<iframe srcdoc={...}>` (`WL3010`). When Trusted Types are enforced, `expr` must already be a `TrustedHTML` instance produced by an author policy (the compiler never installs a permissive passthrough policy); non-literal inputs surface a static security lint warning **`[proposed]`**.
- **Client-Only Opt-In (D12):** `#client-only` prologue directive suppresses build-time prerendering for that component/page (§7.3) **`[proposed]`**.

### 3.7 Control Flow: Conditionals and Loops

Per D4, there is one conditional construct and one loop construct **`[settled]`**:

- **Conditional (`[provisional]`):**
  ```text
  #if status === "loading"
    <Spinner />
  #else if error
    <p class="err">{error}
  #else
    <Content />
  ```
- **Loop (`[provisional]`):**
  ```text
  #for item, idx of items by item.id
    <Row item={item} index={idx} />
  ```
  - Accepts **any JS iterable** (`Array`, `Set`, `Map.entries()`, generators, or `range(0, 3)` imported from `std/iter`) **`[settled]`**.
  - Optional `, idx` second binding avoids per-item wrapper allocations; optional `by <keyExpr>` sets item identity; filtering inside loops uses ordinary nested `#if` **`[settled]`** **`[proposed]`**.

### 3.8 Props and Slots

- **Props (`[settled]` / `[proposed]`):**
  ```text
  props title, count = 0, variant = "primary", onSave
  ```
  - Omitted default = required prop. Optional `#no-fallthrough` prologue directive (allowed with or without `props`) disables root attribute fallthrough (§5.2).
  - `class`, `style`, and JS reserved keywords (`for`, `default`, `function`, `return`, etc.) cannot be declared as prop names (`WL3011`); hyphenated HTML attributes (`data-*`, `aria-*`) are not JS identifiers and always fall through.
  - No source type annotations in canonical syntax **`[settled]`**.
- **Slots (`[settled]` / `[proposed]`):**
  - Declaration in child: `<slot />` (default) or `<slot name="header">Default Title</slot>` (named with fallback). Declaring the same slot name twice in one component emits `WL3004`.
  - Assignment in parent: unmarked children enter default slot; elements or wrapper-less `<fragment slot="header">` target named slots. Multiple assigned children for the same slot name concatenate in document order; `<fragment>` may also group siblings without `slot="..."`. Arbitrary attributes, events, `ref`, `class`, or `style` on `<slot>` or `<fragment>` emit `WL3004`.
  - Forwarding: `<slot name="actions" slot="footer" />` forwards this component's incoming `"actions"` slot lazily into the child's `"footer"` slot (`<slot slot="footer" />` forwards default into `"footer"`; `<slot name="actions" />` forwards `"actions"` into default).
  - Baseline has **no slot props/data** **`[settled]`**.

### 3.9 Imports, Exports, and Facet Selectors

- **Unified Named-Import Syntax (`[settled]` / `[proposed]`):**
  - Component import: `import {Card} from "./card"` or aliased `import {Card as InfoCard} from "./card"`. Compiler checks that `./card` is a Markup module whose public component name is `Card`. Default import syntax (`import Card from ...`) is excluded so D4's single import construct holds strictly **`[proposed]`**.
  - Utility import: `import {count, increment} from "./counter_store"` or explicit facet `import {formatDate} from "./utils#js"`.
  - Scoped CSS token import (Style module): `import {panel} from "./theme#css"` (binds the static scoped class token string `panel_<scopeId>`, accepted directly in `class={panel}` without triggering `WL6002`).
  - Bare side-effect / style import: `import "./reset#css"` or `import "./analytics"` **`[settled]`** **`[provisional]`**.
- **Exports:** Markup modules export their single public component implicitly by deterministic naming (named `export` in `<script>` emits `WL2021`); utility modules use standard ESM `export` (`export function`, `export const`, `export let ... = state(...)`); style modules export declared scoped class names, keyframes, and custom properties via `#css` **`[settled]`** **`[proposed]`**.

### 3.10 Comments, Trivia, and Illustrative Module Examples

Comments use `<!-- ... -->` in markup, `/* ... */` in `<style>`, and `// ...` / `/* ... */` in `<script>`, attached to CST/AST nodes as lossless trivia **`[settled]`** **`[proposed]`**.

**1. Markup Component — Canonical Minimal (Candidate A `[provisional]`):**
```text
import {Badge} from "./badge"
import {formatCount} from "./format"
props title, initial = 0

<!-- Card shell -->
<section class="card">
  <header>
    <h2>{title}
    <Badge count={count} />
  #if count > 0
    <p>{formatCount(count)}
  #else
    <p>Empty
  <button onclick={inc}>Increment

<style>
  .card { border: 1px solid #ccc; padding: 1rem; }
</style>
<script>
  let count = state(initial)
  function inc() { count += 1 }
</script>
```

**2. Markup Component — Human-Expanded Derived View (Same AST `[provisional]`):**
```text
import { Badge } from "./badge"
import { formatCount } from "./format"

props (
  title,
  initial = 0,
)

<!-- Card shell -->
<section class="card">
  <header>
    <h2>{title}</h2>
    <Badge count={count} />
  </header>
  #if count > 0
    <p>{formatCount(count)}</p>
  #else
    <p>Empty</p>
  </#if>
  <button onclick={inc}>Increment</button>
</section>

<style>
  .card {
    border: 1px solid #ccc;
    padding: 1rem;
  }
</style>

<script>
  let count = state(initial);

  function inc() {
    count += 1;
  }
</script>
```

**3. Utility Module — Shared Store (`counter_store.wl` `[provisional]`):**
```text
<script>
  export let count = state(0)
  export const doubled = derived(() => count * 2)

  export function increment(step = 1) {
    count += step
  }
</script>
```

**4. Style-Only Module (`theme.wl` `[provisional]`):**
```text
<style>
  .panel { background: #fff; border-radius: 6px; }
  :global(:root) { color-scheme: light; }
</style>
```

**5. Test Module (`card.test.wl` `[provisional]`):**
```text
import {render, fireEvent, expect, test} from "std/test"
import {Card} from "./card"

<script>
  test("increments count on click", async () => {
    const view = await render(Card, { title: "Demo", initial: 1 })
    await fireEvent.click(view.getByText("Increment"))
    expect(view.text()).toContain("2")
  })
</script>
```

---

## 4. Script Host Contract

### 4.1 Pinned ECMAScript Edition and Module Mode

- **Pinned Edition (`[provisional]`):** **ECMAScript 2024 (ES2024)** in strict **ESM module mode**, pinned formally after Prototype 1 passes **`[settled]`** **`[provisional]`**. ES2024 library features newer than the pinned browser floor (§7.4 — specifically resizable `ArrayBuffer` and `Atomics.waitAsync`) trigger `WL2016` unless feature-guarded.
- **Unmodified Parser Strategy (`[proposed]`):** Reactive primitives use syntactically valid ES2024 declaration/call syntax (`let x = state(init)`, `const y = derived(() => expr)`, `effect((signal) => ...)`, `const el = ref()`). This lets unmodified Rust JS parsers (`oxc` / `swc`) parse `<script>` directly with zero custom grammar forks, preserving exact spans, comments, and scope trees while matching D6's `"derived callbacks"` wording **`[proposed]`**.

### 4.2 Accepted vs. Rejected Syntax Matrix

| Construct / Syntax | Status | Compiler Behavior & Diagnostic |
|---|---|---|
| Standard ES2024 statements, expressions, classes, functions, async/await, destructuring, spread, optional chaining, nullish coalescing, iterators/generators, `BigInt`, private fields | **Accepted** **`[settled]`** **`[provisional]`** | Parsed and emitted cleanly under ES2024 strict ESM rules. |
| `state(...)`, `derived(...)`, `effect(...)`, `ref()` at top level of `<script>` | **Accepted** **`[settled]`** | Rewritten to reactive runtime IR (§4.3). |
| JSX syntax (`<Tag />` inside `<script>`) | **Rejected** **`[settled]`** | `WL2001`: markup is permitted only in the markup facet. |
| TypeScript syntax (`: Type`, `interface`, `type`, `enum`, `as`, `satisfies`, `!`) | **Rejected** **`[settled]`** | `WL2002`: canonical source omits type syntax; use optional JSDoc/sidecar metadata. |
| `with` statement | **Rejected** **`[settled]`** | `WL2003` (invalid in strict ESM). |
| Direct `eval(...)` | **Rejected** **`[settled]`** | `WL2004`: dynamic code generation unsupported. |
| Indirect/obfuscated `eval` (`(0, eval)`, `globalThis.eval`, `globalThis["eval"]`), `new Function`, `Function(...)`, `AsyncFunction`, `constructor.constructor` | **Rejected / Unsupported** **`[settled]`** | Statically detectable patterns emit `WL2005`; dynamic obfuscation falls outside static analysis, CSP, and tree-shaking contracts. |
| Non-standard decorators (outside pinned ES2024 edition) | **Rejected** **`[settled]`** | `WL2006`. |
| Dynamic `import(...)` | **Rejected** **`[settled]`** | `WL2007`: module graph must be statically analyzable. |
| `import.meta` | **Rejected** **`[settled]`** | `WL2008`. |
| Top-level `await` (in **all** modules: markup, utility, and test) | **Rejected** **`[settled]`** | `WL2009`: async work belongs inside `effect` or exported async functions. |
| Assignment/update to `props`, `ref` bindings, or imported bindings | **Rejected** **`[settled]`** | `WL2010` (`props`), `WL2011` (imports/refs). |
| CommonJS `require` / `module.exports` | **Rejected** **`[proposed]`** | `WL2012`: strict ESM only. |
| Nested `state`/`derived`/`effect`/`ref` inside functions, classes, blocks, loops, or conditionals | **Rejected** **`[settled]`** | `WL2013`: must appear at `<script>` top level. |
| Direct nested in-place mutation on `state` bindings (`arr.push(...)`, `obj.k = v`, `delete obj.k`, `arr[0] = v`) | **Rejected (static/dev)** **`[settled]`** | `WL2014`: replace the state binding with a new value (§5.4). |
| Top-level non-declarative statements (bare expression statements other than `effect(...)`, `if`, `for`, `while`, `try`, etc.) in Markup modules | **Rejected** **`[proposed]`** | `WL2015`: side effects in markup modules belong inside `effect()` or utility modules. |
| Beyond-baseline JS APIs without feature guard (§7.4) | **Rejected** **`[settled]`** | `WL2016`. |
| `export` statements inside Markup module `<script>` | **Rejected** **`[proposed]`** | `WL2021`: markup modules export one public component only (D2); place shared utilities in a utility module. |

### 4.3 Language-Owned Transformed Declarations

1. **`let x = state(init)`:** Must use `let` (using `const` emits `WL2017`). Reads rewrite to signal `.get()` inside reactive scopes/markup; direct assignments (`x = v`, `x += 1`, `x++`) rewrite to signal `.set(...)`.
2. **`const d = derived(() => expr)`:** Must use `const` (`let` emits `WL2018`). Reads rewrite to memo `.get()`. Compiler wraps synchronous execution in a dynamic tracking frame and rejects `async` callbacks or static `state` writes inside the callback (`WL2019`).
3. **`effect((signal) => ...)`:** Top-level expression statement only; binds an effect node to the component instance in markup modules (or to module lifetime in utility modules: skipped during prerender, started on client bootstrap when the module is retained under D10, and aborted/cleaned up on `pagehide` or test teardown). Declaring `"sideEffects": false` on a utility module that contains top-level `effect()` emits `WL8001`.
4. **`const r = ref()`:** Must use `const`; initialized to `null`, populated pre-effect by DOM codegen, read directly (`r`) without `.current`, reactive when read inside `effect()` (so conditional `#if` mount/unmount re-triggers dependent effects), direct JS assignment rejected (`WL2011`).
5. **Props & Imported Store Bindings:** Transformed into read-only getter accesses.
6. **Static ID/Selector Rewriting (`[provisional]`):** Static literal arguments to `document.getElementById("id")`, `document.querySelector("#id")`, `document.querySelectorAll("#id")`, `closest("#id")`, or `matches("#id")` within a markup module rewrite to the current component instance's scoped ID helper (`__wl_id(inst, "id")`) when per-instance IDs are active (§6.7). Calls inside utility modules or top-level helpers lacking a component instance emit `WL6003`.

### 4.4 Guaranteed Static Analyses vs. Non-Guarantees

- **Guaranteed Compiler Analyses (`[proposed]`):**
  1. Syntactic conformance against the pinned ES2024 ESM contract and rejected-construct rules.
  2. Complete lexical scope and binding resolution across imports, `props`, `state`, `derived`, `effect`, `ref`, markup expressions, and `#for` loop variables.
  3. Static detection of direct writes to `props`, `ref`, or imported bindings.
  4. Static detection of direct nested in-place mutations on `state` bindings (`arr.push(...)`, `obj.field = x`, `delete obj.k`, `arr[0] = v`).
  5. Static cycle detection in `props` defaults and direct `derived` expressions.
  6. Static placement verification for `state`/`derived`/`effect`/`ref` and rejection of non-declarative top-level statements (`WL2015`) in markup modules (initializer call purity inside `const`/`let`/`state`/`derived` declarations is **not** proven).
  7. Static required-prop, unknown-prop, statically spread object-literal (`{...{k: v}}`), and fallthrough-root validation.
  8. Static HTML/URL/IDREF/dynamic-class literal validation.
  9. Accurate UTF-8/UTF-16 spans, source maps, and explicit `sideEffects` metadata enforcement.
- **Explicit Non-Guarantees (`[settled]`):**
  1. Whole-program alias, escape, or indirect mutation tracking through arbitrary helper functions.
  2. Heuristic inference of side effects from arbitrary JS bodies (D10).
  3. Runtime-computed property keys, URL strings, selectors, or class strings (guarded by runtime sanitizers or disallowed statically).
  4. Program termination, infinite-loop proof, or whole-program type inference.

---

## 5. Semantics

### 5.1 Component Lifecycle, Instance Isolation, and Recursive Self-Reference

- Every rendered component tag instantiates an isolated runtime scope with private `props` getters, `state` cells, `derived` memos, `ref` slots, `effect` controllers, and instance IDs **`[settled]`**.
- Components expose **no lifecycle hooks** (`onMount`, `beforeUpdate`, `onDestroy`); setup runs synchronously at instantiation, post-DOM work runs in `effect()`, and teardown runs via `AbortSignal` and `effect` cleanup **`[settled]`**.
- **Recursive Self-Reference (D2, D7):** Component `<Tree>` may render `<Tree ... />` inside its own markup using its own deterministic public component name (even when callers alias it) without importing itself **`[settled]`**. Runtime depth tracking halts when the **same** component exceeds **256 active recursive frames** on the ancestor stack with structured diagnostic `WL5001` **`[proposed]`**.

### 5.2 Props Resolution, Defaults, Fallthrough, Merging, and Spread

- **Required vs. Defaulted:** Any prop without `= expr` is required; statically omitting it emits `WL3001`, and passing explicit `undefined` to a required prop at runtime triggers dev diagnostic `WL5008` (defaulted props fall back to their default when passed `undefined`, matching JS default parameters) **`[settled]`** **`[proposed]`**.
- **Evaluation Order:** Defaults execute per instance in strict left-to-right declaration order, seeing only imports and earlier declared props; forward/cyclic references emit `WL3002` **`[settled]`**.
- **Reactive Prop Propagation:** Caller prop bindings compile to reactive getter thunks (`() => expr`) passed into the child instance so child `derived`, markup, and `effect` reads react dynamically to parent state changes without recreating the child component instance **`[settled]`** **`[proposed]`**.
- **Attribute Fallthrough:**
  - Undeclared attributes and undeclared DOM event handlers (e.g., `onclick={fn}` when `onclick` is not declared in `props`) on `<Card data-id="1" onclick={fn} />` fall through onto `Card`'s **single root DOM element** (with event handlers attached via `addEventListener`) **`[settled]`**.
  - When `Card`'s single root is itself another component `<Inner />`, undeclared attributes chain through `<Inner />` unless `#no-fallthrough` is set. If `Card` has 0 roots, multiple roots, a `#if`/`#for` root, a `<fragment>` root, or a `<slot>` root, unknown caller attributes emit compile-time error `WL3003` **`[settled]`** **`[proposed]`**.
  - Explicit opt-out: adding `#no-fallthrough` in the `props` prologue suppresses fallthrough and rejects any unknown caller attributes with `WL3009` **`[proposed]`**.
- **`class` and `style` Merging:**
  - Caller `class` concatenates after root `class` (`"<rootClasses> <callerClasses>"`, trimming empty segments so no stray spaces appear) so neither module's scoped classes overwrite the other **`[settled]`** **`[proposed]`**.
  - Caller inline `style` appends after root `style` (`"<rootStyle>; <callerStyle>"`, stripping duplicate/trailing semicolons), giving caller overrides CSS inline precedence **`[settled]`** **`[proposed]`**.
  - Declared callback props (e.g., `props onclick`) bind strictly as props and never fall through as DOM event listeners **`[settled]`**.
- **Spread (`{...obj}`):** Evaluated strictly left-to-right alongside explicit attributes; later keys override earlier values except `class` and `style`, which merge cumulatively left-to-right. Static literal spreads undergo full compile-time prop/URL/fallthrough validation **`[settled]`** **`[proposed]`**.

### 5.3 Slots: Assignment, Fallback, Forwarding, and Absence of Slot Data

- **Lexical & CSS Scope:** Slotted markup evaluates in the **caller (parent)** lexical/reactive scope and keeps the caller's CSS scope markers while mounting into the child's `<slot>` anchor **`[settled]`**.
- **Assignment & Emptiness:**
  - Unmarked children fill default `<slot />`; elements or zero-wrapper `<fragment slot="name">` fill `<slot name="name">`. Targeting an undeclared slot name emits `WL3004` **`[proposed]`**.
  - `<slot>` fallback children render dynamically iff zero active non-empty DOM nodes are mounted in that slot (ignoring comment anchors and trimmed whitespace-only text) **`[settled]`** **`[proposed]`**.
- **Forwarding:** `<slot name="x" slot="y" />` inside a nested `<Inner>` forwards the outer caller's `x` slot content lazily into `Inner`'s `y` slot, preserving `Inner`'s fallback behavior whenever the outer caller passed nothing **`[settled]`**.
- **No Slot Props:** Baseline slots expose no child-to-parent scoped data arguments **`[settled]`**.

### 5.4 Reactivity Model: `state`, `derived`, Batching, and `Object.is` Equality

- **Equality (`[settled]`):** Both `state` setters and `derived` recomputations compare `Object.is(prev, next)`. Equal values short-circuit downstream updates.
- **Shallow State Rule (`[settled]`):** Mutating properties or array elements in place (`items.push(1)`, `user.name = "a"`) does not trigger updates; direct visible nested mutations emit compile diagnostic `WL2014`, and dev builds provisionally shallow-freeze (`Object.freeze`) **plain objects** (`Object.getPrototypeOf(v) === Object.prototype || null`) and regular `Array`s stored in `state` — skipping TypedArrays/`DataView` (where `Object.freeze` throws `TypeError`), `Map`/`Set`/`Date`, DOM nodes, and class instances with private fields — to surface accidental indirect mutations immediately **`[provisional]`**.
- **Three-Phase Microtask Batching (`[provisional]`):**
  1. Initial client mount runs Phase 2 (DOM & `ref` sync) and Phase 3 (initial `effect` queue) synchronously at the end of mount; subsequent synchronous `state` updates mark dependent `derived` and DOM/effect nodes dirty and schedule one `queueMicrotask` flush before paint.
  2. **Phase 1 (Pull `derived`):** Dirty `derived` nodes recompute topologically. Any `state` write inside a `derived` callback throws runtime diagnostic `WL5002` (static writes fail at compile time with `WL2019`) **`[settled]`** **`[proposed]`**. Static dependency cycles fail with `WL2020`; runtime cycles fail with `WL5002`.
  3. **Phase 2 (DOM & `ref` Sync):** Active text, attribute, controlled-form, `#if`, and `#for` DOM bindings reconcile in tree order; newly mounted `ref`s populate before Phase 3.
  4. **Phase 3 (`effect` Queue):** Prior dirty effects abort their previous `AbortSignal`, run synchronous cleanups, and invoke the updated effect callback.
  5. **Re-Entrancy Cap:** If effects trigger >100 flush cycles in one tick, both dev and prod builds abort the cycle and report structured diagnostic `WL5003` via `__wl_reportError` (preventing runaway tab hangs) **`[settled]`** **`[proposed]`**.

### 5.5 Effects and `AbortSignal` Async Contract

1. **Per-Run `AbortController` (`[settled]`):** Each invocation of `effect((signal) => ...)` creates a fresh `AbortController` and passes its `AbortSignal`.
2. **Pre-`await` Tracking Boundary (`[settled]`):** Dependency tracking activates upon entry to the synchronous callback and resets to `null` immediately when the synchronous frame returns (including at the first `await` suspension). Reads **before** the first `await` are tracked; reads **after** `await` are **not** implicitly tracked **`[settled]`**.
3. **Sync Cleanup vs. Async Cancellation (`[settled]`):**
   - A synchronous `effect` may return a cleanup function `() => void`, executed right after `abortController.abort()` on every re-run and unmount.
   - An `async` effect returns a `Promise` and therefore **cannot** return a synchronous cleanup function; resource cleanup and cancellation inside async effects use `signal.aborted` and `signal.addEventListener("abort", ...)` **`[settled]`**. Returning an invalid non-function/non-Promise value emits dev warning `WL5004` **`[proposed]`**.
4. **Stale Async Result Guard:** Authors check `if (signal.aborted) return;` after `await` before writing state, or pass `{ signal }` directly to APIs like `fetch` **`[settled]`**.

### 5.6 Refs and Conditional/Loop Timing

- **Initialization, Reactivity & Pre-Effect Guarantee:** `const el = ref()` begins at `null`, becomes the live DOM node synchronously after DOM insertion in Phase 2, and is guaranteed non-null before Phase 3 `effect` callbacks execute **`[settled]`** **`[proposed]`**. Reads of `el` inside `effect()` track reactively so conditional `#if` mounts/unmounts re-run dependent effects when `el` transitions `null <-> Node` **`[proposed]`**.
- **Native DOM & Slotted Elements Only:** `ref={el}` is valid on native HTML, SVG, and MathML elements (including elements authored inside `<slot>` content, where `el` binds to the caller's lifecycle if mounted and remains `null` if the child never renders the `<slot>`); attaching `ref` to a component tag or binding the same `ref` to two simultaneously mounted elements emits compile-time diagnostic `WL3005` **`[proposed]`**.
- **Conditional (`#if`) & Unmount Teardown:** When a conditional branch turns false or a component unmounts: (1) `AbortController.abort()` fires, (2) synchronous effect cleanups run **while `el` still references the live DOM node** (preserving DOM measurement/focus cleanup), and (3) DOM nodes detach and `el` resets synchronously to `null` (when `#if`/`#else` branches share a `ref`, the departing branch tears down and resets before the entering branch mounts and populates `el`) **`[proposed]`**.
- **Loop Scalar-Ref Ban:** Binding a component-level scalar `ref={itemEl}` inside `#for` is a compile-time diagnostic (`WL3006`) because multiple loop items would overwrite one variable; per-item refs belong inside an extracted `<Item />` subcomponent where each instance owns its own ref **`[proposed]`**.

### 5.7 Lists, Keys, and DOM Reconciliation Rules

Every item class follows one unified anchor-slice reconciliation model **`[proposed]`** **`[provisional]`**:

1. **Boundary Anchors (Unified with Hydration §7.3):** `#if` blocks emit `<!--i:<branchIdx>-->...<!--/i-->`, and `#for` blocks emit `<!--f:<count>-->` + per-item `<!--fi-->...<!--/fi-->` slices + `<!--/f-->` (with empty `<!---->` separators between adjacent dynamic text interpolations `{a}{b}` so HTML parsing never merges them into one `Text` node). Multi-node fragments, text nodes, and `<Component />` roots move and detach atomically with zero wrapper elements **`[proposed]`**.
2. **Static Lists:** Constant non-reactive iterables (`#for x of [1, 2, 3]`) compile under the same `#for` semantics while omitting reactive list-subscription allocations when no reactive binding is read **`[proposed]`**.
3. **Keyed Lists (`#for item, idx of list by keyExpr`):**
   - Keys are indexed in a JS `Map` (**`SameValueZero`** semantics, where `+0` and `-0` collide as the same key — distinct from `Object.is`). Primitives (`string`, `number`, `symbol`) and stable object identities work identically as keys; `NaN` keys or duplicate keys (including duplicate `null`/`undefined` keys) in one pass emit diagnostic `WL5005` **`[settled]`** **`[proposed]`**.
   - `item` and `idx` are **reactive per-item getter/signal cells**: when a keyed item's value object or index shifts on update/reorder, child props, text, and `derived` reads update in place without recreating the item's component instance **`[proposed]`**.
   - Reordering computes the Longest Increasing Subsequence (LIS) of surviving items and moves only misplaced `[itemStart, itemEnd]` slices, preserving component state, input focus, scroll offset, and CSS animations **`[settled]`** **`[proposed]`**.
4. **Unkeyed Lists (`#for item of list`):**
   - Uses strict **index identity (`0..N-1`)**: existing item scopes update reactively in place; tails append or unmount cleanly **`[settled]`**.
   - Using stateful components or interactive form controls inside an unkeyed `#for` emits compile-time warning `WL3007` advising a `by` key **`[proposed]`**.
5. **Namespace-Safe Construction:** All DOM elements inside loops/conditionals/slots are constructed via `document.createElement` / `createElementNS`, never `innerHTML`, guaranteeing valid `<table>`, `<svg>`, and `<math>` DOM structure **`[settled]`**.

### 5.8 Shared Stores: Read-Only Imports, Mutators, and Per-Page Lifetime

- **Defining Module (Utility Module):** Exports `export let x = state(init)`, `export const d = derived(() => ...)`, and mutator functions (`export function setX(v) { x = v }`) **`[settled]`**.
- **Importer Contract (`[settled]`):**
  - Importing `{ x, d, setX }` exposes **read-only live reactive bindings** matching ESM semantics.
  - Direct assignment (`x = 1`) in any importer fails at compile time (`WL2011`) and traps at runtime.
  - Mutation occurs exclusively through exported mutator functions owned by the defining module; exported `derived` bindings have no mutators.
- **Per-Page Lifetime:** Each prerendered static page and each client runtime page load receives isolated store instances with zero cross-page or cross-build leakage; client hydration initializes stores from serialized prerendered state **`[settled]`**.

### 5.9 Subtree Context Mechanism

Per D6 (`plan.md` §8.2), subtree context is required final-project scope and must specify whether it is a language construct or a library built on primitives **`[settled]`**:

- **Design Choice (`[proposed]`):** Implemented as standard library module **`std/context`** (`createContext(defaultValue)`, `provide(ctx, value)`, `inject(ctx)`) backed by two thin runtime instance hooks (`__wl_provide`, `__wl_inject`), rather than adding new language keywords.
- **Rationale:** Preserves Invariant 3 (minimal construct set) and Invariant 7 (libraries explicitly imported) while integrating seamlessly with `describe`.
- **Semantics (`[proposed]`):**
  - Both `provide(ctx, val)` and `inject(ctx)` execute synchronously during component setup (calling either inside `effect`, event handlers, or utility modules emits `WL5006`).
  - `inject(ctx)` walks logical **component parent pointers** (preserving logical ownership even across `<slot>` DOM trees) until hitting the nearest ancestor `provide` or returning `defaultValue`.
  - `provide(ctx, val)` binds `val` once at setup; reactive context passes a getter `() => value`, a `derived` accessor, or a read-only shared store reference.

### 5.10 Error Propagation and Direct DOM Escape Hatch

- **Structured Error Propagation (D6):** Uncaught render, `derived`, `effect`, or event-handler errors invoke `__wl_reportError({ code, moduleId, component, instanceId, spanId, phase, error })`, routing cleanly to dev overlays and `window.__wlOnError` in **both dev and prod** (falling back to `console.error` when no hook is registered — never swallowing failures silently). A throwing `effect` is isolated so remaining queued effects and cleanups still run **`[settled]`** **`[proposed]`**.
- **Direct DOM Escape Hatch (D6):** Imperative DOM manipulation via `ref` is permitted strictly inside `effect()` and event handlers **`[settled]`**. Statically mutating compiler-bound attributes on a ref node triggers dev warnings; third-party widgets mount onto an empty `<div ref={host}></div>` container **`[proposed]`**.

---

## 6. Compiler Architecture (Rust)

### 6.1 Workspace Package Layout and Stable Interfaces

Implemented as a single Cargo workspace **`[settled]`** **`[proposed]`**:

| Crate | Core Responsibility |
|---|---|
| `wl-diag` | Versioned diagnostic JSON schema, `WL1xxx–WL8xxx` registry, span mapping, terminal/JSON printers |
| `wl-syntax` | Profile-independent CST/AST lexer & parser with lossless comment/trivia attachment |
| `wl-fmt` | Canonical AI-minimal & human-expanded printers, bidirectional span index, round-trip verifier |
| `wl-js` | `JsHostAdapter` isolating `oxc`/`swc`, ES2024 host rules, `state`/`derived`/`effect`/`ref` rewrite, static checks |
| `wl-css` | CSS adapter (`lightningcss`), selector/`:where()`/at-rule scoping, static class/var extraction |
| `wl-resolve` | Logical path canonicalization, disk case verification, specifier lookup (`./`, `/`, bare), `wl.lock` loader |
| `wl-ir` | Module graph, prop/slot/fallthrough/cycle checks, declared `sideEffects` tree-shaker, lowered IR |
| `wl-scope` | Deterministic module/package `ScopeId` generator, `wl-scopes.lock` renames, ID/IDREF rewriting |
| `wl-prerender` | Isolated per-page JS sandbox, HTML-namespace head hoister/merger, escaped state serializer |
| `wl-codegen` | `CodegenTarget` trait, static MPA HTML/CSS/JS emitter, v3 source maps, embedded TS/ESM runtime |
| `wl-api` | Versioned compiler facade (`check`, `build`, `describe`, `format`, `expand`) consumed by CLI/LSP/test |
| `wl-cli` | Multi-platform CLI (`build`, `check`, `describe`, `fmt`, `expand`, `collapse`, `test`, `lsp`) |
| `wl-lsp` | Incremental LSP server + `wl-expanded://` virtual doc + inlay hints |
| `wl-test` | Two-tier test runner (Tier 1 JS/DOM + Tier 2 real browser) + JSON report emitter |

**Stable Versioned Interfaces (`plan.md` §7) (`[settled]` / `[proposed]`):**
```rust
// Versioned Compiler API boundary (wl-api)
pub trait CompilerApi {
    fn api_version(&self) -> SemVer;
    fn check(&self, req: CheckRequest) -> CheckResponse;
    fn build(&self, req: BuildRequest) -> BuildResponse;
    fn describe(&self, req: DescribeRequest) -> DescribeResponse;
    fn format(&self, req: FormatRequest) -> FormatResponse; // includes bidirectional SpanMap
}

// Import resolver seam (local FS now, external lockfile/registry packages in §10.4)
pub trait ModuleResolver {
    fn resolve(&self, from: &LogicalPath, spec: &str) -> Result<ResolvedModule, Diag>;
}

// Codegen target seam (D1: StaticMpaFrontendTarget only; server/SSR targets disabled & unimplemented)
pub trait CodegenTarget {
    fn target_id(&self) -> &'static str; // "web-static-mpa-v1"
    fn emit(&self, graph: &LoweredProgram, opts: &EmitOptions) -> Result<TargetArtifacts, Diag>;
}

// Runtime helper ABI contract (embedded TS/ESM runtime asset; version checked on hydration)
pub struct RuntimeAbiContract {
    pub abi_version: SemVer,
    pub entrypoints: &'static [&'static str], // state, derived, effect, mount, hydrate, reconcile, store, context, sanitizeUrl, reportError
}

// Generated module manifest contract (wl.manifest.json)
pub struct ModuleManifestRecord {
    pub schema_version: SemVer,
    pub module_id: String,
    pub scope_id: String,
    pub exports: ExportContracts,
}
```

### 6.2 JS and CSS Parser Evaluation

All JS and CSS AST work sits behind adapter traits (`wl-js`, `wl-css`) so parser upgrades never leak into `wl-ir` **`[settled]`** **`[proposed]`**:

| Candidate Crate | Edition & Syntax Coverage | Spans, Comments & Source Maps | Scope & Analysis | Provisional Ranking |
|---|---|---|---|---|
| **Oxc (`oxc_parser`, `oxc_semantic`, `oxc_codegen`)** | ES2024+, strict ESM, flags JSX/TS cleanly for rejection | UTF-8 byte spans, comment retention, v3 source maps | Built-in `SemanticBuilder` scope/binding tree | **#1 Candidate `[provisional]`** (low memory, high speed, clean Rust AST). |
| **SWC (`swc_ecma_parser`, `swc_ecma_transforms`)** | Full ES2024+, strict ESM | Byte spans + `Comments`, mature source map generator | `swc_ecma_visit` + hygiene resolver | **#2 Candidate `[provisional]`** (mature ecosystem, heavier compile footprint). |
| **Biome (`biome_js_parser`)** | Lossless CST, strong error recovery | Native full-trivia CST | Limited JS-to-JS transform/codegen ergonomics | Reference for CST trivia recovery; less suited for JS transform output. |

**CSS Parser (`wl-css`):** Evaluate **`lightningcss`** (preferred for native CSS Nesting, `:where()`, `@keyframes`, `@property`, `@layer`, and source maps) vs **`cssparser`** in Prototype 3 **`[provisional]`**.

### 6.3 AST, Trivia Preservation, and Lowered IR

- **`wl-syntax` CST/AST:** Stores profile-independent structural nodes (`Element`, `ControlIf`, `ControlFor`, `Slot`, `Text`, `Interp`) with exact byte offsets and attached `leading` / `trailing` / `inner` comment trivia, guaranteeing identical parse results from minimal and expanded text **`[settled]`** **`[proposed]`**.
- **`wl-ir` Lowered IR:** Attaches resolved `ModuleId`, `ScopeId`, validated prop/slot bindings, reactive dependency descriptors, pruned export lists, and deterministic hydration slots **`[proposed]`**.

### 6.4 Module Graph, Import Resolution, and Case-Sensitivity Enforcement

Three specifier kinds **`[settled]`**: relative (`./`, `../`), project-root (`/components/card`), and bare package (`ui/button`).

**Deterministic Resolution Algorithm (`[proposed]`):**
1. **Project Root:** Determined as the nearest ancestor directory containing `wl.config.json`, else `wl.pkg.json`, else `pages/`, else the explicit entry file's parent / current working directory.
2. **Facet Selector:** Parse and strip optional trailing `#js` or `#css` (any other `#<facet>` emits `WL4004`); validate selector legality against resolved module kind (`#js` on markup modules emits `WL4004` per D2).
3. **Specifier Precedence:**
   - Relative (`./`, `../`): bypasses aliases; normalizes `.`/`..` and rejects traversal outside project root (`WL4001`).
   - Project-root (`/`): resolves from project root (aliases apply only when explicitly prefixed as bare specifiers).
   - Bare specifiers (`ui/button`, `std/context`): resolved in order: `wl.config.json` `aliases` -> configured `libraryRoots` -> `wl.lock` packages (including `std/*`) via `wl.pkg.json` `"exports"` (`WL8003`).
4. **Extension / Index Lookup:** Probe exact path -> `<path>.wl` -> `<path>/index.wl`. If both `<path>.wl` and `<path>/index.wl` exist, fail with ambiguity error `WL4002`.
5. **Disk Case Verification (`[settled]`):** On Windows and macOS (case-insensitive filesystems), query actual directory entries via `std::fs::read_dir` and enforce byte-for-byte UTF-8 case equality; mismatch emits `WL4003` **`[proposed]`**.
6. **Non-Module Rejection (`[settled]`):** Importing `.json`, `.png`, `.svg`, or raw `.css` inside `<script>` emits `WL4004`; assets belong in markup/CSS attributes (§7.5).

### 6.5 Facet Selection, Side-Effect Contract, and Sound Tree-Shaking

- **Facet Selection (D10):** Importing a component (`import {Card} from "./card"`) pulls markup, scoped CSS, and JS dependencies; `#css` selects styles or named scoped CSS tokens (`import {panel} from "./theme#css"`); `#js` selects JS exports from utility modules **`[settled]`** **`[provisional]`**.
- **Tightened Sound Tree-Shaking Contract (`[settled]` + `[proposed]`):**
  - Side effects are **never inferred** from arbitrary JS ASTs **`[settled]`**.
  - **Markup modules:** Non-declarative top-level statements outside `state`/`derived`/`effect`/declarations are rejected (`WL2015`); component `effect()`s are per-instance runtime hooks, not module-load effects. Unused components are always pruned safely **`[settled]`** **`[proposed]`**.
  - **Utility and Style modules:**
    - Bare imports (`import "./analytics"` or `import "./reset#css"`) always retain the module's top-level effects/styles **`[settled]`** **`[proposed]`**.
    - Named utility exports are tree-shaken **only** when the module's package declares `"sideEffects": false` (or excludes the module from a `"sideEffects": [...]` effectful-glob list) in authored `wl.pkg.json` metadata. Modules lacking a purity declaration default safely to **effectful (`sideEffects: true`)** when imported so top-level effects are never silently lost **`[proposed]`** (see §13.4 #1). Declaring `"sideEffects": false` on a module containing top-level `effect()` emits `WL8001`; if a module explicitly declared side-effect-free runs an undeclared top-level effect inside JS code, that code may be pruned per contract **`[settled]`**.

### 6.6 Cycle Rules and Self-Recursion Exception

Cross-module import cycles (`A -> B -> A` across components or utilities) emit hard compile-time diagnostic `WL4005` listing the full cycle chain **`[settled]`**. A Markup component `<A>` rendering `<A />` in its own markup without importing itself is the single baseline exception, guarded at runtime by the 256-depth limit (§5.1) **`[settled]`**.

### 6.7 Automatic Universal Scoping, Per-Instance IDs, IDREFs, and CSS Policy

All mechanisms below remain **`[provisional]`** until passing Prototype 3 (§12.1) **`[settled]`**:

1. **Module, Component Origin, & JS Scope Isolation:**
   - Local modules: `<slug>_<hash6>` derived from normalized logical path + truncated SHA-256 (`ui_card_a4f91c`). Optional `wl-scopes.lock` preserves prior IDs across file moves/renames **`[settled]`** **`[proposed]`**.
   - External packages: derived strictly from `(packageName, packageVersion, packageContentDigest) + logicalSubpath` — never from local consumer filesystem paths **`[settled]`**. Multiple transitive versions of the same package receive distinct `ScopeId`s and therefore distinct isolated CSS scopes and shared-store instances.
   - **Origin Scope Retention & JS Isolation (`[settled]`):** Imported components retain their **origin `ScopeId`** on their own markup/CSS (`<Card />` receives `Card`'s `data-s-<cardScopeId>`), while caller fallthrough classes and caller slotted content retain the caller's `ScopeId`. JS locals remain module-scoped in ESM closures, and compiler-registered runtime keys (stores, hydration slots, debug names) are namespaced by `ScopeId`. Case/slug collisions trigger `WL4006` **`[settled]`**.
2. **CSS Selector & At-Rule Policy (`[provisional]`):**
   - `lightningcss` flattens CSS Nesting before scoping. Class selectors (`.btn`) rewrite to `.btn_<scopeId>`.
   - Element, universal, and attribute selectors (`p`, `*`, `[data-active]`) rewrite using zero-specificity `:where([data-s-<scopeId>])` inserted **before** pseudo-elements (`p:where([data-s-a4f91c])::before`, never `p::before:where(...)`) and applied recursively inside functional pseudo-classes (`:is()`, `:not()`, `:has()`, `:where()`), so scoping adds zero cascade specificity drift **`[proposed]`**. Compound `:global(...)` selectors leave inner selectors unscoped (`.card :global(.ext)` -> `.card_<scopeId> .ext`).
   - `@keyframes` names rewrite to `<name>_<scopeId>`, rewriting `animation` / `animation-name` declarations identically.
   - **CSS Custom Properties:** Locally declared `--gap` rewrites to `--gap_<scopeId>` along with matching `var(--gap)` references. `var(--other)` referencing a custom property not declared in the module emits `WL6005` unless explicitly written `:global(--other)` (making cross-component theming explicit rather than silently broken).
   - **Global At-Rules:** Three explicit global escape forms exist: `:global(<selector>)`, `:global(--prop)`, and `:global { <at-rule> }`. `@font-face`, `@property`, `@layer`, and `@import` outside `:global { ... }` emit `WL6001` (CSS `@import` of unbundled remote URLs is rejected unless explicitly opted in as external) **`[settled]`** **`[proposed]`**.
   - **Dynamic Class, Keyframe & Custom-Property Diagnostics (`[settled]`):**
     - `class={expr}` statically resolves string literals and conditional branches whose leaves are static literals (e.g., `isActive ? "btn active" : "btn"`), rewriting each local class token automatically.
     - Dynamic `class={expr}`, dynamic `animation-name`/keyframe values, or dynamic CSS custom-property names that cannot be statically resolved emit `WL6002` unless explicitly routed through compiler intrinsics `scopedClass(expr)` (maps static local class names; rejects unknown literal names) or `globalClass(expr)` (explicit unscoped opt-out — valid ES2024 call syntax rather than CSS `:global(...)` inside `{expr}`) **`[settled]`** **`[proposed]`**.
3. **Per-Instance IDs & IDREF Rewriting (`[provisional]`):**
   - Author `id="email"` rewrites to `s_<scopeId>_<instSeq>_email` using the deterministic prerender/hydration sequence (§7.3).
   - Rewrites single-ID attributes (`id`, `for`, `form`, `list`, `aria-activedescendant`, `aria-errormessage`), **space-separated multi-token IDREFS lists** (`aria-labelledby`, `aria-describedby`, `aria-controls`, `aria-owns`, `aria-details`, `aria-flowto`, `headers`, rewriting every whitespace-delimited ID token), same-document `#fragment` `href`s (excluding reserved HTML `#top`), SVG `url(#id)` references (`fill`, `stroke`, `clip-path`, `mask`, `filter`, `marker-start`, `marker-mid`, `marker-end`, and `<use href="#id">`), CSS `#id` selectors, and static `document.getElementById("...")` / `querySelector("#...")` / `querySelectorAll("#...")` / `closest("#...")` / `matches("#...")` calls within the component instance **`[settled]`** **`[proposed]`**.
   - Unresolved static IDREFs (including any missing token inside an IDREFS list or cross-component `#fragment` link) emit `WL6003` **`[settled]`**.
   - **D9 Contingency Fallback (`[settled]`):** If Prototype 3 uncovers *any* duplicate-ID or hydration divergence edge case under conditional mount, loop reorder, or async subtree hydration, author-written literal `id`s are removed from the baseline (tradeoff: manual same-document `#section` anchor links are no longer author-writable) and the compiler generates internal IDs solely for managed `for`/`aria-*`/ref pairs.

### 6.8 Code Generation and Versioned Embedded Runtime Asset

- **Readable Multi-Page Output:** Normal `wl build` emits formatted, unminified HTML, CSS, and ESM JS per route (e.g., `dist/index.html`, `dist/index.css`, `dist/index.js`; `dist/about/index.html`, `dist/about/index.css`, `dist/about/index.js`; optional semantics-preserving shared runtime/vendor chunks prefixed with `basePath`) plus v3 source maps and debug manifests on `--debug` **`[settled]`** **`[proposed]`**.
- **Embedded Runtime Asset (D14):** Reactive signals, scheduler, LIS reconciler, hydration walker, shared-store helpers, `std/context` hooks, URL sanitizer, and error reporter are authored and tested as TypeScript/ESM under `runtime/`, pre-compiled into a single versioned ESM bundle stamped with `RUNTIME_ABI_VERSION`, and embedded into `wl-codegen` via `include_str!` — never assembled from Rust format strings **`[settled]`**.

---

## 7. Output Architecture

### 7.1 Static-MPA Baseline, Routes, 404, and Layouts

- **Baseline Architecture:** Deployable static Multi-Page HTML needing zero server rewrite rules **`[settled]`**.
- **Conventions (`[settled]` / `[proposed]`):**
  - Explicit file build (`wl build src/app.wl`) -> `dist/index.html`.
  - Directory project convention: `pages/index.wl` -> `dist/index.html`, `pages/about.wl` -> `dist/about/index.html`, `pages/docs/start.wl` -> `dist/docs/start/index.html`, `pages/404.wl` -> `dist/404.html`.
  - Layouts are ordinary components imported and composed with `<slot>` by pages **`[settled]`**.
  - Dynamic bracket segments (`pages/[id].wl`) emit diagnostic `WL7001` in the static-MPA baseline **`[settled]`**.
  - **Optional Project Configuration (`wl.config.json`, `[proposed]`):** Strictly limited to entry selection (`entries`), logical path aliases (`aliases`), local folder library roots (`libraryRoots`), deployment `basePath` (e.g. `"/docs/"`), static assets directory (`publicDir`, default `"public/"`), document shell `lang`/`dir` (e.g. `"en"`, `"ltr"` — omitting `lang` emits an accessibility warning for WCAG / `axe-core`), and optional global `<base>`/CSP `<meta>` defaults **`[settled]`** **`[proposed]`**. Ordinary projects require no `wl.config.json` (Invariant 4) **`[settled]`**. Because emitted JS uses `<script type="module">`, local preview requires an HTTP static server rather than `file://`.

### 7.2 Document-Head Hoisting, Security Restrictions, and Merge Rules

Per D12 (`plan.md` §8.2), document head management is purely declarative and namespace-safe **`[settled]`**:

1. **Authored Container (`[proposed]`):** Pages, layouts, and components declare head metadata inside a `<head>` markup element containing only `<title>`, `<meta>`, `<link>`, and `<base>` elements (inline `<script>`/`<style>` emit `WL1005`, `#html` emits `WL3010`, and any other element inside `<head>` fails with `WL7002`).
2. **HTML-Namespace Filtering (`[settled]`):** Hoisting inspects only HTML-namespace `<head>` elements in the entry page's prerendered tree. `<title>` inside `<svg>` or `<math>` and any content inside `<template>` or `<noscript>` (valid inside body markup) are **strictly excluded** from hoisting **`[settled]`**. Bare `<meta>` or `<base>` outside `<head>`/`<svg>`/`<math>`/`<template>`/`<noscript>` emits `WL7003` **`[proposed]`**.
3. **Entry-Page / Config Authority (`[settled]`):** `<base>` and **all `<meta http-equiv>` directives** (matched ASCII case-insensitively, including `content-security-policy`, `refresh`, `default-style`, `content-type`, `x-ua-compatible`, `x-frame-options`, `set-cookie`) are permitted **only** in the entry page module or `wl.config.json`; emitting them from a layout or imported library component triggers `WL7004`. Non-pragma values (`X-Frame-Options`, `Set-Cookie`) emit a warning because browsers ignore them in `<meta>`, and `http-equiv="refresh"` `url=...` targets are checked by the URL policy (`WL7012`) **`[settled]`** **`[proposed]`**.
4. **Deterministic Preorder Merge Rules (`[proposed]`):**
   - Nodes are collected in deterministic preorder traversal with source tier `entryPage` (rank 3) > `layout` (rank 2) > `childComponent` (rank 1) > compiler shell defaults (`<meta charset="utf-8">`, `<meta name="viewport" content="width=device-width, initial-scale=1">`, rank 0).
   - **`<title>`:** Higher rank wins. Two distinct `<title>` strings at the same highest rank emit diagnostic `WL7005`; identical duplicates deduplicate cleanly; missing `<title>` emits an accessibility warning.
   - **`<meta>`:** Keyed ASCII case-insensitively by `(lower(name), lower(media))` | `(lower(property), lower(media))` | `(lower(http-equiv))` | `charset`. Higher rank / later duplicate key replaces earlier; conflicting unkeyed `<meta>` elements emit `WL7006`.
   - **`<link>`:** Deduplicated by canonical `(sorted-lower(rel), href, lower(media), lower(type), sizes, as, crossorigin, hreflang)`. Singleton `rel="canonical"` obeys the `<title>` single-winner precedence rule.
   - **`<base>`:** Maximum one per page (`WL7007` if >1); entry page or config only.
5. **Static vs. Reactive Head (`[proposed]`):** `<head>` elements are **build-time static** in baseline (D12). Build-time constant or static-literal-prop `{expr}` values (such as a layout receiving `<Layout title="About">`) evaluate once at prerender and freeze; reactive expressions referencing `state`, `derived`, or client data emit `WL7008` directing authors to update `document.title` inside a client `effect()`. Hydration never duplicates or mutates `<head>` tags.

### 7.3 Initial HTML Prerendering, Build Sandbox, State Serialization, and Hydration

- **Build-Time VM Sandbox (`[provisional]`):** Embedded JS sandbox (`rquickjs` vs `deno_core` V8 evaluated in Prototype 4, including QuickJS ES2024 parity) creates a **fresh VM isolate per entry page** with **no host FS/network access** and configurable CPU timeout and memory caps (exceeding limits fails with `WL7013`) so shared module stores never bleed across pages or hang builds **`[settled]`** **`[proposed]`**. Browser-only globals (`window`, `document`, `navigator`, `location`, `localStorage`, `fetch`, `requestAnimationFrame`) throw diagnostic traps (`WL7009`), and nondeterministic globals (`Date.now()`, `new Date()`, `Math.random()`, `crypto.randomUUID()`, `performance.now()`) trigger prerender diagnostics directing authors to `effect()` or `#client-only` **`[settled]`** **`[proposed]`**.
- **Effects During Prerender (`[settled]`):** Neither component `effect()`s nor utility module-lifetime `effect()`s run during prerender; only synchronous setup (`props`, `state`, `derived`, markup) executes **`[settled]`**.
- **Deterministic Hydration Alignment & Instance-ID Protocol (`[provisional]`):**
  1. During prerender, the runtime traverses the component tree in preorder, assigning each component instance a monotonic `instSeq` (`0, 1, 2, ...`) and recording its serialized initial `state` values into an ordered component-state vector, plus initialized shared stores keyed deterministically by `"<scopeId>::<exportName>"` (never by traversal index, preventing duplicate or misaligned store hydration).
  2. Emitted HTML stamps lightweight structural anchors unified with §5.7: `<!--c:0-->...<!--/c:0-->` around components, `<!--i:<branchIdx>-->...<!--/i-->` around `#if` blocks, `<!--f:<count>-->` + per-item `<!--fi-->...<!--/fi-->` slices + `<!--/f-->` around `#for` loops, and empty `<!---->` separators between adjacent dynamic text interpolations `{a}{b}`.
  3. On the client, the hydrator verifies `data-wl-abi` major.minor compatibility with `RUNTIME_ABI_VERSION`, walks the existing DOM anchors in exact preorder, pops the matching `instSeq` and state vector entry, hydrates shared stores by key, derives the **identical** per-instance IDs (`s_<scopeId>_<instSeq>_...`), binds event listeners without recreating DOM nodes, populates `ref`s, and flushes initial `effect()` queues **`[proposed]`**.
  4. Subsequent dynamic client mounts increment `nextInstSeq` monotonically starting from `prerenderedCount`, guaranteeing zero ID reuse across `#if` toggles, `#for` reorders, or recursive expansions **`[proposed]`**.
- **State Serialization & Security (`[settled]` / `[proposed]`):**
  - State serializes into `<script type="application/json" id="__wl_state" data-wl-abi="1.0">...</script>` (the `__wl_` prefix is reserved by the compiler), escaping `<` -> `\u003c`, `>` -> `\u003e`, `&` -> `\u0026`, `\u2028`, `\u2029` to prevent `</script>` injection.
  - **Non-Plain-JSON Types:** Raw `JSON.stringify` throws on `BigInt` and silently corrupts `Map`, `Set`, `Date`, `RegExp`, `NaN`, `±Infinity`, `-0`, and `undefined` (into `{}`, `null`, `0`, or dropped keys). Prerender therefore either rejects all non-plain-JSON values (`function`, `Symbol`, `BigInt`, `Map`, `Set`, `Date`, `RegExp`, `NaN`, `±Infinity`, `-0`, `undefined`, class instances, cyclic graphs) with `WL7010`, or adopts a passive tagged-JSON envelope decoded via `JSON.parse` + reviver with zero `eval` (gated in Prototype 4; zero silent corruption either way) **`[proposed]`** **`[provisional]`**.
  - **CSP & Trusted Types:** Because `__wl_state` is a passive `type="application/json"` data block parsed by external `.js` bundles, script execution works under strict `script-src 'self'` with zero `'unsafe-inline'` scripts and zero `'unsafe-eval'`. Inline `style="..."` attributes require `style-src-attr 'unsafe-inline'` (builds emitting no inline `style` attributes satisfy `style-src 'self'`). Under `require-trusted-types-for 'script'`, `#html` accepts only author-supplied `TrustedHTML` instances (never auto-wrapped by a compiler passthrough policy) **`[settled]`** **`[proposed]`**.
- **Hydration Mismatch Diagnostics (`[provisional]`):** Dev mode verifies element tag names, anchor markers, and child alignment during walk; divergence emits `WL5007` (component, node path, expected vs. actual) and safely client-replaces only the mismatched subtree **`[proposed]`**.
- **Client-Only Opt-In (`[settled]` / `[proposed]`):** Modules carrying `#client-only` skip prerender, emit an empty `<div data-wl-client="<id>"></div>` container, and trigger informational diagnostic `WL7011` documenting the **no-JS blank first paint and SEO indexing tradeoff** **`[settled]`**.

### 7.4 Browser/Runtime Baseline and Polyfill Policy

- **Baseline Target (`[provisional]`):** Web Platform Baseline **"Widely Available"** pinned at spec freeze. Reference floor aligning with ES2024 core syntax and relaxed CSS Nesting: **Chrome >= 120, Edge >= 120, Firefox >= 121, Safari >= 17.4** (released by March 2024, reaching the 30-month Widely Available threshold by September 2026 — supporting ES2024 `Object.groupBy`/`Map.groupBy`, `Promise.withResolvers`, RegExp `v` flag, `String.prototype.isWellFormed`/`toWellFormed`, relaxed CSS Nesting without `&`, `:where()`, CSS Custom Properties, `AbortController`/`AbortSignal`, `structuredClone`, `queueMicrotask`). ES2024 library features newer than this floor — **resizable `ArrayBuffer`** (Firefox 128) and **`Atomics.waitAsync`** (Firefox 145) — are outside baseline **`[settled]`** **`[provisional]`**.
- **Zero Polyfills (`[settled]`):** Compiler emits no polyfills; statically detectable JS/CSS APIs newer than the baseline without feature guards (`if ("..." in ...)` / `@supports`) emit `WL2016` / `WL6004` **`[settled]`** **`[proposed]`**.

### 7.5 Asset Resolution and Emission Rules

- **Element/Attribute Asset Context (`[settled]` / `[proposed]`):**
  - Bundled asset attributes: `img[src]`, `source[src|srcset]`, `video[src|poster]`, `audio[src]`, `track[src]`, `object[data]`, `link[rel=stylesheet|icon|preload|modulepreload][href|imagesrcset]`, SVG `image[href|xlink:href]`, and CSS `url(...)`.
  - **`srcset` / `imagesrcset` Multi-Candidate Parsing (`[proposed]`):** Static lists follow the **HTML spec `srcset` microsyntax** (never naive `split(",")`, because CDN query URLs and `data:` URLs contain commas), extracting each URL before its width/density descriptor (`1x`, `2x`, `800w`), resolving each candidate independently, and preserving descriptors verbatim.
  - **SVG `<use>` Disambiguation (`[proposed]`):** Same-document `<use href="#icon">` is an IDREF rewritten by `wl-scope` (§6.7), whereas `<use href="/sprites.svg#icon">` resolves `/sprites.svg` as a bundled asset while preserving `#icon`.
  - Navigation / metadata / endpoint URLs (`a[href]`, `area[href]`, `link[rel=canonical|alternate|prev|next][href]`, `form[action]`, `button[formaction]`, `input[formaction]`) are treated strictly as routes/endpoints, never bundled assets **`[settled]`**.
- **Resolution, `basePath`, & Emission:** Leading `/` resolves from project root (`public/` static pass-through supported cleanly, diagnosing collisions against emitted routes/assets); `./` and `../` resolve relative to the referring module's logical directory. Missing static relative assets fail compilation (`WL4007`). Configured `basePath` prefixes emitted root-relative route links and asset URLs deterministically; bundled assets emit under `dist/assets/<logical-subpath>` (optional content hashing under `plan.md` §8.3.6) with a deterministic MIME table **`[settled]`** **`[proposed]`**.

### 7.6 Controlled-Form Semantics

Native HTML controls + one-way state bindings + native events (no two-way binding sugar) **`[settled]`** **`[proposed]`**:

| Form Control | Exact Runtime Semantics (`[proposed]`) |
|---|---|
| **`<input type="text\|search\|email\|url\|password\|tel\|number">`** | `value={expr}` coerces `null`/`undefined` to `""` and synchronizes `el.value` iff `!Object.is(el.value, strVal)` AND `!isComposing`. Runtime attaches `compositionstart`/`compositionend` guards so IME candidates never corrupt composition buffers. Caret restoration (`selectionStart`/`selectionEnd` adjusted by count of preserved chars before the prior caret) runs **only** on types supporting selection APIs (`text`, `search`, `url`, `tel`, `password`) — never on `email`/`number` where browsers throw `InvalidStateError`. |
| **`<textarea>`** | `value={expr}` coerces `null`/`undefined` to `""` and binds `el.value` property directly (never inner text nodes post-mount) with identical IME composition and caret guards. |
| **`<select>` (single & `multiple`)** | Single matches `<option value>` cleanly; `multiple` binds array values onto matching `<option>.selected` flags. Selected state re-applies automatically after dynamic `<option>` children mount/reconcile inside `#if`/`#for`. |
| **`<input type="checkbox">`** | `checked={bool}` sets `.checked`; optional `indeterminate={bool}` sets `.indeterminate`. |
| **Radio Groups (`<input type="radio">`)** | Controlled via `name="group"` + `checked={selected === itemValue}` + `onchange`. |
| **`<input type="file">`** | Uncontrolled by web security rules; binding `value={...}` emits compile-time error `WL3008`. Files are read from `event.currentTarget.files` inside `onchange`. |
| **Submit, Reset & Validation** | `onsubmit` delegates directly to author handlers calling `event.preventDefault()`; `new FormData(form)` operates directly on rendered DOM; native `onreset` resets uncontrolled fields, runs author reset handlers, and re-applies controlled values on the following microtask if underlying `state` was not reset; `checkValidity()` / `reportValidity()` / `setCustomValidity()` pass through natively. |

### 7.7 Contextual Escaping, URL Policy, CSP, and Trusted Types

- **Contextual Encoders (`[settled]` / `[proposed]`):**
  1. **HTML Text & Attributes:** Client uses DOM `textContent` / `setAttribute`; prerender escapes `& < > " '` in text and **all** double-quoted attribute values including `style` and URLs (unquoted dynamic attributes are forbidden).
  2. **CSS Values:** Dynamic inline `style` values decode CSS hex escapes (`\6a`) and strip CSS comments (`/*...*/`) before checking `url(...)` schemes, and reject `;`, `{`, `}`, `expression(`, `-moz-binding`, `behavior:`, and disallowed `url(...)` schemes.
  3. **JSON State Script:** Escapes `< > & \u2028 \u2029` (§7.3).
  4. **Raw HTML (`#html` & `<iframe srcdoc>`):** Explicit dangerous sink (`<iframe srcdoc={...}>` rejected `WL3010`); `#html` passes `TrustedHTML` objects directly when Trusted Types are enforced without compiler auto-wrapping.
- **Full URL Policy (`[settled]` / `[proposed]`):**
  - Applies to `href`, `src`, `action`, `formaction`, `poster`, `cite`, `srcset`, `imagesrcset`, `object[data]`, `a[ping]` (space-separated list), `longdesc`, `meta[http-equiv="refresh"]` (`url=...`), SVG/MathML `href` and `xlink:href`, and CSS `url(...)`.
  - **De-obfuscation Normalization:** Decode HTML entities (in HTML context, bounded pass preventing double-encoding bypasses), strip ASCII C0 control characters (`0x00–0x1F`, including embedded `\t`, `\r`, `\n`), `0x7F`, and spaces, percent-decode the scheme prefix (bounded), and extract the scheme via the WHATWG URL parser (`new URL(norm, "https://wl.invalid/")`) rather than ad-hoc regexes.
  - **Allow-List:** Relative paths (`/`, `./`, `../`, `#fragment`), `http:`, `https:`, `mailto:`, `tel:`, `sms:`, plus `blob:` strictly on media/download attributes (`img[src]`, `video[src]`, `audio[src]`, `a[download][href]`).
  - **Strict `data:` Rule:** `data:text/html`, `data:application/*`, and active `data:image/svg+xml` are **rejected**; only passive raster `data:image/(png|jpeg|webp|gif|avif)` is accepted on image/media attributes (`img[src]`, `source[srcset]`, CSS `url()`).
  - **Rejection Action:** `javascript:`, `vbscript:`, `data:text/html`, and unrecognized schemes emit compile-time error `WL7012` when static. When dynamic, emit a runtime diagnostic and sanitize: `href` -> `"about:blank"`; `src`/`poster`/`action`/`formaction`/`data`/`url()` -> `""` (attribute omitted); `srcset`/`imagesrcset`/`ping` -> drop offending candidate(s).
- **CSP & Trusted Types Assumptions:** Generated builds require zero `'unsafe-inline'` scripts, zero `'unsafe-eval'`, and zero implicit `innerHTML` sinks, supporting `script-src 'self'` and `require-trusted-types-for 'script'` (with `style-src-attr 'unsafe-inline'` documented when inline `style` attributes are emitted) **`[settled]`** **`[proposed]`**.

---

## 8. Human-Expanded Form

### 8.1 Formal Definition of Lossless Equivalence

Lossless equivalence between canonical minimal source $S_{\min}$ and human-expanded presentation $S_{\exp}$ enforces four invariants **`[settled]`** **`[proposed]`**:
1. **AST & Output Identity:** $\text{Parse}(S_{\min}) \equiv \text{Parse}(S_{\exp}) \equiv A$, yielding identical lowered IR and generated HTML/CSS/JS.
2. **Comment/Trivia Preservation:** Every comment attaches deterministically (`leading`, `trailing`, `inner`) to an AST node and round-trips identically across `collapse(expand(S)) == canonicalFormat(S)`.
3. **Bidirectional Span Mapping:** `wl-fmt` builds a monotonic span map $([a_i, b_i]_{\min} \leftrightarrow [c_i, d_i]_{\exp})$ preserving accurate diagnostic positions, hover targets, and go-to-definition offsets across both views.
4. **Canonical Whitespace Normalization & Hint Separation:** Whitespace normalization is expected non-semantic formatting (`[settled]`). Optional manifest type/contract metadata displays via **LSP Inlay Hints**, never inserted as synthetic comments into $S_{\exp}$ **`[proposed]`**.

### 8.2 Guaranteed Baseline: Read-Only View and CLI Conversion

Guaranteed in the complete final project **`[settled]`**:
- **Read-Only Editor View:** LSP exposes `wl-expanded://<logical-path>` displaying live $S_{\exp}$ synced with the open canonical file (falling back to the last valid AST or error-recovery CST with diagnostics while typing invalid syntax), including remapped diagnostics and navigation **`[settled]`** **`[proposed]`**.
- **Explicit Whole-File / Project Conversion:** `wl fmt --profile=expanded`, `wl expand <path>` (writes to stdout or `--out` by default so repository files stay canonical minimal unless `--in-place` is passed explicitly), and `wl collapse <path>` convert cleanly between profiles; persisted repository files validate as canonical minimal **`[settled]`** **`[proposed]`**.

### 8.3 Prototype-Gated Extension: Editable Virtual Document

Whether an **editable** virtual-document expanded view (live-editing $S_{\exp}$ and auto-collapsing to $S_{\min}$ on save) becomes a committed deliverable is both a **`[user decision]`** (`plan.md` §8.1) and **`[provisional]`** pending Prototype 5 (§12.1) proving real-time partial-parse diagnostic remapping, undo-stack stability, cursor retention, and 100% trivia safety **`[settled]`**.

---

## 9. Tooling Contracts

### 9.1 CLI Command Surface and Debug Mode

Multi-platform `wl` binary (`wl-cli`) **`[settled]`** **`[proposed]`**:
- `wl build [entry] [--out dir] [--debug] [--json]` — Static-MPA build (includes prerender execution and checks `WL7009`, `WL7010`, `WL7013`, and dynamic `<head>` merges); `--debug` emits unminified files, v3 source maps, and `dist/debug-manifest.json`.
- `wl check [paths...] [--json]` — Fast syntax, module graph, scoping, and static security checks without codegen/prerender (does **not** execute JS setup, so prerender-only checks require `wl build`).
- `wl describe <specifier> [symbol] [--json]` — Compact API discovery JSON (§9.4).
- `wl fmt [--profile=minimal|expanded] [--check] [paths...]` — Deterministic formatter.
- `wl expand <paths...> [--out dir]` / `wl collapse <paths...>` — Profile conversion (`expand` avoids mutating canonical repo files in place).
- `wl test [paths...] [--tier=unit|browser|all] [--json]` — Two-tier test runner (§9.8).
- `wl lsp` — Stdio LSP server.
- *(Stage 13 conditional)* `wl install` — Lockfile-pinned package installation under §10.5 Option C (`[user decision]` for registry ownership).

### 9.2 Formatter and Round-Trip Verification

`wl-fmt` guarantees deterministic canonical emission and continuous property-test verification across 10,000+ generated ASTs: $\text{format}_{\min}(\text{parse}_{\exp}(\text{format}_{\exp}(A))) \equiv \text{format}_{\min}(A)$ with zero dropped comments **`[settled]`** **`[proposed]`**.

### 9.3 Minimum LSP Capabilities

Guaranteed baseline LSP capabilities (`wl-lsp`) **`[settled]`** **`[proposed]`**:
- `textDocument/publishDiagnostics` (structured codes + span remapping + quick fixes)
- `textDocument/hover` (prop contracts, `describe` info, scoped CSS info)
- `textDocument/definition` & `textDocument/references` (cross-module symbols, props, scoped classes)
- `textDocument/completion` (HTML tags, imported components, keywords/directives including `props`/`state`/`derived`/`effect`/`ref`/`#if`/`#for`/`#html`/`#client-only`/`#no-fallthrough`, props, attributes, specifiers, `#js`/`#css` facets, local CSS classes)
- `textDocument/formatting` (canonical profile)
- `textDocument/semanticTokens/full`
- `textDocument/rename` (local `<script>` symbols, import aliases, module CSS classes, and component props via workspace edits across importing callers)
- Custom read-only virtual view (`wl/expandedContent`) + `textDocument/inlayHint` for optional contracts.

### 9.4 `describe` Normative Schema and Optional Contract Enrichment (D15)

`wl describe <specifier> [symbol] --json` returns compact versioned JSON (`schemaVersion: "1.0.0"`). Every contract value kind reports either an exact known kind (`"string"`, `"number"`, `"boolean"`, `"function"`, `"array"`, `"object"`) or explicitly `"unknown"` — never guessed **`[settled]`** **`[proposed]`**.

- **Contract Enrichment Precedence (`[settled]` / `[proposed]`):**
  1. Static literal / default value inference (`initial = 0` -> `"number"`).
  2. Optional JSDoc annotations in `<script>` (`@param`, `@returns`, `@prop`) — parsed non-semantically without altering ES2024 compilation.
  3. Optional sidecar contract file (`<module>.contracts.json` or `wl.pkg.json` `"contracts"`), overriding JSDoc/defaults for library authors. Unannotated exports fall back strictly to `"unknown"`.
- **Symbol-Filtered Output (`wl describe ./counter_store increment --json`):** When `[symbol]` is supplied, `"exports.utilities"` filters down to just the requested symbol (`increment`) alongside module metadata (`moduleId`, `kind`, `sideEffects`), keeping context reads minimal **`[settled]`** **`[proposed]`**.

**Example A — Markup Component (`wl describe ./card --json`):**
*(Line/col fields are 1-based; `col` counts UTF-16 code units, matching §9.5; LSP translates to 0-based UTF-16.)*
```json
{
  "schemaVersion": "1.0.0",
  "moduleId": "src/components/card.wl",
  "scopeId": "src_components_card_a4f91c",
  "kind": "markup",
  "facets": ["markup", "style", "script"],
  "sideEffects": false,
  "dependencies": ["src/components/badge.wl", "src/utils/format.wl"],
  "sourceLocation": { "file": "src/components/card.wl", "line": 1, "col": 1 },
  "exports": {
    "publicComponent": {
      "name": "Card",
      "clientOnly": false,
      "fallthroughRoot": "single_element",
      "props": [
        { "name": "title", "required": true, "default": null, "kind": "unknown" },
        { "name": "initial", "required": false, "default": "0", "kind": "number" }
      ],
      "callbacks": [],
      "slots": [
        { "name": "default", "hasFallback": false }
      ]
    },
    "utilities": []
  }
}
```

**Example B — Utility / Shared Store (`wl describe ./counter_store --json`):**
*(Defaults to `"sideEffects": true` unless declared pure in `wl.pkg.json`; see §6.5.)*
```json
{
  "schemaVersion": "1.0.0",
  "moduleId": "src/stores/counter_store.wl",
  "scopeId": "src_stores_counter_store_7c2e19",
  "kind": "utility",
  "facets": ["script"],
  "sideEffects": true,
  "dependencies": [],
  "sourceLocation": { "file": "src/stores/counter_store.wl", "line": 1, "col": 1 },
  "exports": {
    "publicComponent": null,
    "utilities": [
      { "name": "count", "exportKind": "state_readonly", "kind": "number" },
      { "name": "doubled", "exportKind": "derived_readonly", "kind": "number" },
      {
        "name": "increment",
        "exportKind": "function",
        "params": [{ "name": "step", "required": false, "default": "1", "kind": "number" }],
        "returnKind": "unknown"
      }
    ]
  }
}
```

### 9.5 Diagnostic JSON Schema and Code Taxonomy

**Stable Code Ranges (`[proposed]`):**
- `WL1xxx`: Lexical, syntax, facet ordering, profile-mixing, void-tag children (`WL1004`), inline `<script>`/`<style>` in markup (`WL1005`), test-module facet errors (`WL1003`)
- `WL2xxx`: ES2024 script host contract (`eval`/`Function`/JSX/TS/TLA/`import()`), nested state mutation (`WL2014`), markup top-level statements (`WL2015`), beyond-baseline JS APIs (`WL2016`), reactivity placement/cycles (`WL2017–WL2020`), `export` in markup (`WL2021`)
- `WL3xxx`: Props, defaults, fallthrough roots, slots, refs, `#html`/`<iframe srcdoc>` (`WL3010`), controlled file inputs (`WL3008`), reserved prop names (`WL3011`)
- `WL4xxx`: Module resolution, ambiguity, case-sensitivity mismatches, non-module imports/invalid facets (`WL4004`), import cycles (`WL4005`), scope collisions (`WL4006`), missing assets (`WL4007`)
- `WL5xxx`: Runtime/hydration errors (`WL5001` recursion depth, `WL5002` derived write/cycle, `WL5003` effect loop, `WL5004` invalid effect return, `WL5005` duplicate/`NaN` key, `WL5006` context outside setup, `WL5007` hydration mismatch, `WL5008` required prop passed `undefined`)
- `WL6xxx`: CSS scoping, global at-rules (`WL6001`), dynamic class/keyframe/custom-property values (`WL6002`), unresolved IDREFs/instance-less selector calls (`WL6003`), beyond-baseline CSS (`WL6004`), undeclared `var(--x)` (`WL6005`)
- `WL7xxx`: Static-MPA route restrictions (`WL7001`), `<head>` non-metadata elements (`WL7002`), bare `<meta>`/`<base>` (`WL7003`), entry-only `<base>`/`http-equiv` (`WL7004`), merge conflicts (`WL7005–WL7007`), reactive `<head>` (`WL7008`), prerender globals/nondeterminism (`WL7009`), state serialization (`WL7010`), `#client-only` info (`WL7011`), URL policy (`WL7012`), prerender timeout/memory cap (`WL7013`)
- `WL8xxx`: Package manifest/lockfile validation and test runner failures (`WL8001` missing mandatory `sideEffects` in `wl.pkg.json` or pure-declared module containing top-level `effect()`, `WL8002` `wl.lock` integrity/version mismatch, `WL8003` unexported bare-specifier subpath blocked by `"exports"`, `WL8004` test-runner discovery or timeout error)

**Schema (`schemaVersion: "1.0.0"`):**
*(Line/col values are 1-based with `col` counted in UTF-16 code units; `byteStart`/`byteEnd` are 0-based UTF-8 byte offsets, end-exclusive.)*
```json
{
  "schemaVersion": "1.0.0",
  "code": "WL2011",
  "severity": "error",
  "profile": "minimal",
  "span": {
    "file": "src/pages/index.wl",
    "startLine": 12, "startCol": 3, "endLine": 12, "endCol": 12,
    "byteStart": 214, "byteEnd": 223
  },
  "message": "Cannot assign directly to imported store binding 'count'.",
  "expectedForm": "Invoke an exported mutator function from './counter_store' (e.g., increment()).",
  "suggestedFix": {
    "applicability": "manual",
    "edits": []
  }
}
```

### 9.6 Debug-Output Manifest Schema

Emitted by `wl build --debug` as `dist/debug-manifest.json` (`schemaVersion: "1.0.0"`) **`[settled]`** **`[proposed]`**:
```json
{
  "schemaVersion": "1.0.0",
  "compilerVersion": "0.1.0",
  "runtimeAbiVersion": "1.0.0",
  "entries": [
    { "route": "/", "source": "pages/index.wl", "html": "index.html", "css": "index.css", "js": "index.js" }
  ],
  "modules": {
    "src/components/card.wl": {
      "scopeId": "src_components_card_a4f91c",
      "cssClassMap": { "card": "card_src_components_card_a4f91c" },
      "keyframeMap": {},
      "idMap": { "email": "s_src_components_card_a4f91c_<instSeq>_email" },
      "prunedExports": [],
      "dependencies": ["src/components/badge.wl"]
    }
  }
}
```

### 9.7 Editor Integration (VS Code First)

Thin LSP consumers in dedicated client repos **`[settled]`**. `vscode-wl` ships first with TextMate highlighting, `wl lsp` stdio client, `wl-expanded://` virtual view provider, and VS Code Test Explorer integration over `wl test --json`; Neovim, Zed, and JetBrains clients follow without duplicating compiler logic **`[settled]`** **`[proposed]`**.

### 9.8 Two-Tier Test Runner Architecture

Test modules (`*.test.wl`) use script-only structure importing SUT modules + `std/test` **`[settled]`** **`[provisional]`**:

- **Tier 1 — Fast JS/DOM Engine (`[provisional]`):** Runs pure unit logic, signals, async cancellation, shared stores, and structural component rendering. Because `happy-dom` and `linkedom` are JS/npm libraries, the Rust `wl-test` orchestrator spawns a pooled Node/Bun/Deno worker subprocess (or evaluates a Rust-native DOM alternative in Prototype 6) communicating over length-prefixed JSON stdio.
- **Tier 2 — Real-Browser Engine (`[provisional]`):** Runs browser-tagged specs (`test.browser(...)`) via either a Playwright subprocess or a direct Rust WebDriver BiDi WebSocket client against headless Chromium, Firefox, and WebKit for controlled-form IME/caret, focus/keyboard navigation, CSS cascade/layout, real hydration, and automated `axe-core` accessibility gates **`[settled]`** **`[provisional]`**.
- **Test JSON Output (`schemaVersion: "1.0.0"`):**
  `{ "schemaVersion": "1.0.0", "summary": { "passed": 12, "failed": 0, "skipped": 0, "durationMs": 418 }, "results": [{ "file": "card.test.wl", "name": "increments count on click", "tier": "unit", "status": "passed", "durationMs": 14, "error": null }] }` **`[proposed]`**.

---

## 10. Libraries and Packages

### 10.1 Core vs. Library Boundary

- **Core owns ONLY:** Component/module structure, `props`, `<slot>`, `#if`, `#for`, `#html`, `#client-only`, `#no-fallthrough`, `<head>`, `state`, `derived`, `effect`, `ref`, imports, scoping, prerender/hydration, and raw browser APIs **`[settled]`** **`[proposed]`**.
- **Explicitly Imported Libraries own:** `std/iter` (`range`, `entries`), `std/context`, `std/test`, `std/a11y`, and UI primitive packages (e.g., placeholder `ui/*` / `@wl/ui/*`) **`[settled]`** **`[proposed]`**.

### 10.2 Generated vs. Authored Manifest Authority

| Artifact | Authority | Normative Fields (`[settled]` / `[proposed]`) |
|---|---|---|
| **`wl.manifest.json`** | **Compiler-generated; never hand-edited** **`[settled]`** | `schemaVersion`, `contentDigest`, module list, `scopeId`, `kind`, `facets`, public component props/callbacks/slots, utility exports, resolved dependencies, package digest. |
| **`wl.pkg.json`** | **Author-owned package metadata** (only required for published/external packages or opting local modules into `"sideEffects": false`) **`[settled]`** **`[proposed]`** | Required: `name`, `version`, `sideEffects` (`false`, `true`, or `string[]` listing effectful module globs), `exports` subpath map (`license` required for published/external packages; optional locally). Optional: `componentNames` (disambiguating `index` collisions), `contracts` (optional JSDoc/sidecar pointer). |
| **`wl.lock`** | **Resolver-generated lockfile** **`[proposed]`** | `lockVersion`, nested per-parent resolved `{ name, version, sourceUrl, integritySha256, scopeSeed, dependencies }` graph enabling multi-version coexistence and deterministic builds. |

### 10.3 First-Party Standard Libraries and Discovery

Every `std/*` module ships pre-indexed with `wl.manifest.json` so `wl describe std/context --json` supplies complete compact API specs without reading library source files **`[settled]`** **`[proposed]`**.

### 10.4 Package Consumption Format, Resolver, and Versioning Contract

Package consumption is **required final-project scope** **`[settled]`**. Bare specifiers (`pkg/button`) resolve strictly via `wl.pkg.json` `"exports"` (blocking private internal subpaths with `WL8003`), require explicit `sideEffects` (`WL8001`), enforce SemVer compatibility and disk case-sensitivity, pin SHA-256 integrity via nested `wl.lock` entries (`WL8002` on mismatch), and inject `(packageName, version, integritySha256)` into `wl-scope` so multiple transitive package versions coexist with zero CSS/ID collision (note: distinct versions of a store package yield distinct isolated shared-store instances) **`[settled]`** **`[proposed]`**.

### 10.5 Registry and Package-Manager Ownership Options

Owning a central registry/package manager is a **`[user decision]`** (last in dependency order under `plan.md` §6/`plan.md` §8.1) **`[settled]`**:
- **Option A — Reuse npm Registry + Tarballs:** Minimal infrastructure; inherits legacy npm naming/bundle noise.
- **Option B — Fully Owned Dedicated Registry + CLI Manager:** Clean manifest enforcement (`sideEffects`, `wl.manifest.json`); high operational, security, and hosting burden.
- **Option C — Open Consumption Format First (Recommended Default):** Specify `wl.pkg.json` + `wl.lock` consuming local paths, Git, HTTPS tarballs, and npm registries via `wl install`, keeping an owned central registry optional at Stage 13 **`[user decision]`**.

---

## 11. Repository and Implementation Plan

### 11.1 Core Repository vs. Editor Repositories

- **Core Monorepo (`wl-core`):** Cargo workspace (`crates/*`), TypeScript/ESM runtime (`runtime/`), versioned JSON schemas (`schemas/`), security corpora (`tests/security/`), executable example corpus (`examples/`), and Python benchmark/automation scripts (`scripts/`) **`[settled]`**.
- **Editor Repositories:** Separate repos (`vscode-wl`, `neovim-wl`, `zed-wl`) pinned to stable `wl lsp` / `wl-cli` schema versions **`[settled]`**.

### 11.2 Cross-Artifact Schema and ABI Versioning

| Interface Boundary | Version Field / Constant | Compatibility Policy (`[settled]` / `[proposed]`) |
|---|---|---|
| Compiler API (`wl-api`) | `compilerApiVersion` (SemVer) | Major bump on breaking struct/trait changes. |
| Manifest (`wl.manifest.json`, `wl.pkg.json`) | `schemaVersion` (`"1.0.0"`) | Strict major check; minor fields additive-only. |
| `describe` / Diagnostic / Debug / Test JSON | `schemaVersion` (`"1.0.0"`) | Additive minor fields; tools reject unsupported major versions. |
| Runtime Asset (`runtime/`) | `RUNTIME_ABI_VERSION` | Hydration asserts exact major.minor match against `data-wl-abi` on `#__wl_state` (§7.3). |
| LSP Custom Requests | `wlLspExtVersion` | Capability-negotiated during `initialize`. |

### 11.3 Complete-Project Dependency-Ordered Implementation Sequence

All 13 stages ship in the complete final project; sequencing tracks technical dependencies only, **never an MVP cut** **`[settled]`**:

1. **Draft Candidate AST Profiles & Executable Example Corpus** (both markup candidates, minimal + expanded).
2. **Execute Gated Prototypes 1–6** (§12.1) and verify pass/fail criteria.
3. **Execute `plan.md` §9 Pre-Registered Agent Benchmark** (§12.2) across >=3 model families and freeze grammar.
4. **Implement `wl-syntax`, `wl-fmt` (minimal + expanded + property round-trip tests), and `wl-diag`**.
5. **Implement `wl-js`, `wl-css`, `wl-resolve`, `wl-ir`, and `wl-scope`** (ES2024 host checks, facet resolution, declared tree-shaking, CSS/ID scoping).
6. **Implement `wl-prerender`, `wl-codegen`, and TS/ESM Runtime Asset** (MPA routing, head hoisting, hydration alignment, controlled forms, escaping/URL security).
7. **Implement `wl-api` and `wl-cli`** (`build`, `check`, `describe`, `fmt`, `expand`, `collapse`, `--debug`).
8. **Build Conformance & Blocking Security/Cross-Platform CI Suites** (Windows/macOS/Linux + Chromium/Firefox/WebKit).
9. **Implement `wl-lsp` and `vscode-wl`** (minimum LSP capabilities + read-only expanded view; editable view only if Prototype 5 passes and user approves).
10. **Implement `wl-test` Two-Tier Test Runner** (Tier 1 JS/DOM + Tier 2 real browser + `axe-core` + JSON).
11. **Publish First-Party Standard Libraries (`std/*`) and Compact Example/Doc Corpus**.
12. **Implement Secondary Editor Clients** (thin LSP wrappers).
13. **Implement Package Consumption Resolver/Lockfile (`wl.lock`, `wl install`)**, plus optional owned registry/manager only if approved under `plan.md` §8.1.

---

## 12. Prototypes and Pre-Registered Benchmarks

> **Evidence Notice:** **No prototypes or benchmarks have been run yet.** Zero results are reported or extrapolated below. Every gated choice stays **`[provisional]`** until observed evidence meets its stated pass/fail criteria.

### 12.1 Gated Engineering Prototypes (`plan.md` §6.2a)

| Prototype | Experiment & Corpus | Metrics & Pass/Fail Gate (`plan.md` §9 / `plan.md` §10) | Gated Decision & Status |
|---|---|---|---|
| **1. JS Parser & Host Contract (D5)** | Parse 200 real ESM + adversarial modules (`oxc` vs `swc`) containing `state`/`derived`/`effect`/`ref`, indirect `eval`, `Function()`, `import()`, `import.meta`, TLA, JSX, TS, and ASCII/BMP/surrogate-pair emoji comments & offsets. | 100% rejection on **statically detectable** banned constructs in corpus; 0 lost comments; 100% LSP UTF-16 span accuracy across BMP + non-BMP emoji; 0-char source-map drift; <50ms parse per 10k LOC. | Gates `oxc` vs `swc` selection and ES2024 host contract bounds. **Status: `[provisional]` — no evidence yet.** |
| **2. Reactivity, Async Effects, Refs, Keys & Stores (D6)** | Standalone TS/JS harness running 80 adversarial tests: diamond `derived`s, `Object.is` `-0`/`NaN`, `derived` write traps, pre/post-`await` tracking + `AbortSignal` races, reactive `ref` inside `#if` + cleanup timing, TypedArray-safe dev `Object.freeze`, `SameValueZero` (`+0`/`-0`) + `NaN` keys, reactive `#for` item/index updates, LIS-reordered fragments/components, isolated read-only stores. | 100% pass across all 80 specs; 0 stale async writes when `signal.aborted` checked; 0 missed cleanups; 0 `TypeError`s storing TypedArrays/`Map`/`Set`/`Date` in `state`; cycle trap <=100 flushes; exact DOM reuse on LIS reorder. | Gates reactive scheduler, ref reactivity/teardown, key rules, and shared store runtime. **Status: `[provisional]` — no evidence yet.** |
| **3. Scoping, CSS At-Rules & Per-Instance IDs (D9)** | Stress test rendering recursive components, dynamic `#if`/`#for` reordering, two conflicting versions of one package, case/slug path collisions, multi-token IDREFs (`for`, `aria-*`), SVG `url(#id)`, `#fragment`, CSS `#id`, static `getElementById`/`querySelector`, `@keyframes`, pseudo-elements (`::before`), `:global()`, `@font-face`, and dynamic class/keyframe/custom-property diagnostics. | **Zero tolerance gate (`plan.md` §10):** 0 duplicate DOM `id`s across prerender/hydration/dynamic mount/reorder; 0 CSS leaks across modules/package versions; 100% IDREF/SVG `url(#id)` alignment; 100% compile error on un-scoped dynamic class/keyframe/custom-property values. Failure triggers D9 fallback removing author `id`s. | Gates CSS `:where()` scoping and survival of author-written `id`s. **Status: `[provisional]` — no evidence yet.** |
| **4. Static-MPA Prerender, Hydration & Head Hoisting (D12)** | Run `rquickjs` vs `deno_core` across 30 multi-page fixtures (including ES2024 builtins parity check, timeout/infinite-loop cap, non-JSON `state` types `BigInt`/`Map`/`Set`/`Date`/`NaN`/`-0`, adjacent `{a}{b}` text nodes, multi-node `#for` slices): layouts, `<svg><title>`, `<template>`, `<noscript>`, `<html lang>`, conflicting same-rank `<title>`/`<meta>`, case-insensitive disallowed library `<base>`/`meta[http-equiv]`, `</script>` state payloads, strict CSP, and hydration parity/mismatch recovery. | 0 cross-page/build store leaks over 100 runs; 100% exclusion of SVG/MathML/`<template>`/`<noscript>` elements; 0 silent non-JSON state corruptions; 0 XSS breakouts; 0 valid hydration node diffs; timeout cap triggers `WL7013`; <15ms median page prerender. | Gates sandbox VM choice (incl. QuickJS ES2024 parity), state encoding, head merge rules, and hydration anchors. **Status: `[provisional]` — no evidence yet.** |
| **5. Expanded-View Workflow (D11)** | Bidirectional CST printer + VS Code virtual document (`wl-expanded://`) tested via 10,000 proptest ASTs (with random comments), read-only fallback on broken syntax, and interactive edit replay (cursor stability, undo/redo, broken syntax recovery, collapse-on-save). | **Baseline:** 100% lossless round-trip on 10,000 ASTs + clean read-only error recovery. **Editable gate:** 0 lost comments, 0 undo corruptions, cursor preserved within <=1 token on 98% of edits, span map latency <16ms. | Gates viability of **editable** virtual documents (also subject to `plan.md` §8.1). **Status: `[provisional]` — no evidence yet.** |
| **6. Two-Tier Test-Runner Engines (D16)** | Execute 40-test corpus (reactivity, IME input, focus traps, CSS visibility, `axe-core`) on Tier 1 (`happy-dom` vs `linkedom` via JS worker subprocess vs Rust DOM crate) and Tier 2 (Playwright subprocess vs Rust WebDriver BiDi on Chromium/Firefox/WebKit) across Windows/macOS/Linux. | Tier 1 runs unit/DOM specs in <2s with 0 reactivity false passes; Tier 2 achieves 100% behavioral fidelity on IME, focus, validation, layout, and `axe-core` across all 3 browsers and 3 OS platforms. | Gates Tier 1 engine/worker boundary and Tier 2 driver architecture. **Status: `[provisional]` — no evidence yet.** |
| **7. Private Local Components (D2 / `plan.md` §8.3.4, Optional)** | Compare separate-file components vs `#component` nested local helper components on multi-part UI widgets (scoping, `describe`, error localization). | Must pass §12.2 gates + threshold with 0 scoping/ID leaks before altering D2's one-component-per-file rule. | Gates optional private local components. **Status: `[provisional]` — excluded from baseline, no evidence yet.** |

### 12.2 Pre-Registered Agent Syntax and Ergonomics Benchmark (`plan.md` §9)

All syntax choices in §3 remain **`[provisional]`** until passing this benchmark **`[settled]`**:

- **Experimental Matrix (`[settled]`):**
  - **24 realistic frontend tasks** balanced across 6 task families (4 tasks each **`[proposed]`**):
    1. Component composition: props, defaults, fallthrough, `class`/`style` merging, and named/forwarded slots.
    2. Reactivity & async work: `state`, `derived`, `effect` cleanup, and `AbortSignal` fetch race cancellation.
    3. Dynamic lists & state preservation: keyed `#for` reordering, filters, recursive self-rendering trees, and shared stores.
    4. Controlled forms & native events: text/IME inputs, selects, checkboxes/radios, validation, and `FormData`.
    5. Static-MPA output & scoping: `<head>` metadata hoisting, scoped CSS/`:global()`, and per-instance IDREFs (`for`, `aria-*`).
    6. Maintenance & debugging: multi-file defect localization, `wl check`/`wl describe` diagnosis, and refactoring.
  - **>= 3 distinct target LLM families** available at execution time; log exact model IDs and tokenizer versions.
  - **3 independent runs** per `(Model × Task × Variant)` in fresh contexts with identical `wl check`/`wl describe` tools, diagnostic quality, and compact docs.
- **Measured Dimensions (`plan.md` §9):** First-pass correctness, generated tokens ($T_{\text{gen}}$), context/read tokens ($T_{\text{read}}$ + $T_{\text{docs}}$), tool iterations/retries, wall time, **diagnostic usefulness** (retry-resolution rate per diagnostic), **human readability of the expanded form** (blinded comprehension/edit rubric on sample outputs), and automated `axe-core` + Tier 2 keyboard/focus results **`[settled]`** **`[proposed]`**.
- **Five Pre-Registered Variant Comparisons:**
  1. Indentation-only markup (explicitly including inline mixed content like `<p>Hello <strong>{name}</strong>!`) vs. explicit closing tags (`</h2>`, `</#if>`).
  2. Facet-selector spellings (`#js`/`#css` vs. `:js`/`:css` vs. `from "./mod" facet js`).
  3. Broad ES2024 script contract (§4) vs. restricted JS subset (disallowing classes, generators, `async`/`await` helpers outside `effect`, and prototype methods beyond pure expressions/array helpers).
  4. Annotation-free canonical syntax with inferred/`describe` contracts vs. canonical source type annotations.
  5. AI-minimal canonical profile vs. human-expanded profile (generation + maintenance reading/editing cost + human readability rubric).
- **Mandatory Non-Negotiable Gates (`plan.md` §9):**
  1. **Correctness Noninferiority:** 95% **paired-difference** confidence interval (stratified paired bootstrap or Newcombe paired method, since runs share Task × Model) on pass-rate difference within **<= 2 percentage points** of the explicit/familiar baseline (or strictly superior).
  2. **Security Gate:** Zero regressions across the XSS, URL obfuscation, CSP, and raw-HTML test corpus.
  3. **Accessibility Gate:** Zero regressions on automated `axe-core` audits and Tier 2 keyboard/focus tests.
- **Pre-Registered Primary Decision Rule (`plan.md` §9) (`[settled]` / `[proposed]`):**
  - **Committed Primary Rule — Weighted Total Task Cost (10% Threshold):**
    $$\text{Cost} = 1.0 \cdot T_{\text{gen}} + 0.25 \cdot (T_{\text{read}} + T_{\text{docs}}) + 500 \cdot N_{\text{retry\_rounds}} + 25 \cdot t_{\text{wall\_sec}}$$
    A novel/terse variant replaces the familiar/explicit form **only if** it clears all three gates, lowers mean $\text{Cost}$ by **>= 10%** overall, and remains non-inferior across every tested model family (preventing single-tokenizer overfitting) **`[settled]`** **`[proposed]`**.
  - **Alternative Pre-Registration Option (Pareto Route — selectable *only* before execution, never post-hoc):** Evaluated without weights, the candidate must be non-worse on every single dimension (correctness, $T_{\text{gen}}$, $T_{\text{read}}$, retries, wall time) across every model family and strictly better beyond noise (95% paired bootstrap confidence interval excluding 0 / permutation $p < 0.05$ **`[proposed]`**) on at least one. Otherwise retain the familiar/explicit form **`[settled]`**.
- **Status:** **Not yet run — no evidence yet.**

---

## 13. Decision Log, User Decisions, Freeze Blockers, and `plan.md` Edits

### 13.1 Master Decision Table

| Decision | Choice Summary | Status |
|---|---|---|
| Product boundary (D1) | Frontend-only static HTML/CSS/JS + build prerender/hydration; no request-time SSR/backend | `settled` |
| Single AST, canonical minimal storage, derived expanded view (D11) | One stored source profile; lossless derived presentation | `settled` |
| Fixed 5-facet file order & 1 public component per markup module (D2, D8) | Imports -> `props` -> Markup -> `<style>` -> `<script>` | `settled` |
| Single canonical construct per concept (D4) | One `#if`, one `#for`, one `<slot>`, one named `import`, no two-way binding | `settled` |
| Uniform `<script>`/`<style>` delimiters & named-import-only syntax | Eliminates default-vs-named import and utility wrapper ambiguity | `proposed` |
| Private local components (D2, `plan.md` §8.3.4) | Excluded in baseline; requires dedicated Prototype 7 + benchmark | `provisional-pending-gate` |
| Indentation-only vs. explicit closing tags (D3) | Dual candidate grammars specified; explicit closing tags as default fallback | `provisional-pending-gate` |
| File extension (`.wl`) & facet-selector spelling (`#js`/`#css`) | Working placeholders (incl. `wl`, `wl.*`, `WL*`, `__wl_*`, `data-wl-*` — all inherit §13.2 item 1) pending §12.2 benchmark | `provisional-pending-gate` |
| ES2024 script host contract + call-form primitives | Rejected constructs locked; `oxc` vs `swc` & syntax form gated | `provisional-pending-gate` |
| Reactivity: `Object.is`, 3-phase microtask flush, 100-cycle cap, shallow state | Complete §5.4 execution contract | `proposed` / `provisional-pending-gate` |
| `AbortSignal` async effects + pre-`await` tracking + ref teardown order | Cleanups run before DOM removal; scalar ref banned directly in `#for` (`WL3006`); `ref` reads inside `effect()` track reactively (`null <-> Node` on `#if` mount/unmount re-triggers dependents) | `proposed` / `provisional-pending-gate` |
| Keyed LIS anchor-slice reconciliation & unkeyed index fallback | Uniform across primitives, fragments, tables, SVG, MathML, components; keys use JS `Map` `SameValueZero` (`+0`/`-0` collide, distinct from `Object.is`); reactive per-item `item`/`idx` cells update in place on reorder | `proposed` / `provisional-pending-gate` |
| Shared stores: read-only ESM imports + module mutators + per-page isolation | Direct importer assignment diagnosed; per-page sandbox & hydration; stores keyed `"<scopeId>::<exportName>"` (never traversal index); distinct package versions yield distinct isolated instances | `settled` (model) / `proposed` (mechanics) |
| Subtree context (`std/context` over component-parent hook) | Library over runtime hook rather than new syntax keywords | `proposed` |
| Tightened sound tree-shaking contract | Markup modules reject top-level non-declarative statements (`WL2015` — top-level syntax check only; initializer-call purity is not proven); utility modules default `sideEffects: true` unless declared pure | `proposed` |
| Universal scoping, `:where([data-s-...])`, and per-instance IDs/IDREFs | Zero-tolerance gate; D9 fallback removes author `id`s if unstable | `provisional-pending-gate` |
| Static-MPA routing (`pages/`, `404`), `<head>` hoisting & merge rules | HTML-ns only; `<base>` and **all** `<meta http-equiv>` (ASCII case-insensitive) entry/config-only; shell `lang`/`dir` from `wl.config.json` (missing `lang` → accessibility warning); static `<head>` | `settled` (rules) / `proposed` (merge/static) |
| Prerender isolate, deterministic hydration alignment, escaped JSON state | Plain-JSON state only — non-plain values rejected (`WL7010`) or passive tagged-JSON envelope (Prototype 4 gated), zero silent corruption; CSP `script-src 'self'` + Trusted Types compatible (inline `style` attributes require `style-src-attr 'unsafe-inline'`); `#client-only` opt-in | `provisional-pending-gate` |
| Browser baseline (Widely Available floor) & zero polyfills | Chrome/Edge >= 120, Firefox >= 121, Safari >= 17.4 reference floor (aligns with ES2024, excl. resizable `ArrayBuffer` / `Atomics.waitAsync`) | `provisional-pending-gate` |
| Controlled forms (IME, caret, file-input value ban) & URL sanitization | Full obfuscation decoding + allow-list + `WL7012` / `"about:blank"`; `<iframe srcdoc={...}>` rejected (`WL3010`) | `proposed` |
| Read-only expanded view + CLI conversion (`fmt`/`expand`/`collapse`) | Guaranteed deliverable | `settled` |
| Editable virtual-document expanded view | Both `plan.md` §8.1 user decision and Prototype 5 gated | `user-decision` & `provisional-pending-gate` |
| Normative `describe`, Diagnostic (`WL1xxx–WL8xxx`), Debug & Test schemas | Versioned `1.0.0` JSON schemas + `wl-api`/`Target` Rust traits | `proposed` |
| Two-tier test runner (`happy-dom`/`linkedom` + Playwright) | Tier 1 via JS worker subprocess; Tier 2 via Playwright subprocess or direct Rust WebDriver BiDi WebSocket; engines gated by Prototype 6 | `provisional-pending-gate` |
| Package consumption (`wl.pkg.json` + `wl.lock`) | Required final-project scope; nested per-parent `wl.lock` graph enables multi-version coexistence; version-isolated scoping | `settled` (scope) / `proposed` (format) |
| Rust monorepo (`wl-core`) + separate editor repos | 13-stage complete-project dependency sequence | `settled` |
| Name/extension, license, registry ownership, canonical types, SPA router | Undecided user/product decisions (`plan.md` §8.1) | `user-decision` |

### 13.2 `plan.md` §8.1 User/Product Decisions (Explicitly Undecided)

1. **Language Name & File Extension:**
   - *Options:* Distinct short 3-letter extension (`.wbl`, `.webc` conflict-checked) vs. 2-letter extension (`.wl` — collides with Wolfram Language).
   - *Recommended Default:* Conflict-free 3-letter extension + non-colliding brand name after registry/trademark screening. **`[user decision]`**
   - *Tradeoffs:* A conflict-free 3-letter extension avoids the Wolfram Language `.wl` collision (and associated search/tooling confusion and trademark risk), at the cost of a slightly longer extension. All working placeholders inherit this item: `.wl`, the `wl` CLI name, `wl.config.json`/`wl.pkg.json`/`wl.lock`, `WL*` diagnostic codes, `__wl_*`, and `data-wl-*` must be renamed together if the name/extension changes — deciding late multiplies rename churn across schemas, editors, and published artifacts.
2. **Licensing & Open-Source Intent:**
   - *Options:* Dual **MIT OR Apache-2.0** (Rust ecosystem norm); **MPL-2.0**/**AGPL-3.0** copyleft; or proprietary compiler + permissive runtime.
   - *Recommended Default:* **Dual MIT / Apache-2.0** across compiler, runtime, and standard libraries to maximize adoption and commercial site output compatibility. **`[user decision]`**
   - *Tradeoffs:* Dual MIT/Apache-2.0 maximizes adoption and commercial use of generated sites but gives up copyleft reciprocity (improvements to the compiler/runtime need not be shared back). MPL-2.0/AGPL-3.0 preserves share-back obligations but adds adoption friction, especially for proprietary tooling integrations. A proprietary compiler with a permissive runtime protects revenue/control only at the cost of ecosystem adoption and community contributions.
3. **Package Registry & Package-Manager Ownership:**
   - *Options:* (A) Consume npm registry packages directly; (B) Build and operate a dedicated registry + package manager; (C) Define open `wl.pkg.json` + `wl.lock` consuming local paths, Git, HTTPS tarballs, and npm registries first, making an owned registry optional at Stage 13.
   - *Recommended Default:* **Option C**. **`[user decision]`**
   - *Tradeoffs:* Option C ships fastest and defers registry operating cost, but depends on external registries/transports whose semantics and availability are outside project control. Option A reuses npm infrastructure but inherits npm semantics that may not fit `wl` facet/package contracts. Option B gives full governance and isolation control at the cost of building, securing, and operating a registry long-term.
4. **Editable Expanded Views as a Guaranteed Deliverable:**
   - *Options:* (A) Keep read-only editor virtual view + CLI `expand`/`collapse` as the guaranteed baseline; (B) Guarantee real-time editable expanded virtual documents (contingent on Prototype 5).
   - *Recommended Default:* **Option A** as guaranteed commitment; adopt Option B only after Prototype 5 passes cleanly. **`[user decision]`**
   - *Tradeoffs:* Option A guarantees a human-readable view with low risk (read-only presentation plus whole-file conversion, trivia-safe by construction) but humans cannot edit through the expanded view. Option B improves the human editing workflow but commits to Prototype 5's hard problems — real-time partial-parse remapping, undo stability, cursor retention, and collapse-on-save — before they are proven.
5. **Type Metadata Deliverable vs. Canonical Type Syntax:**
   - *Options:* (A) Annotation-free canonical source + optional JSDoc/sidecar enrichment + `unknown`-honest `describe` contracts; (B) Add dedicated type-checking tooling over sidecar schemas; (C) Add type syntax directly to canonical source (requires passing `plan.md` §9 benchmark).
   - *Recommended Default:* **Option A**. **`[user decision]`**
   - *Tradeoffs:* Option A keeps canonical syntax minimal (lowest generation cost, no negative transfer) but `describe` contracts stay `unknown` wherever authors supply no metadata. Option B gains stronger checking without touching canonical syntax, at the cost of a second tooling/schema surface to maintain. Option C gives the most precise in-source contracts but adds canonical syntax, breaks the annotation-free principle, and is only justified if it passes the `plan.md` §9 benchmark. Optional JSDoc/sidecar metadata stays supported under any of these options unless explicitly rejected by this decision.
6. **SPA / Client-Router / Dynamic-Route Capability:**
   - *Options:* (A) Static-MPA only (`pages/`, `404.html`); (B) Add client router + dynamic `[param]` segments + link interception + shared SPA chunks.
   - *Recommended Default:* **Option A** until the static-MPA toolchain ships cleanly; treat Option B as an explicit future product decision. **`[user decision]`**
   - *Tradeoffs:* Option A preserves deterministic static output, SEO/no-JS behaviour, and zero server-rewrite assumptions, but excludes client-side routing, dynamic segments, and shared SPA chunks. Option B enables those workflows at the cost of link interception, `basePath`/deep-link handling, client head/title updates, and shared-chunk semantics — a substantially larger runtime and security surface that contradicts the static-MPA baseline.

### 13.3 Ranked Freeze Blockers

1. **[CRITICAL] Indentation-Only vs. Explicit Closing Tags Benchmark (§12.2):** Determines CST grammar, formatter printers, and parser error recovery across all crates.
2. **[CRITICAL] Scoping & Per-Instance ID Prototype (§12.1 #3):** Determines whether author-written `id`s stay in the language or trigger D9's fallback removal.
3. **[CRITICAL] Prerender Sandbox, Hydration & Head-Hoisting Prototype (§12.1 #4):** Determines VM choice (`rquickjs` vs `deno_core`, incl. QuickJS ES2024 parity), boundary markers (incl. unified `#for`/`<!---->` anchors), timeout/memory caps (`WL7013`), and state encoding (non-plain-JSON rejection `WL7010` vs passive tagged-JSON envelope) and its serialization security.
4. **[HIGH] JS Parser Crate & Script Primitive Form Prototype (§12.1 #1):** Determines `oxc` vs `swc` adapter and validates ES2024 host-contract diagnostics.
5. **[HIGH] Reactivity, Async Effects, Refs & Key Reconciliation Prototype (§12.1 #2):** Validates runtime scheduler ABI before `wl-codegen` targets it, including reactive `ref` reads in `effect()`, `SameValueZero` key semantics, reactive per-item `item`/`idx` cells in keyed `#for`, and TypedArray-safe dev `Object.freeze`.
6. **[MEDIUM] Two-Tier Test Engine & Editable Virtual-Doc Prototypes (§12.1 #5–6)** plus resolving `plan.md` §8.1 naming/extension prior to publishing schema/CLI binaries.

### 13.4 Exact Suggested Edits to `plan.md`

1. **Resolve Sound Tree-Shaking Default Tension (`plan.md` §4 D10, lines 489–495):**
   - *Issue:* Line 489 states *"removal is guaranteed only for modules/exports declared side-effect-free"*, whereas line 492 says *"Undeclared top-level effects in a module assumed pure may be removed, so authors must declare effectful modules."* Assuming unannotated local utility modules pure risks silent breakage and clashes with Invariant 4.
   - *Suggested Edit:* Replace lines 489–495 with:
     > - Sound tree-shaking contract: unused markup components are safely pruned because top-level module-load side-effect statements outside `state`/`derived`/`effect`/declarations are rejected in markup modules (component `effect` declarations are per-instance runtime behaviour, not module-load side effects). For utility and style modules, removal of unreferenced exports is guaranteed only when authored module or package metadata declares them side-effect-free; modules without an explicit purity declaration default conservatively to effectful (retained when referenced). Side effects are **not inferred** from arbitrary JS. Undeclared top-level effects in a module explicitly declared pure may be removed per contract.

2. **Enforce Single Named-Import Form Across Components and Utilities (`plan.md` §4 D10, line 480 & D7, line 378):**
   - *Issue:* D10 calls named imports the canonical default and D4 forbids duplicate import syntaxes, while D7 leaves `import Card` vs `import {Card}` open.
   - *Suggested Edit:* Append after line 480:
     > Component imports (`import {Card} from "./card"`) and utility imports (`import {toggle} from "./actions"`) use the identical named-import syntax; default-import syntax is excluded so D4's single import rule holds uniformly.

3. **Prohibit Inline `<script>` / `<style>` Tags Inside Component Markup (`plan.md` §4 D3 line 203 & §4 D8 line 410):**
   - *Issue:* D3 specifies `<style>`/`<script>` facets retain closing tags without clarifying whether HTML `<script>`/`<style>` tags may also appear inside markup.
   - *Suggested Edit:* Add to D8 after line 415:
     > `<style>` and `<script>` tags are legal strictly as the module's single trailing style and script facets; inline `<script>` or `<style>` elements inside markup (including `<head>`) are compile-time diagnostics.

4. **Resolve Project-Root & Page `index` Component Naming (`plan.md` §4 D2, lines 159–162):**
   - *Issue:* Deriving `index` component names from the parent directory segment leaves project-root `index` and `pages/index` ambiguous.
   - *Suggested Edit:* Append to lines 159–162:
     > A project-root `index` module derives its public component name from configured project/package metadata (falling back to `App`), and `pages/index` derives `IndexPage` (non-importable as a library widget unless disambiguated in metadata).

5. **Align Reactive Primitive Syntax with Unmodified JS Parsing (`plan.md` §4 D5 line 278 & §4 D6 line 326):**
   - *Issue:* D6 specifies *"derived callbacks"* while D5 prescribes reusing a mature Rust JS parser without stating whether `state`/`derived`/`effect`/`ref` use valid ES call/declaration syntax or custom JS keywords.
   - *Suggested Edit:* Update D5 line 278:
     > - Transformed: language-owned declarations (`state`, `derived`, `effect`, `ref` expressed as valid ESM declaration/call forms parsed natively by the JS parser), imported/public bindings, compiler-known references and scope rewriting.

6. **Clarify `props` Defaults Visibility (`plan.md` §4 D7, lines 372–375 & §4 D8, lines 421–424):**
   - *Issue:* D8 hoists `<script>` declarations into Markup (step 3), creating ambiguity over whether Step 2 `props` defaults may see Step 1 Imports or Step 5 `<script>` constants.
   - *Suggested Edit:* Update D7 lines 372–375:
     > Defaults are evaluated per component instance in declaration order and may reference imports and earlier props only (never `<script>` declarations, `state`, `derived`, or `effect`); cycles are diagnostics.

7. **Pin Pre-Registered Cost Metric Before Running `plan.md` §9 Benchmark (`plan.md` §9, lines 905–914):**
   - *Issue:* `plan.md` §9 states *"Total task cost must be operationalised before running the comparison"*. Recording whether the weighted formula or Pareto rule is primary prior to running prevents post-hoc threshold adjustment.
   - *Suggested Edit:* Add concrete pre-registered cost weights (or commit explicitly to the Pareto criterion) directly into `plan.md` §9 prior to launching Phase 2 benchmarks.

8. **Tighten D12 Head, State-Serialization, and CSP Rules (`plan.md` §4 D12, lines 571–573, 592–594 & 600–601):**
   - *Issue:* Lines 571–573 restrict only `<base>` and "security-sensitive `meta http-equiv` values" to entry/config, leaving other `http-equiv` directives (e.g. `refresh`, `default-style`, `content-type`) emittable by layouts/libraries; the optional-configuration list (lines 600–601) omits document shell `lang`/`dir`; serialized state (lines 592–594) is said to be escaped and CSP-safe but does not forbid silent non-plain-JSON corruption (`BigInt` throws, `Map`/`Set`/`Date`/`RegExp`/`NaN`/`±Infinity`/`-0`/`undefined` corrupt); and the CSP assumption does not distinguish `script-src 'self'` (achievable with zero inline scripts) from `style-src-attr` (required by inline `style="..."` attributes).
   - *Suggested Edit:* Replace lines 571–573 with:
     > `<base>` and **all** `<meta http-equiv>` directives (matched ASCII case-insensitively, including `content-security-policy`, `refresh`, `default-style`, `content-type`, `x-ua-compatible`, `x-frame-options`, `set-cookie`) may come only from the entry page or configuration, never from a layout or library component.
     
     Extend lines 600–601 to include document shell `lang`/`dir` in `wl.config.json` (omitting `lang` emits an accessibility warning), and append to lines 592–594: serialized state must be plain JSON — non-plain values (`function`, `Symbol`, `BigInt`, `Map`, `Set`, `Date`, `RegExp`, `NaN`, `±Infinity`, `-0`, `undefined`, class instances, cyclic graphs) are rejected (`WL7010`) or carried in a passive tagged-JSON envelope gated by Prototype 4, with zero silent corruption; generated output supports `script-src 'self'` with zero `'unsafe-inline'` scripts/`'unsafe-eval'`, while inline `style="..."` attributes require `style-src-attr 'unsafe-inline'` (builds emitting none satisfy `style-src 'self'`).

9. **Specify Reactive Refs and Reactive `#for` Bindings (`plan.md` §4 D6, lines 340–348):**
   - *Issue:* D6 states refs are `null` before mount and populated before effects, and that "Ref timing for conditional/loop items must be specified by the runtime prototype" (lines 340–343), but does not state that ref reads inside `effect()` are tracked; likewise the list rules (lines 344–348) do not state whether keyed `item`/`idx` update in place when values/indexes shift on reorder. Unspecified, both invite stale closures and missed reactions.
   - *Suggested Edit:* Append after line 343:
     > Reads of a `ref` inside `effect()` are reactive: `null <-> Node` transitions when conditional branch mounts/unmounts re-trigger dependent effects.
     
     Append after line 348:
     > In keyed lists, `item` and `idx` are reactive per-item cells: when a keyed item's value or index shifts on update/reorder, dependent props, text, and `derived` reads update in place without recreating the item's component instance.

10. **Clarify Dynamic Scoping Escape Is a Valid JS/Markup Helper, Not CSS `:global(...)` in `{expr}` (`plan.md` §4 D9, lines 442–446 & 466):**
    - *Issue:* Lines 443–445 permit statically unresolvable dynamic values if they "use `:global(...)` or an explicit compiler-provided scoped-token/helper mechanism", but `:global(...)` is CSS selector syntax (confirmed line 466) — in markup/JS dynamic contexts this invites invalid output such as `class={:global(...)}`.
    - *Suggested Edit:* Update lines 443–445 to:
      > Dynamic class/keyframe/custom-property values that cannot be statically resolved are compile-time diagnostics (`WL6002`) unless explicitly routed through the compiler intrinsics `scopedClass(expr)` (static local class names) or `globalClass(expr)` (explicit unscoped opt-out) — valid ES call syntax usable in markup `{expr}` and `<script>`. `:global(...)` remains a CSS-selector-only escape hatch and is never silently treated as global.

11. **Align Browser Baseline with the ES2024 Edition Pin (`plan.md` §4 D5, lines 261–263 & §4 D12, lines 595–599):**
    - *Issue:* D5 pins the ECMAScript edition "chosen and recorded at grammar freeze" and D12 pins the "Widely Available" browser level at spec freeze, with no stated relationship between them. An older Widely Available floor (Chrome/Firefox 111, Safari 16.4) lacks ES2024 core features the design assumes (`Object.groupBy`/`Map.groupBy`, `Promise.withResolvers`, RegExp `v` flag, `String.prototype.isWellFormed`/`toWellFormed`, relaxed CSS Nesting), so the script contract and browser floor can silently diverge.
    - *Suggested Edit:* Append to D12 lines 595–599:
      > Reference floor at spec freeze: **Chrome/Edge >= 120, Firefox >= 121, Safari >= 17.4** (aligned with the D5 ES2024 pin, incl. `AbortSignal`, `structuredClone`, `queueMicrotask`). ES2024 library features newer than this floor — resizable `ArrayBuffer` (Firefox 128) and `Atomics.waitAsync` (Firefox 145) — are beyond-baseline and trigger `WL2016` unless feature-guarded. Record the exact versions alongside the D5 edition pin at grammar freeze.
