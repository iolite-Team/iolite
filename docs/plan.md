# Agent-First Web Language — Strengthened Plan for Review

Status: revised after fourth independent review; D1 frontend-only scope
confirmed by the user. Ready as the input to a design-and-prototype prompt;
the remaining §8.1 items may remain open as recorded product options.
This plan is not ready to freeze grammar, runtime or implementation. The
prompt must require the gated prototypes in §6 and must not let the design agent
decide §8.1 items.

## 0. Purpose and instructions for the reviewing agent

Review this plan critically before it is converted into a prompt for another
model/agent. Challenge weak assumptions, identify contradictions and missing
semantics, and propose improvements where a better decision exists.

Do not rewrite this as a prompt. The immediate deliverable from review should
be: which decisions to keep, change, remove or leave open, and why. This
version incorporates four independent review passes; further review should
verify the fixes below close the blockers without creating new contradictions.

## 1. Original context and intent

The user wants a new programming language designed primarily for AI agents
generating web code, while remaining usable by humans.

Original requirements and preferences:

- The language targets web development through transpilation.
- AI-generated code should use minimal syntax to reduce token usage.
- AI-generated code should have no boilerplate.
- One source file should expand to HTML, CSS and JS files, with readable
  generated output.
- Everything should have a scope — for example CSS classes scoped by file,
  namespace, library or folder — applying to JS and other output as well.
- Imports should be selective/smart rather than import-everything. A user
  should be able to import only a needed part of a module, such as its JS
  part.
- There should be only one canonical way to express each concept, as in
  avoiding both `for i in range(3)` and `for i in [0, 1, 2]` as different
  loop syntaxes. The broader philosophy is few exceptions/synonyms, making
  the language easier to understand and debug.
- There should be a debug mode that outputs the files used/generated.
- Testing support is wanted, probably as a small separate tool/package.
- LSP support is wanted, probably as a separate tool/package.
- Human-generated code builds on the AI core.
- Editor extensions are wanted, VS Code first, then other editors, likely
  each in its own repository.
- Humans should be able to use a more verbose, readable form of the syntax.
- Package-manager support is wanted eventually, possibly including an
  owned package manager, but it is explicitly last priority.
- Everything pre-made should live in libraries and be imported explicitly.
- Implementation should be mostly Rust. Small scripts may use Python or
  other scripting languages.
- All tooling must be multi-platform.

Corrections/decisions from the user during planning:

- There is no MVP. The target is the complete final project.
- The prompt must not be written until this plan has been reviewed.
- a future design agent should be given room to improve the plan later, so
  settled invariants must be separated from details left open.

## 2. Goal and optimisation criterion

The primary goal is not merely the shortest source text. It is the lowest
expected total cost for an AI agent to complete a web-development task
correctly:

```text
total agent cost =
    tokens generated
  + tokens read back / loaded into context
  + documentation and examples that must be loaded
  + expected retry cost (diagnostics + regenerated tokens + tool rounds)
  + risk cost of subtle/incorrect behaviour
```

Consequences:

1. **Transfer learning matters more than novelty.** Syntax/semantics already
   present in HTML, CSS, JS, Python and popular frontend frameworks are
   cheaper for current models than invented equivalents.
2. **Abbreviating characters is not automatically token-saving.** Common
   words often tokenise as one token; unfamiliar abbreviations may save
   zero tokens while increasing errors. Removing tokens/constructs and
   repeated closing markup is more reliable.
3. **Every optional synonym is a decision point** where an agent can choose
   or generate the wrong form.
4. **Self-correction is part of efficiency.** Precise diagnostics, fast
   checks, API discovery and executable examples reduce retries and context.
5. **Locality matters.** Markup, related styles and behaviour in one file
   reduce cross-file reading for small changes.
6. **Discoverability matters.** Library contents and component APIs should
   be queryable in compact form instead of requiring whole libraries or a
   large manual in context.
7. **Human usability remains a requirement**, but it is handled by a
   generated readable view rather than by making agents generate verbose code.

## 3. Non-negotiable invariants

These should survive future improvement unless empirical evidence strongly
shows an invariant itself is harmful:

1. Exactly one canonical stored AI-minimal source form. The human-expanded
   form is a derived editing/presentation representation, not a second
   canonical stored dialect.
2. AI-minimal and human-expanded forms compile from the same AST and have
   identical semantics.
3. The language-owned construct set stays tiny; familiar host languages
   carry the rest.
4. No boilerplate for ordinary projects.
5. Automatic compiler-managed scoping; authors do not invent prefixes.
6. Named/granular imports always; tree-shaking guaranteed only under the
   declared side-effect contract (D10).
7. No implicit access to pre-made library functionality; libraries are
   imported. Browser/platform APIs and compiler structural inference (HTML
   shell, entry, scope) are explicit platform/language semantics, not
   implicit libraries.
8. Readable, deterministic generated output.
9. Machine-readable diagnostics and compact API discovery for agents.
10. Rust-first implementation and multi-platform behaviour.
11. Complete final project scope; implementation sequence is not an MVP cut.

## 4. Settled design decisions and reasoning

### D1. Product boundary

**Decision:** The guaranteed complete project is a frontend web language
and toolchain transpiling to plain HTML, CSS and modern JavaScript. This is
an explicit scope decision, not an assumption: backend, SSR, database and
API-server functionality are outside the guaranteed project unless the user
explicitly approves adding them.

Request-time SSR remains outside the guaranteed project. Build-time static
prerendering and hydration of the static frontend (D12) are part of the
frontend baseline, not backend functionality.

The compiler architecture may leave a target/facet seam, but adding a
server/SSR target is **not** a unilateral design-agent improvement slot; it
requires explicit user approval.

