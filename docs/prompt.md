You are a senior programming-language designer, compiler architect, runtime designer, and developer-tooling planner.

Your task: using the attached plan (`plan.md`) as the primary input, produce the complete design for this project as one single Markdown document.

The attached plan is the source of truth for context, goals, decisions D1–D16, invariants, prototype gates, decision rights (§8) and the validation protocol (§9). Read it in full before answering. If the plan content is not available to you, say exactly that instead of inventing a replacement.

## Hard constraints

- This is a design-and-prototype task for the **complete final project**. There is no MVP and no reduced first release. Implementation order may be sequenced by dependency, but scope must remain complete.
- **D1 is settled:** frontend-only, confirmed by the user. Request-time SSR/backend/database/API-server functionality is excluded. Build-time static prerendering and hydration are part of the frontend baseline. Do not reopen D1.
- **§8.1 items other than D1 remain user/product decisions.** Language name, licensing/open-source intent, package-registry/package-manager ownership, whether editable expanded views are a guaranteed deliverable, whether type metadata becomes a committed deliverable or canonical syntax, and any SPA/client-router/dynamic-route capability: propose options, tradeoffs and a recommended default, but do not present any of them as decided. Optional JSDoc/sidecar metadata is already supported by the plan unless the user rejects it.
- **Do not freeze grammar, runtime or implementation.** The §6 prototype gates must be satisfied or explicitly carried as provisional decisions with pass/fail criteria. The plan is not an implementation-ready specification and your output must not present it as one.
- Core implementation is Rust-first; small supporting scripts may use Python or other scripting languages. All tooling must be multi-platform (Windows/macOS/Linux).
- Optimise for total AI-agent task cost: tokens generated, context read, documentation/examples loaded, retries/tool rounds, correctness and risk — not character count alone.
- Preserve the plan's invariants unless you identify a concrete contradiction; if you recommend changing an invariant, say so explicitly with evidence.

## Deliverable format

Return **one single Markdown document**, save-ready as a design file, with stable numbered sections. If it is too long for one reply, continue it in sequentially numbered parts (Part 1/N, Part 2/N, ...) that concatenate into the same document. Do not split it into separate documents per topic.

Tiny illustrative syntax examples and prototype snippets are allowed. Do not write the production implementation.

For every significant claim, label it as one of: **settled** (from the plan), **proposed** (your design choice), **provisional** (gated by a prototype/benchmark), or **user decision** (§8.1). Never present a provisional item as settled.

## Required contents of the design document

1. **Executive summary and readiness** — what is designed, what is provisional, what still blocks freezing.
2. **Goals, non-goals and invariants** — restated briefly from the plan.
3. **Language design** — surface profiles (AI-minimal canonical and human-expanded), grammar tokens/keywords/delimiters, file prologue and facet order, markup syntax, directives, interpolation, events, props, slots, imports/exports, comments/trivia. Treat indentation-only markup as a benchmark-gated hypothesis against explicit closing tags.
4. **Script host contract** — pinned ECMAScript edition proposal, module mode, accepted/rejected syntax (including `eval`/`with`/`Function`/indirect eval, `import()`, `import.meta`, top-level await in all modules, JSX/TS), transformed declarations, and exactly which static analyses are guaranteed.
5. **Semantics** — component instances; required/default props and evaluation order; attribute fallthrough, class/style merging and spread rules; slot assignment, fallback, forwarding and (baseline: no slot data); reactivity (`state`/`derived`/`effect` placement, batching, `Object.is` equality); `AbortSignal` async-effect contract and tracking before/after `await`; refs and timing; list/key/reconciliation rules; shared stores (read-only imported bindings + exported mutators, per-page lifetime); subtree context mechanism; error propagation; DOM-access escape hatch.
6. **Compiler architecture (Rust)** — package layout, parser choice evaluation, AST/IR, module graph, import resolution (specifier kinds, precedence, case-sensitive logical paths), facet selection, side-effect contract and sound tree-shaking, cycle rules including the self-recursion exception, scoping/IDs/IDREF rewriting/CSS at-rule policy/dynamic-class diagnostics/package-aware identity, and HTML/CSS/JS code generation with the runtime as a versioned JS/TS asset.
7. **Output architecture** — static-MPA baseline: page/entry conventions, 404, document-head hoisting (HTML-namespace only; exclude SVG/MathML `<title>` and `<template>`/`<noscript>` content; page/configuration-only `<base>` and security-sensitive `meta http-equiv`; deterministic merge rules; static vs reactive head), initial prerendering and hydration (build sandbox, isolated per-page stores, effect behaviour during prerender, state serialization with HTML/script-context escaping and CSP/Trusted Types assumptions, hydration-mismatch diagnostics, client-only opt-in and its no-JS/SEO tradeoff), browser/runtime baseline and polyfill policy, asset resolution by element/attribute context (navigation URLs are not assets), controlled-form semantics, contextual escaping and full URL policy.
8. **Human-expanded form** — precise lossless definition (semantics, comments/trivia, diagnostic spans), read-only expanded view + CLI conversion as the guaranteed baseline, and the editable virtual-document workflow as a prototype gate.
9. **Tooling contracts** — CLI commands (`build`, `check`, `describe`, format, expand/collapse, debug output), formatter, minimum LSP capabilities, `describe` query/output schema (known kind or `unknown`), diagnostic JSON schema, debug-output manifest schema, VS Code-first thin editor clients, and the two-tier test runner (fast JS/DOM plus real-browser tier).
10. **Libraries and packages** — core/library boundary, generated vs authored manifest authority, first-party library strategy, package format/resolver/versioning contract for package consumption, and options for registry/package-manager ownership as a user decision.
11. **Repository and implementation plan** — modular Rust core packages, separate editor repositories, versioning of compiler/manifest/diagnostic/LSP schemas, and the complete-project implementation sequence by dependency (not an MVP cut).

## Prototypes and benchmarks (§6/§9)

For each gated prototype — JS parser/host contract, reactivity/async/keys/shared stores, scoping/per-instance IDs, static-MPA prerender/hydration including document-head hoisting, expanded-view workflow, and test-runner engines — provide:

- the exact experiment (tasks/corpus/scenarios),
- metrics and pass/fail criteria from §9,
- the decision it gates,
- results **only if you have actual evidence**; otherwise mark the decision provisional and state the expected evidence required. Never fabricate benchmark or prototype results.

Also specify the pre-registered agent benchmark for syntax variants (indentation vs explicit closing tags, facet-selector spellings, JS-facet breadth, canonical type syntax vs optional contracts, minimal vs expanded costs), using the §9 decision rule: weighted primary metric with the 10% threshold, or Pareto improvement (non-worse on every dimension, strictly better beyond noise on at least one), with correctness/security/accessibility as gates.

## Decision log and open items

End with:

- A decision table: every major decision marked settled / proposed / provisional-pending-gate / user-decision.
- §8.1 user-decision options with a recommended default each, explicitly undecided.
- Remaining blockers to freezing grammar/runtime/implementation, ranked by severity.
- Exact suggested edits to `plan.md` where your design supersedes it.

Do not ask the user questions inside the design document; record open items as gated slots or user decisions.