**Reason:** The stated output model is HTML/CSS/JS. Adding backend concepts
now would multiply language surface, runtime semantics, documentation and
agent error modes before the frontend core is validated. A seam preserves
future room without pretending backend support already exists.

**Confirmed by the user:** Frontend-only is the intended complete-project
boundary. Request-time SSR/backend remain excluded unless the user later
explicitly approves adding them.

### D2. Module and component unit

**Decision:**

- One source file is one module.
- A markup module defines exactly one public component.
- Private functions, constants and helpers may live in that file's script
  facet.
- The public component's exported name is deterministic: by default it is
  derived from the normalized module basename in PascalCase; `index`
  modules derive it from the parent segment; ambiguous cases require
  explicit library metadata. Importers may alias the local binding.
- Private local components in the same markup file are **not** settled. The
  baseline is a separate module for every reusable component; allowing
  private local components requires a grammar/ownership prototype and
  benchmark showing a net agent benefit.
- Otherwise, a reusable subcomponent is a separate module imported by the
  parent.
- A component may recursively use itself by its public component name
  without importing itself; this is the one baseline exception to the
  no-component-cycle rule in D10.
- A page is a public component designated as an entry/route.
- Utility-only modules may export multiple named JS utilities.
- Style-only modules may contain only styles.

**Reason:** One public component per file makes imports, scoping, manifests,
tree-shaking and ownership predictable. Separate reusable components follow
standard component architecture. Allowing private script helpers retains
locality without introducing multiple-component template grammar.

### D3. Borrowed syntax and small language delta (hypothesis)

**Hypothesis, not settled:** Use familiar HTML element/attribute names,
ordinary CSS and a JavaScript-compatible script facet. Add only
language-owned constructs for:

- props
- reactive state and derived values
- effects
- rendering conditionals and one rendering loop
- events
- slots
- imports/exports
- interpolation

Indentation-only markup is an unproven candidate, not a settled decision.
The alternative candidate is HTML-like explicit closing tags. Before either
is frozen, whitespace semantics must be defined for both forms: inline text,
mixed content, attributes spanning lines, conditionals/loops, preformatted
and raw-text elements (`pre`, `textarea`, `script`, `style`), tables, SVG
and MathML. The indentation candidate rule is: children/text are indented
beneath an element and a sibling/dedent ends it; `<style>`/`<script>`
facet delimiters retain closing tags. File prologue order is: imports,
then the props declaration, then markup, then style, then script. Candidate
indentation form (not frozen):

```text
import {toggle} from "./actions"
props title, count = 0
<h2>{title}
#if count > 0
  <p>{count}
<button onclick={toggle}>Toggle

<style>
  ...
</style>
<script>
  ...
</script>
```

**Reason:** Most tokens and semantics come from technologies models already
know; documentation only needs to teach the delta. Indentation removes
repeated closing-tag tokens and resembles Python/Pug-style structure.
Relative indentation only needs to be consistent; the formatter normalises
the stored form.

**Validation requirement:** Before grammar freeze, compare indentation-only
markup against explicit closing tags with real agent tasks under section 9.
Measure success, tokens and retries, not source characters alone. If
indentation does not produce a clear total-cost win without reducing
correctness, adopt explicit closing tags.

### D4. One canonical construct per language-owned concept

**Decision:**

- One rendering loop construct; its operand is any iterable expression.
  A range expression, array literal and collection therefore use the same
  loop.
- Filtering inside a loop uses the ordinary conditional rather than special
  loop variants.
- One conditional construct, with its canonical else form.
- One props declaration, with defaults.
- One state declaration.
- One derived-value declaration.
- One effect construct.
- One event-binding convention.
- One slot mechanism, supporting default and named slots through that same
  mechanism.
- One import syntax.

**Reason:** Canonical constructs reduce generation entropy, documentation,
parser states, formatter cases and debugging ambiguity. Varied iterable
*expressions* do not violate the rule because the loop construct itself
remains singular.

### D5. Script facet

**Decision:** The script facet is pinned ECMAScript-module JavaScript at an
edition chosen and recorded at grammar freeze, plus the language-owned
declarations/transforms. It is not "any JavaScript-like text."

Baseline host contract to be pinned before implementation:

- ESM module mode only; JSX and TypeScript syntax are rejected.
- Standard expressions, statements, classes, functions and async/await at
  the pinned edition are accepted except where listed as rejected.
- Rejected in the baseline: `eval`, `with`, JSX/TS syntax,
  non-standard decorators not in the pinned edition, `import()`,
  `import.meta`, and top-level await in **all** modules (component and
  utility). Dynamic code execution via the `Function` constructor or
  indirect/obfuscated `eval` is likewise unsupported: statically detectable
  patterns are diagnostics, and behaviour relying on dynamic code generation
  is outside the analysis/tree-shaking contract. Any exception must be an
  explicit spec decision, not parser accident.
- Transformed: language-owned declarations, imported/public bindings,
  compiler-known references and scope rewriting.
- Guaranteed analyses are limited to binding/scope resolution for
  transformed and imported names, source spans and explicitly declared
  module contracts. The compiler must not promise complete dependency,
  side-effect, dynamic-reference or termination analysis for arbitrary JS.

**Reason:** Models have extensive JS knowledge and will naturally emit
valid JS. Rejecting broad areas of JS would create negative transfer,
frequent diagnostics and additional learning burden. Reusing a mature Rust
JS parser/AST tool is also more efficient than inventing a new JS-like
language. The exact parser crate is an implementation decision for the
detailed plan.

**Tradeoff accepted:** Embedded JS retains familiar idioms and some
synonymous forms inside the pinned contract. Canonicality is enforced for
language-owned web constructs. The parser choice (for example SWC, Oxc or
Biome) must pass a prototype for edition coverage, spans, comments, scope
analysis and source maps before the architecture is frozen.

### D6. Reactivity, effects and async work

**Decision:**

- Placement and lifetime: in markup modules, `state`/`derived`/`effect`
  declarations are top-level in the script facet and per-component-instance,
  never nested inside functions/conditionals. In utility modules, top-level
  `state`/`derived` declarations are module-scoped reactive bindings that may
  be exported/imported as shared stores; utility-module `effect`s are
  module-lifetime and run only under the D10 side-effect contract.
  Shared reactive state is final-scope, not optional: the canonical mechanism
  is these same declarations (component-scoped in markup modules,
  module-scoped stores in utility modules), so libraries need no parallel
  reactivity system. A subtree-scoped context/provide-inject mechanism is
  likewise final-scope; the design agent must specify whether it is a language
  construct or a library built on these primitives before freeze.
- Shared-store import/mutation contract (chosen): exported utility `state`
  bindings are **read-only reactive bindings** to importers, matching ESM
  semantics. Mutation happens only through exported mutator functions owned
  by the defining module (the canonical store API); exported `derived`
  bindings are read-only with no mutators. Direct assignment to any imported
  binding is a diagnostic. Compiler-transformed assignment to imports and
  store-handle objects are rejected as baseline models because they either
  break ESM expectations or add a parallel API. Store lifetime is per
  page/module instance: each prerendered page and each client page runtime
  gets isolated store instances, with no leakage across pages or builds;
  hydration adopts the prerendered store state (D12).
- `state` declares mutable reactive values. `derived` declares pure reactive
  computed values; derived callbacks must not write state. Markup expressions
  update automatically when tracked dependencies change.
- Equality/batching baseline: `Object.is` equality, updates batched and
  flushed before paint (exact scheduling is a runtime prototype decision).
- Event handlers mutate state. There is no separate lifecycle-hook model.
- Each component instance has independent state. Props are reactive,
  read-only inputs: assigning directly to a prop is a diagnostic; local
  state/derived values are the canonical adaptation path.
- Effects receive an `AbortSignal`. Synchronous dependency reads before the
  first `await` are tracked; reads after an `await` are not implicitly
  tracked in the baseline. An async callback returns a Promise and therefore
  cannot also return synchronous cleanup. Cleanup functions are synchronous
  and run before rerun/unmount; cancellation uses the signal. Stale async
  results are the author's guard responsibility or a documented helper.
- Refs are declared explicitly, are `null` before mount and after unmount,
  and are populated before effects run. Direct DOM access is an escape hatch
  in effects/handlers, not the normal rendering idiom. Ref timing for
  conditional/loop items must be specified by the runtime prototype.
- Lists: every dynamic list follows one documented key rule. Keys are unique
  within the list; duplicates are diagnostics. Keyed items preserve DOM and
  component identity across reorder; unkeyed items use index identity. The
  exact rule for primitives, static lists, fragments and component roots is
  a must-specify item, not an assumption.
- Baseline reactivity is shallow: replacing a state variable triggers updates;
  in-place nested object/array mutation is unsupported. Statically detectable
  nested mutation produces a development diagnostic. Authors replace values
  or use library collections.
- Derived dependency cycles are compile-time diagnostics where statically
  known and runtime diagnostics otherwise. Effects may update state, but
  development builds must detect repeated effect runs above a documented
  threshold. Rendering/effect errors are reported through structured runtime
  diagnostics; error-boundary components are a library/future slot, never a
  silent swallow.
- The runtime constructs DOM nodes for component fragments rather than relying
  solely on HTML-string parsing, so table/SVG/MathML contexts and slot
  placement behave predictably. Raw-HTML escapes are exempt.

**Reason:** Agents learn one change-propagation model. Effects provide the
necessary escape from pure rendering without resurrecting a large lifecycle
API. Ordinary JS async transfers existing knowledge and libraries.

### D7. Props, component use and slots

**Decision:**

- Props are declared once. A prop with no default is required; missing a
  statically known required prop is a diagnostic. Defaults are evaluated
  per component instance in declaration order and may reference only earlier
  props (not state/effects); cycles are diagnostics.
- No source type annotations in the canonical core, but exported prop
  contracts are first-class manifest data (see D15).
- Components are consumed as imported capitalised tags, consistent with
  JSX/Vue/Svelte familiarity. The importer's local binding name is the tag
  name used in markup; the compiler validates that the target module's
  single public component is being imported. A component's recursive
  self-reference uses its public component name (see D2), subject to a
  runtime depth/recursion diagnostic whose exact threshold is specified by
  the runtime design.
- Unknown/un-declared attributes on a component usage fall through to the
  component's single root element. If there is no single root, fallthrough
  is a diagnostic unless explicitly suppressed by a specified construct.
  Usage `class`/`style` values merge with (concatenate) the root's own
  values rather than replacing them. Declared callback props are props, not
  fallthrough HTML attributes.
- One canonical spread construct may pass a prop/attribute object to an
  element/component. Statically known keys are validated like explicit
  attributes; later entries win only where the detailed spec says so.
- Children use one slot mechanism. Default slots are the common case;
  named slots use the same construct. Slot content is evaluated in the
  parent's scope and rendered at the child's slot position. Fallback
  content renders when no content is assigned. Forwarding a slot is just
  rendering that slot inside assigned content. Baseline has **no slot
  props/data**; adding slot data requires a specified contract, not an
  informal extension.

Compiler manifests and the LSP expose prop names, required/optional status,
defaults, and either a known value kind or an explicit `unknown`; they do
not guess contracts.

### D8. File facets and ordering

**Decision:** File order is fixed:

1. Imports (zero or more)
2. Optional props declaration (markup modules only)
3. Markup (absent in utility/style-only modules)
4. Optional style facet
5. Optional script facet

Style content is ordinary CSS. Script content is JS-compatible under D5.
Module-kind legality: markup modules may use all facets; utility modules
allow imports + script only (no props/markup), where top-level
`state`/`derived` are module-scoped shared stores and `effect`s are
module-lifetime under the D10 contract (D6);
style-only modules allow imports plus style only. Comments are trivia that
profile printers must preserve in attachment (see D11). Script top-level
declarations, imports, props, state and derived bindings are visible in
markup expressions; markup introduces only loop variables (and any future
specified slot bindings) into that scope.

**Reason:** Fixed facet order removes structural choices, matches familiar
Svelte-like organisation, and makes recovery/formatting deterministic.

### D9. Automatic universal scoping

**Decision:**

- Every module receives a stable scope identity. Local modules derive it
  deterministically from normalized logical path plus a short hash; external
  library modules use package identity/version or a content digest from the
  package manifest, never only a consumer filesystem path. Folder/library
  segments form the readable prefix; paths differing only by case/slug are
  diagnosed collisions.
- Project tooling may store generated module-scope assignments in a manifest
  so a move/rename operation can preserve identity; without that manifest,
  identity is the deterministic value for the current project.
- Static CSS classes, keyframe names and custom properties are prefixed.
  Dynamic class/keyframe/custom-property values that cannot be statically
  resolved are compile-time diagnostics unless they use `:global(...)` or an
  explicit compiler-provided scoped-token/helper mechanism. They are never
  silently treated as global.
- IDs are scoped by module **and by component instance** wherever a component
  may be instantiated more than once. Candidate mechanism only: runtime
  instance identity (build-time prerendering assigns it in deterministic
  traversal order; hydration must match it). "Deterministic in build order"
  is **not** asserted for runtime mounting, conditional insertion, reorder
  or unmount until the scoping prototype proves stable identity with no
  duplicates. Every compiler-visible ID reference must be rewritten
  consistently: `for`, `aria-labelledby`, `aria-describedby`, `aria-controls`,
  `aria-owns`, `headers`, `form`, `list`, fragment `href`s, CSS selectors and
  statically known JS `getElementById`/selector references. Unresolved or
  dangling static references are diagnostics. If per-instance IDs cannot be
  made reliable in the scoping prototype, author-written IDs are removed
  from the baseline and the compiler generates IDs only for managed
  labels/controls/refs.
- Selector policy must be specified and prototyped: class selectors are
  renamed; type/universal/attribute selectors match only elements carrying
  the module scope marker emitted by the compiler; `@keyframes` names are
  scoped and their references rewritten; `@font-face`, `@property`,
  `@layer` and other global at-rules require an explicit global declaration
  or are diagnostics. `:global(...)` is the selector escape hatch.
- JS locals stay in generated module scope; exported/registered identities
  are namespaced. Imported components retain origin scope.
- A debug manifest maps generated names to source module/declaration.
- Authors never manually maintain scope prefixes.

**Reason:** Scoping is essential for many files/libraries/folders, but
manual naming would cost tokens and invite collisions. Stable readable
prefixes plus hashes balance collision safety with debugging.

### D10. Imports, facets and libraries

**Decision:**

- Named imports are the canonical default. Terminology: a *bare import* is
  `import "./x"` used only to request a style/side-effect module's effects;
  a *bare specifier* is a package name such as `ui/button`.
- Importing a component includes the markup/styles/script dependencies
  needed to use it. Importing a named utility includes only its reachable
  JS graph under the side-effect contract below.
- Where export kind does not already determine the facet, an explicit
  facet selector (default sketch: `#js` / `#css`) restricts the import.
  Facet-selector spelling is a benchmark slot; facet selection itself is not.
- Sound tree-shaking contract: removal is guaranteed only for modules/exports
  declared side-effect-free in authored package/module metadata (exact field
  syntax is a spec slot; the declaration itself is mandatory). Side effects
  are **not inferred** from arbitrary JS. Undeclared top-level effects in a
  module assumed pure may be removed, so authors must declare effectful
  modules. Component `effect` declarations are per-instance runtime
  behaviour, not module-load side effects.
- Resolution must specify, before freeze: extension/index lookup, project-root
  and alias precedence, facet-selector position, case checks, and package
  lookup. Relative (`./`, `../`), project-root (`/`) and bare specifiers are
  the three specifier kinds. Source logical paths are case-sensitive even on
  case-insensitive filesystems; the compiler verifies actual on-disk case so
  Windows/macOS/Linux agree.
- Cross-module import/component cycles are diagnosed rather than silently
  accepted in the baseline model. Self-recursive component use (D2) is the
  explicit exception. Dynamic `import()` is rejected in the baseline (D5).
- Baseline imports cover language modules only. JSON, CSS-as-JS and asset
  modules are not JS imports; assets are referenced from markup/CSS (D12)
  unless a later specified import kind is added.
- Local folder libraries and external libraries use the same import model.
  The compiler generates manifest data from source (exports, facets, public
  component props, dependencies). Authored library metadata supplies
  name/version, side-effect declarations, optional component-name
  disambiguation and optional API contract metadata. Generated manifest
  data is never hand-edited source.
- Package consumption (resolving external libraries) is required final-project
  scope. Owning a registry/package manager is a user decision and last in
  sequence; the package format/resolver contract is not optional.
- The core ships only irreducible language primitives. Browser APIs remain
  available through JS; reusable web utilities/components live in libraries.

**Reason:** This minimises both generated import tokens and context loaded
from libraries. Explicit facets prevent accidental whole-module inclusion,
while tree-shaking prevents unused code reaching output.

### D11. Canonical AI form and human-expanded form

**Decision:**

- Stored canonical source is the AI-minimal profile.
- Human-verbose syntax is a lossless generated presentation of the same AST.
- Neither profile has extra semantics or expressiveness.
- "Lossless" means: identical AST semantics, preserved comment/trivia
  attachment, and stable diagnostic span mapping. Canonical whitespace
  normalisation is expected and is not semantic loss.
- Profiles are not mixed within one canonical file.
- Guaranteed baseline workflow: read-only expanded view in editors plus
  explicit whole-file/project profile conversion by the formatter/CLI.
  An editable virtual-document expanded view is gated by a prototype
  proving diagnostics, undo, cursor stability and collapse-on-save; it is
  not promised merely because LSP can present a virtual document.
- Round-trip expand -> collapse must be property-tested.

**Reason:** Agents learn and emit one grammar. Humans are not forced to
read compressed syntax in their editor. A second independent dialect would
double documentation, parser surface and agent confusion.

### D12. Routing, output, assets, forms and safety

**Decision:**

- Output architecture is chosen, not left to file conventions alone:
  **static multi-page HTML is the baseline**. Each page is an entry that
  emits deployable HTML/CSS/JS without server rewrites. Baseline convention:
  the build entry is a named/root `index` component or the file passed to
  the build command; additional pages live under `pages/`, where
  `pages/index` maps to `/` and nested paths map to nested static routes.
  A `pages/404` component, if present, emits the static 404 document.
  Layouts are ordinary components explicitly composed by pages.
- Dynamic route segments are **not** baseline under static MPA output
  (they require server rewrites or a client router). Adding an SPA/client
  router — with its params API, link interception, navigation, head/title
  updates, deep-link/base-path deployment and shared chunks — is a
  separate user-approved architecture decision (see §8), not a spelling
  detail the design agent may assume.
- Document head: static-MPA pages have an authored way to set head content
  (at least `<title>`, meta description, stylesheet links and base path)
  without raw HTML. Only HTML-namespace document head elements are hoisted
  from the entry page's prerendered tree: exclude SVG/MathML `<title>` and
  content inside `<template>` or `<noscript>`. Merge rules (the design agent must
  specify exactly): exactly one effective title (distinct duplicates are
  diagnostics), `meta` keyed by name/property/http-equiv, deduped links and
  at most one `base`. `<base>` and security-sensitive `meta http-equiv`
  values may come only from the entry page or configuration, never from a
  layout or library component. Head content is build-time static unless a
  client-update rule is explicitly specified. Traversal order is
  deterministic and page-level values win over layout/library values.
- Initial HTML baseline: generated page HTML contains build-time
  prerendered initial component markup, not an empty mount root, wherever
  the page is statically renderable. Client JS hydrates that markup
  (adopting serialized initial state, attaching listeners and running
  effects) rather than rendering from scratch. Effects, DOM measurement
  and browser-only APIs run only on the client. Pages/components that
  cannot safely prerender (browser-only APIs, nondeterministic
  initialisation, fetch-dependent first paint) require an explicit
  client-only opt-in that emits an empty mount root, with the no-JS/SEO
  tradeoff stated in diagnostics/docs. The build-time execution sandbox,
  state serialisation, hydration-mismatch diagnostics and client-only
  opt-in syntax are must-specify (§8.2) and prototype-gated (§6).
- Prerender integration: during prerender, component effects and utility
  module-lifetime effects do not run; only deterministic top-level
  initialisation executes in the build sandbox. Each page prerenders with
  isolated module/store instances (no cross-page or cross-build leakage).
  Serialized initial state includes component state and module-scoped
  stores, is escaped for its HTML/script context, and follows the same
  CSP/Trusted Types assumptions as other generated output.
- Browser/runtime baseline: evergreen browsers at the web-platform
  "Widely Available" feature level pinned at spec freeze (exact versions/
  features are a must-specify item, §8.2), including `AbortSignal`.
  The baseline emits no polyfills; using beyond-baseline features requires
  a documented fallback or is a diagnostic.
- Optional configuration is only for entry selection, aliases, library
  roots, base path and assets where convention is insufficient.
- Normal output per entry is readable, unminified HTML/CSS/JS with source
  maps/manifests.
- Output is deterministic.
- Assets: asset resolution is defined by element and attribute context.
  Asset-bearing references such as `src`, `poster`, `srcset`, stylesheet
  `href` and CSS `url()` starting with `/` resolve from the project root;
  relative references resolve from the referring module. Navigation URLs
  such as `<a href="/about">` and form `action`s are routes/endpoints, not
  asset references. Referenced assets are emitted predictably (logical
  structure preserved; hash naming is an optimisation slot). Public-file
  directory conventions, MIME handling and JS asset imports require explicit
  spec decisions; JS asset imports are rejected in the baseline (D10).
- Shared chunking/code splitting, if added, must not change authored semantics.
- Security is contextual. Escaping rules cover HTML text, attribute values,
  URL-bearing attributes (`href`, `src`, `action`, `formaction`, `poster`,
  `cite`, `srcset` and equivalents, including SVG/MathML), CSS values and
  raw HTML. The URL policy must handle scheme obfuscation and reject dangerous
  schemes (`javascript:`, `vbscript:`, `data:text/html`, equivalents) with
  diagnostics. The design states its CSP/Trusted Types assumptions; raw HTML
  requires an explicit dangerous construct.
- Forms use native HTML elements/attributes and one-way state bindings.
  Controlled semantics must be specified for text/search/email inputs,
  `textarea`, single/multi `select`, checkbox, radio groups and file inputs
  (uncontrolled by nature), including IME composition, submit/reset,
  validation reporting and form-data collection. There is no two-way-binding
  syntax in the baseline.
- Event attributes compile to real listeners with a familiar JS `Event`
  object; they are never emitted as echoed generated-code strings.
- Semantic HTML passes through. Accessibility baseline has two owners:
  language/compiler (valid nesting, label/IDREF rewriting, focus-visible
  semantics it generates) and tooling/libraries (lint rules, focus management
  for dialogs/routes). Neither may be silently assumed away.

**Reason:** File conventions remove configuration decisions. Safe defaults
prevent the most common injection mistakes. Predictable output simplifies
debugging and agent inspection.

### D13. Tooling, diagnostics and discovery

**Decision:** The final toolchain includes:

- Formatter for canonical profile and human expansion/collapse
- `build` transpilation
- Fast `check`
- `describe` for modules/components/libraries/exports/props
- Expanded debug-output mode with dependency and scope maps
- LSP server
- VS Code extension first, other editor clients as thin LSP consumers
- User-facing test runner
- Structured JSON diagnostics with stable codes, spans, expected forms and
  correction hints
- Generated library/module manifests
- Executable examples that double as conformance tests

Minimum contracts (exact schemas are must-specify, existence is not):

- LSP baseline: publishDiagnostics, hover, definition, references,
  completion (tags/attributes/props/imports), document formatting,
  semantic tokens, and rename for local symbols/props/import bindings.
- `describe` takes a module specifier and optional symbol and returns compact
  versioned JSON: kind, facets, exports, props
  (required/default/known kind or `unknown`), dependencies, declared side effects,
  source location and schema version.
- Diagnostic JSON carries stable code, severity, profile, span, message,
  expected form and optional fix. Debug output carries a versioned manifest
  mapping source modules/names to generated files/names.

**Reason:** For agents, feedback quality is as important as syntax. Compact
diagnostics and on-demand discovery reduce retries and avoid loading whole
libraries/manuals into context.

### D14. Repository and implementation strategy

**Decision:**

- Implement the core in Rust as modular packages in one core repository:
  syntax/AST/formatter, compiler/module graph/scoping/IR, JS-facet adapter,
  HTML/CSS/JS code generators, runtime emitter, CLI, LSP and test runner.
- Editor clients live in separate repositories because their release and
  marketplace processes differ; VS Code first.
- Publish/version core packages and editor clients against a stable,
  versioned compiler/LSP interface.
- Runtime JavaScript (signals/effects/reconciliation helpers) is authored
  and tested as JavaScript/TypeScript and embedded as a versioned asset;
  it is not assembled from ad hoc Rust string fragments. Before freezing
  the compiler architecture, prototype the JS parser choice and LSP
  incrementality (analysis cost, span/comment fidelity, source maps).
- Python/other scripting languages are allowed only for small development,
  documentation or benchmarking scripts, not the compiler core.
- All paths in source are logical/canonical; OS filesystem conversion is a
  CLI/compiler responsibility for Windows/macOS/Linux compatibility.

**Reason:** A shared core repository reduces API skew while packages remain
separately publishable. Thin LSP-based editor clients avoid duplicating
language logic in every editor.

### D15. Types and contracts

**Decision:** Canonical source requires no type annotations, and the baseline
adds no static type syntax. However, every export has a first-class
contract in generated manifests/LSP. Component contracts cover props
(required/optional, defaults, known kinds or explicitly `unknown`),
callbacks/events and slots. Utility contracts cover parameters/returns,
exported binding kinds and declared side effects (no props/slots).
Contracts derive from defaults, literals and authored
metadata; whole-program type inference is not promised and "likely
signature" guessing is not a contract.

Optional JSDoc or sidecar metadata is a supported input for enriching
contracts. Whether canonical source ever gains type syntax is a benchmark
decision (section 9), not an assumption.

**Reason:** Annotations would tax every generated file and create another
error class, but agents still need reliable API contracts for discovery.
Explicit contracts plus runtime tests offer better agent economics than
either mandatory annotations or guessing.

### D16. Testing and validation

**Decision:** Testing is designed across the complete project:

- Golden source-to-output tests for every construct
- Expand/collapse round-trip property tests
- Import/facet/tree-shaking tests
- Scope-collision tests across files, folders and libraries
- Runtime tests for state, derived values, effects/cleanup, events, loops,
  keys, slots and async behaviour
- Cross-platform path/case-sensitivity tests
- LSP/CLI diagnostic tests
- DOM/rendered-output tests in the user-facing test runner, in two tiers:
  a fast JS/DOM engine for unit/logic tests and a real-browser tier for
  forms, focus, events, CSS and layout fidelity
- Security corpora (XSS/URL obfuscation/CSS injection/raw HTML) and
  cross-browser/cross-platform CI as blocking gates
- Agent benchmark tasks measuring correctness, tokens, retries and time
  under the protocol in section 9

Baseline convention: test modules are script-only modules using the
reserved `.test` module kind (exact file suffix is a later design slot); they import
the component/utility under test and a test-library assertion surface and
emit compact JSON. Exact test syntax and engine selection are gated
prototypes, but discovery, isolation, async-test support and
machine-readable results are not optional.

## 5. Alternatives considered and rejected

- **Cryptic abbreviations everywhere:** rejected because tokenizers often do
  not reward character shortening enough to offset learning/error costs.
- **Entirely invented syntax:** rejected because it wastes pretrained
  HTML/CSS/JS/Python/framework knowledge and needs far more documentation.
- **Strict invented JS subset:** rejected as the baseline because models
  will emit valid JS outside it; the pinned ECMAScript-module contract in
  D5 is the compromise.
- **Multiple public components per file:** rejected because it complicates
  imports, manifests, scoping and file ownership. Private script helpers
  remain available.
- **Explicit closing tags in canonical markup:** provisionally rejected for
  token cost; must be benchmarked because nesting errors could outweigh it.
- **Lifecycle hooks:** rejected because state/effects provide one model and
  fewer public concepts.
- **Static source types:** rejected for the baseline due token/error cost;
  inferred manifest metadata is preferred.
- **Namespace/import-everything:** rejected because it loads and emits too
  much context/code.
- **Independent human dialect:** rejected because it creates two languages;
  expanded view over one AST is stronger.
- **Separate repositories for every core tool initially:** rejected because
  version skew and duplicated API work outweigh the benefit at this stage.
- **Backend in the guaranteed core now:** excluded by explicit scope
  decision (D1). A target seam may be retained, but adding a server/SSR
  target requires explicit user approval.

## 6. Complete final-project scope and implementation sequence

This is not an MVP plan. The following are all part of the final project;
ordering only reflects dependencies and avoids rework:

1. Draft invariant grammar/AST profiles and executable example corpus.
2. Run agent benchmarks for the few syntax alternatives explicitly left open.
2a. Complete the gated prototypes for the JS parser/host contract (D5),
    reactivity/async/keys/shared stores (D6), scoping and per-instance IDs
    (D9), static-MPA initial HTML prerender/hydration including
    document-head hoisting (D12), expanded view
    (D11), and test-runner engines (D16). Record pass/fail results against
    section 9 gates before freezing grammar/AST profiles.
3. Build Rust syntax, AST, formatter and compiler API.
4. Build module graph, import/facet resolution, tree-shaking and scoping.
5. Build HTML/CSS/JS code generation and reactive runtime emission.
6. Build CLI: build, check, describe, format, expand/collapse, debug output.
7. Build conformance and runtime test foundations.
8. Build LSP server and VS Code extension.
9. Complete user-facing test runner.
10. Build first-party example/library manifests and documentation corpus.
11. Add other editor clients.
12. Add package-manager support (consumption contract required); add an owned
    registry/manager only if the user approves that product decision.
13. Apply future improvements through the slots in section 8.

## 7. Architecture seams for future improvement

Keep these interfaces stable and versioned:

- Compiler API used by CLI, LSP and test runner
- AST/IR separation from surface profiles
- Module/library manifest schema
- Import resolver interface (local now, package manager later)
- Code-generation target interface (browser frontend now; possible future
  targets later)
- Runtime helper interface (signals/effects/list reconciliation, shared
  module stores and any context mechanism)
- Diagnostic schema and stable error codes
- Editor integration exclusively through LSP/compiler APIs where practical
- Explicit version fields in compiler, manifest, diagnostic and LSP schemas
  so language evolution does not silently break tools/libraries

## 8. Explicit room for the design agent / future improvement plan

### 8.1 Invariants and user/product decisions — not the design agent's unilateral choices

- Invariants in section 3, with invariant 6 read as: selective imports always;
  tree-shaking guaranteed only under the declared side-effect contract (D10).
- Frontend-only guaranteed scope (D1, confirmed by the user). Backend/SSR
  requires explicit user approval before any design work.
- One canonical stored source form, one AST, no second dialect (D11).
- Rust-first core, multi-platform tooling, explicit library imports,
  complete-final-project scope, no MVP.
- Language name, licensing/open-source intent, package-registry/package-manager
  ownership, whether editable expanded views are a guaranteed deliverable, and
  whether type metadata becomes a committed deliverable or canonical syntax are
  user/product decisions. Optional JSDoc/sidecar metadata remains supported
  unless the user rejects it. The design agent may present options but must not silently
  decide them.
- SPA/client-router/dynamic-route capability (D12) requires explicit user
  approval.

### 8.2 Semantics the design agent must specify before implementation freezes

- ECMAScript host contract and the compiler's guaranteed analyses (D5);
  utility modules may not use top-level await (rejected in D5).
- State/derived/effect/ref/async/cancellation/key/reconciliation semantics,
  including module-scoped shared stores and the subtree context mechanism (D6).
- Browser/runtime baseline (exact evergreen versions/features) and polyfill
  policy (D12).
- Initial-HTML prerender/hydration rules under static-MPA output: build-time
  execution sandbox, state serialisation, mismatch diagnostics, client-only
  opt-in.
- Store import/mutation semantics, per-page store lifetime, prerender
  isolation, module-effect behaviour during prerender and
  state-serialization security (D6/D12).
- Static-MPA document-head management: authored mechanism, HTML-namespace
  filtering, page-only `base` and security-sensitive `meta http-equiv`,
  static-versus-reactive head updates, hydration interaction and per-page
  merge rules (D12).
- Props, fallthrough, spreads, slots, naming and recursion rules (D7).
- Scoping of classes, IDs, ID references, CSS at-rules, dynamic values and
  libraries (D9), validated by prototype.
- Import resolution, facet semantics, side-effect declarations and the
  tree-shaking contract (D10).
- Output architecture details under the static-MPA baseline, assets, forms,
  contextual escaping and URL policy (D12).
- Test-runner engines, minimum LSP capabilities, `describe`/diagnostic/debug
  schemas (D13, D16).
- Library/package contract, documentation corpus and executable examples.
- Expanded-view workflow and its lossless guarantees (D11).

### 8.3 Choices the design agent may make or improve, with evidence
1. Exact grammar tokens, keyword spellings, delimiters and file extension.
2. Indentation-only markup versus explicit closing tags, by section 9 benchmark.
3. Exact facet-selector and declaration-surface spellings, after semantics
   in 8.2 are fixed.
4. Private local components, only after a grammar/ownership prototype and
   benchmark show net benefit (D2).
5. Dynamic-route or SPA-router design, only after explicit user approval.
6. Asset hashing/minification, lint/accessibility rule sets, manifest field
   names, first-party libraries/examples, editor UX beyond the guaranteed
   baseline, linter/watch/dev-server design, and repository splitting.
7. Any additional construct, only if the same concept cannot be expressed
   clearly through existing constructs or libraries.

## 9. Validation gates before freezing details

Before exact syntax is frozen, run a pre-registered comparison: at least 24
realistic tasks, at least 3 target models available at test time, 3 runs
each, fresh contexts, identical tools/documentation; record model/tokenizer
versions. For each variant, measure:

- First-pass correctness
- Generated tokens
- Context/read tokens
- Number of tool iterations/retries
- Time and diagnostic usefulness
- Human readability of the expanded form
- Automated accessibility checks and keyboard/focus results (gate, §9 rule)

Test at least:

- Indentation-only versus explicit closing tags
- Facet-selector syntax alternatives
- Broad JS facet versus any proposed restrictions
- Canonical versus expanded source costs
- Component props/state/events/loops/slots/imports in realistic pages

Decision rule: correctness, security and accessibility regressions are gates,
not tradeoffs. "Total task cost" must be operationalised before running the
comparison: either declare one pre-registered weighted primary metric, or
require Pareto improvement across correctness, generated/read tokens,
retries/tool rounds and wall time. Under the weighted-metric route the 10%
threshold applies to the declared primary metric; under the Pareto route it
does not apply — the variant must be non-worse on every listed dimension
and strictly better beyond noise on at least one. Correctness
noninferiority is a 95% confidence interval within 2 percentage points.
Otherwise keep the more familiar/explicit form.
These thresholds are provisional defaults a future design agent or the user may tighten before
running the benchmark, not relax after seeing results.

## 10. Principal risks and mitigations

- **Model-generated nesting errors:** formatter, relative-indentation parsing,
  structured diagnostics and benchmark gate.
- **JS facet complexity:** reuse mature Rust JS parsing/AST tooling; isolate
  language transforms behind an adapter. Prototype parser coverage, spans,
  comments and scope analysis before freezing the host contract (D5).
- **Unsound static guarantees:** tree-shaking/dependency removal is promised
  only under declared side-effect contracts (D10); parser/analysis false
  negatives are tested against a real ESM corpus, never assumed away.
- **Reactivity edge cases:** executable runtime tests for effects, synchronous
  cleanup, `AbortSignal` cancellation, stale async results, untracked reads
  after `await`, keys/reorder, refs and derived chains (D6).
- **Scope leakage and duplicate IDs:** scoping prototype must cover multiple
  instances, IDREFs, dynamic classes, CSS at-rules and two library versions;
  any duplicate ID or CSS leak blocks the design (D9).
- **Scope instability after moves:** stable module IDs/manifests and migration
  tooling.
- **CSS side effects defeating tree-shaking:** explicit facet/side-effect
  declarations; component style inclusion tied to component use.
- **Routing/output mismatch:** static-MPA baseline is explicit (D12); dynamic
  segments/SPA navigation cannot be smuggled in by file naming alone.
- **Test fidelity:** two-tier JS/DOM + real-browser testing; no single engine
  is assumed sufficient for forms, focus, events, CSS or layout (D16).
- **Expanded-view divergence:** single AST, profile-specific printers and
  round-trip property tests.
- **Package ecosystem delay:** local libraries and resolver interface first;
  package manager remains final-project scope, last in sequence.
- **Overfitting one model's tokenizer:** benchmark multiple target models and
  favour familiar constructs over tokenizer hacks.
- **Scope creep:** new constructs must pass the tiny-core/library test and
  show net agent benefit.

## 11. Questions for the reviewing agent

The following questions are prioritised:

1. D1 is confirmed frontend-only. Does any remaining part of the plan
   accidentally assume request-time SSR or backend capability?
2. Is one public component per file, with private local components gated by
   prototype/benchmark, the best module unit? How is the public name derived?
3. Should canonical markup omit closing tags, or does HTML familiarity and
   nesting reliability outweigh token savings under the section 9 protocol?
4. Is the pinned ECMAScript-module script contract (D5) precise and
   implementable enough, and are the guaranteed analyses honest?
5. Are state/derived/effect, AbortSignal, refs and key rules now sufficient
   and internally consistent?
6. Is facet inference plus an explicit selector, with tree-shaking only under
   declared side-effect contracts, sound?
7. Is static-MPA output the correct baseline, and should any SPA/dynamic-route
   capability be added only by explicit user approval?
8. Is one core repository with modular packages better than separate LSP/test
   repositories from the start?
9. Are first-class exported contracts with no required source annotations the
   right baseline, or should optional metadata be a canonical input?
10. Is read-only expanded view + CLI conversion sufficient, and is an editable
    virtual document worth prototyping?
11. What important web-development semantics are still missing?
12. Which decisions should the design agent be allowed to reopen, and which should be
    treated as invariants or user decisions?

## 12. Expected review output

The reviewing agent should return:

- Keep/change/remove verdicts for D1-D16
- Any missing construct or semantic area
- Contradictions between invariants and decisions
- Stronger alternatives where they exist
- Exact text suggested for the future improvement-plan slots
- Benchmarks or prototypes needed before any decision is frozen
