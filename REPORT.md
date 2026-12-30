# Prototype 2 Reactivity Harness Report (§12.1 Row 2)

**Gate:** design §12.1 row 2; semantics design §5.4–§5.8; plan §6.2a / D6.
**Milestone:** v0.1.0
**Status:** Provisional (Evidence Collected)
**Date:** 2026-12-30
**Runtime:** Node `v24.24.0` on Linux (zero runtime dependencies; imports only Node builtins `node:assert/strict`, `node:fs`, `node:path`, `node:url`; scheduling primitives come from standard globals such as `AbortController`, `queueMicrotask`, `Map`, `Set`). Expected to run on Node ≥ 18.
**Design source:** the design revision carrying §5.4–§5.8 and §12.1 (the in-tree `docs/design.md` does not yet contain those sections).

---

## 1. Result at a glance

| Metric | Value |
|---|---|
| Named specs | **51** |
| Passed / failed | **51 passed / 0 failed** |
| Exact run command | `node harness/test.js` (from the repo root) |
| Exit code | `0` |
| Gate metric: stale async writes after abort (with guard) | **0** (20 aborted runs, 1 final write) |
| Gate metric: `TypeError`s storing TypedArray/`Map`/`Set`/`Date`/… | **0** (7 exotic values) |
| Gate metric: self-trigger cap | **100** effect runs, trap on the **101st** flush (`>100` rule), exactly **1** `WL5003` |
| Gate metric: cleanups in rerun+dispose scenario | **3** runs / **3** cleanups (0 missed) |
| Gate metric: LIS reorder on fake DOM | node identity preserved; **4** creates / **0** removes / **2** moves |

> **Scope honesty:** the §12.1 row says "80 adversarial tests", but the design never enumerates 80 distinct specs — it names ~10 families plus refs, stores and a keyed list. This harness implements **51 named tests** (many with multiple assertions) covering all 10 mandated areas plus refs, stores, and a fake-DOM keyed list. It is **not** a claim of "80/80" and it does not cover real-browser DOM behavior. See §7.

---

## 2. Exact Run Commands

- **Node harness test suite (51 named specs):**
  ```bash
  node harness/test.js
  ```
- **Node evidence script (gate metrics behind the pass/fail specs):**
  ```bash
  node harness/evidence.mjs
  ```
- **Project test suite (Python + Node subprocess integration):**
  ```bash
  /usr/bin/python3 -m unittest discover -s tests -v
  ```

---

## 3. Files Created

```
harness/
├── package.json                 # "type":"module", zero deps, npm scripts
├── diagnostics.js               # WL codes, WLRuntimeError, __wl_reportError sink
├── reactive.js                  # state/derived/effect/ref + scheduler + freeze + cap
├── keys.js                      # SameValueZero, WL5005 validation, LIS planner
├── list.js                      # FakeNode + LIS-guided keyed reconciler + item/index cells
├── store.js                     # §5.8 read-only store handles + counter store
├── harness.js                   # tiny runner (suite/test, async, timeout)
├── test.js                      # spec entry point: imports all spec files, runs
├── evidence.mjs                 # prints the exact gate metrics
├── specs-core.js                # areas 1,2,3,6,8,10 + graph invariants (19 tests)
├── specs-effects.js             # areas 4,5,9 + WL5004 (13 tests)
├── specs-keys.js                # area 7 + LIS list (10 tests)
├── specs-refs-stores.js         # refs §5.6 + stores §5.8 (9 tests)
└── fixtures/
    ├── esm-binding-store.mjs    # native ESM `export let count` + mutator
    ├── esm-binding-consumer.mjs # importer that attempts illegal assignment
    └── reactive-store.mjs       # module-singleton reactive store fixture
```

The reactive core is the lowered **runtime-helper** layer named in plan.md §7 ("signals/effects/list reconciliation, shared module stores"). It uses explicit `.value` handles; the authored `.wl` syntax (`let count = state(0)`, bare `count`) is compiler-transformed per design §4.3 and is not parsed here.

---

## 4. Per-Spec Results (51 / 51 PASS)

### `harness/specs-core.js` — 19/19

| Status | Test |
|---|---|
| PASS | [S1] diamond deriveds recompute once each and effect sees consistent values |
| PASS | [S1b] diamond under a synchronous write burst still flushes once with final values |
| PASS | [S1c] effect reading only the top diamond derived still gets one glitch-free run |
| PASS | [S2] Object.is: +0 vs -0 triggers; identical values short-circuit |
| PASS | [S2b] Object.is: NaN vs NaN does not trigger (state and derived) |
| PASS | [S2c] a queued effect skipped by Object.is short-circuit is NOT re-run or cleaned up |
| PASS | [S3] state write inside derived throws WL5002 before mutating |
| PASS | [S3b] assigning to a derived handle inside an effect traps and is isolated |
| PASS | [S3c] assigning to a derived inside another derived traps |
| PASS | [S3d] runtime derived dependency cycle throws WL5002 instead of overflowing |
| PASS | [S6] storing TypedArray/DataView/Map/Set/Date/ArrayBuffer never throws |
| PASS | [S6b] plain objects/arrays are shallow-frozen in dev; nested objects are not |
| PASS | [S6c] prod runtime keeps the shallow rule: nested mutation does not trigger |
| PASS | [S8] self-triggering effect is stopped by the WL5003 cap |
| PASS | [S8b] WL5003 is delivered to globalThis.__wl_reportError |
| PASS | [S10] multiple synchronous writes batch into one effect run with final values |
| PASS | [S10b] writes in separate ticks produce separate runs |
| PASS | [S11] conditional reads unsubscribe the inactive derived |
| PASS | [S12] disposed effect unsubscribes and never runs again |

### `harness/specs-effects.js` — 13/13

| Status | Test |
|---|---|
| PASS | [S4] only reads before the first await are tracked |
| PASS | [S4b] interleaved async effects do not cross-track post-await reads |
| PASS | [S4c] reads inside a .then continuation are also untracked (sync frame boundary) |
| PASS | [S5] stale run after abort writes 0 times; latest run writes once |
| PASS | [S5b] dispose aborts the in-flight run and its late write is dropped |
| PASS | [S5c] { signal } passed to a fetch-like API rejects the stale request (0 writes) |
| PASS | [S5d] NEGATIVE CONTROL: without the abort guard a stale write does land (author responsibility) |
| PASS | [S5e] each effect invocation gets a fresh AbortController/signal |
| PASS | [S9] abort fires before cleanup, which runs before the next invocation |
| PASS | [S9b] cleanup runs on dispose even with no re-run |
| PASS | [S9c] a throwing cleanup is isolated; later cleanups/effects still run |
| PASS | [S9d] a throwing effect is isolated so queued effects still run |
| PASS | [S9e] WL5004 for non-function/non-Promise return; function/Promise/undefined allowed |

### `harness/specs-keys.js` — 10/10

| Status | Test |
|---|---|
| PASS | [S7] key equality is SameValueZero: +0/-0 collide, NaN equals NaN |
| PASS | [S7b] Map-backed KeyIndex exhibits SVZ lookup for zeros and NaN |
| PASS | [S7c] WL5005 validation: +0/-0 duplicates, NaN keys, null/undefined duplicates |
| PASS | [S7d] LIS indices and keyed reorder plan are correct |
| PASS | [S7e] keyed reorder reuses every node, moves exactly the non-LIS keys |
| PASS | [S7f] reactive item/index cells update text in place after reorder |
| PASS | [S7g] removal disposes item effects and detaches nodes; creation appends |
| PASS | [S7h] duplicate keys in a list pass emit WL5005 through the runtime |
| PASS | [S7i] index keys model unkeyed identity: in-place updates, zero moves |
| PASS | [S7j] symbol and stable object identity keys work; shape-equal objects differ |

### `harness/specs-refs-stores.js` — 9/9

| Status | Test |
|---|---|
| PASS | [R1] ref starts null and is populated by Phase 2 before initial effects |
| PASS | [R2] ref null<->node transitions reactively re-run effects |
| PASS | [R3] unmount order: abort -> cleanup while ref still live -> then ref resets null |
| PASS | [R4] author assignment to a ref handle traps with WL2011 |
| PASS | [ST1] counter store: live derived + mutator-only writes |
| PASS | [ST2] importer bindings are read-only: .value and binding assignment trap WL2011 |
| PASS | [ST3] store instances are isolated per page/runtime |
| PASS | [ST4] real ESM imported binding assignment throws; mutator works |
| PASS | [ST5] reactive store ESM module is a cached singleton with working reactivity |

---

## 5. Gate Metrics

From `node harness/evidence.mjs`:

| Metric | Value |
|---|---|
| Diamond (1 root write) | derived computes B/C/D: 2/2/2 (each +1 after update); effect runs total 2 |
| `Object.is` / `SameValueZero` probes | `Object.is(+0,-0)` false; `Object.is(NaN,NaN)` true; `SameValueZero(+0,-0)` true; `SameValueZero(NaN,NaN)` true |
| Cycle cap (self-trigger) | `MAX_FLUSH_CYCLES` 100; effect runs before trap 100; scheduler flush cycles 101; WL5003 diagnostics 1; `WL5003 observedCycles` 101; runtime tripped true |
| AbortSignal stale-write race (20 aborts) | aborted stale continuations 20; **stale writes from aborted runs 0**; total state writes 1; latest value written 20 |
| Cleanup ordering | event sequence `run:0 -> abort:0 -> cleanup:0 -> run:1 -> abort:1 -> cleanup:1 -> run:2 -> abort:2 -> cleanup:2`; effect runs / cleanups 3 / 3 |
| Dev freeze safety | TypeErrors storing 7 exotic values 0; plain object frozen / nested frozen true / false; array frozen true; freeze-failure diagnostics 0 |
| Keys | WL5005 reasons for `[0,-0,NaN,NaN,"x","x"]`: duplicate-key, nan-key, nan-key, duplicate-key, duplicate-key; LIS `[3,0,2,1]` -> indices `1,3` |
| Keyed list LIS reorder `[a,b,c,d]` -> `[d,a,c,b]` | final DOM key order `d,a,c,b`; node identity fully preserved true; creates / removes / moves 4 / 0 / 2; LIS stable keys `a,b`; moved keys `c,d` |
| Batching (30 writes in one tick) | effect runs (1 initial + 1 batched) 2 |

Recorded test-run summary: `Tests: 51 passed, 0 failed, 51 total (~170 ms in the recorded run; durations vary run to run)`.

---

## 6. Design Contradictions, Ambiguities, and Logged Decisions

Where the design text and a convenient implementation diverged, the design text was followed and the gap is logged here rather than silently resolved.

1. **§5.4 (Shallow State Rule) — the `DataView` freeze rationale is factually wrong on Node.**
   The design says to skip TypedArrays/`DataView` "(where `Object.freeze` throws `TypeError`)". Measured on this runtime: `Object.freeze(new Uint8Array(2))` throws, but `Object.freeze(new DataView(new ArrayBuffer(8)))`, `Object.freeze(new ArrayBuffer(8))`, and `Object.freeze(new Map()/Set()/Date)` all succeed. **Decision:** follow the normative *skip list* (skip all of these), so the gate "0 `TypeError`s storing TypedArrays/`Map`/`Set`/`Date`" holds. Evidence: `harness/evidence.mjs` "Dev freeze safety".

2. **§5.7.3 (List keys) — SameValueZero indexing vs the `WL5005` NaN/duplicate rule.**
   The same sentence says keys are indexed in a JS `Map` (`SameValueZero`, where `+0` and `-0` collide — distinct from `Object.is`) **and** that "`NaN` keys or duplicate keys (including duplicate `null`/`undefined` keys) in one pass emit diagnostic `WL5005`". The design does not spell out that these operate at two layers. **Decision:** implement both — `sameValueZero`/`KeyIndex` prove the equality/index contract (`±0` collide, `NaN` indexes `NaN`), while `validateKeyPass` and the keyed-list update emit `WL5005` for NaN keys and SVZ duplicates (keys `[0, -0]` is one key under SVZ and a duplicate under the validity rule). Tests `[S7]`, `[S7b]`, `[S7c]`, `[S7h]` pin both behaviors.

3. **§5.4.5 vs §12.1 — the cap unit is undefined.** The design says "If effects trigger **>100 flush cycles in one tick** … abort … `WL5003`"; the gate table phrases it "cycle trap **<=100 flushes**". **Decision (logged, not normative):** one cycle = one Phase 1 + Phase 3 flush; the per-tick counter spans an unbroken chain of `queueMicrotask` flushes and resets when a flush drains with no queued work; the check is the literal `cycle > 100`. Observed: the self-triggering effect runs 100 times; the 101st flush trips `WL5003` with `observedCycles: 101` and aborts the chain.

4. **`§5.5.3` — is `null` a valid no-cleanup return?** "Returning an invalid non-function/non-Promise value emits dev warning `WL5004`." `undefined` (no return) is clearly the normal case; `null` is literally non-function/non-Promise but is a common cleanup sentinel. **Decision:** warn for `null` as well; `undefined`, function, and Promise do not warn (`[S9e]`).

5. **`§5.4` Phase 3 vs the `Object.is` short-circuit.** Phase 3 says "Prior dirty effects abort their previous `AbortSignal`, run synchronous cleanups, and invoke the updated effect callback", but the scheduler enqueues effects before Phase 1 knows whether a derived changed. **Decision:** after the Phase 1 pull, an effect whose read-time dependency versions are unchanged is skipped **without** abort/cleanup/re-run (`[S2c]`), because line 429 says equal values "short-circuit downstream updates".

6. **`§5.5.4` + plan line 339 — "stale writes dropped" is a guard/helper contract, not runtime preemption.** The runtime cannot cancel a JS continuation, and post-`await` writes are deliberately untracked but still execute. "0 stale async writes" holds **only** when the author checks `signal.aborted` (or passes `{signal}` to a signal-aware API). **Decision:** implement the documented guard pattern in the specs and add the negative control `[S5d]`, which proves that without the guard a stale continuation does write.

7. **`§4.3` / §5.8 — authored bindings vs runtime handles; compile codes not produced.** The real compiler rewrites bare `count`/`count += 1`/`r` into `.value` get/set and emits `WL2011`/`WL2014`/`WL2019`/`WL2020`. This prototype implements only the runtime helper layer with `.value`; it does not parse `.wl`, so compile-time diagnostics are not produced. Runtime traps reuse the design codes where the design assigns them to runtime behavior (`WL5002`, `WL5003`, `WL5004`, `WL5005`, and `WL2011` at the store/ref handle boundary). Native ESM import reassignment independently throws a plain `TypeError: Assignment to constant variable.` (`[ST4]`).

8. **`§5.6` — integrated `#if` teardown order needs branch lifecycle the core does not own.** The mandated order is "(1) `abort()`, (2) cleanups while `el` still references the live node, (3) detach and reset `el` to `null`". The primitive guarantees are proven by disposing the branch effect **before** `setRef(null)` (`[R3]`). The full `#if`/`#else`/shared-ref branch orchestration and Phase 2 DOM insertion are not implemented.

9. **§5.4 Phase 1 — "recompute topologically" implemented as recursive pull, not a static topo sort.** The dirty set is walked and each dirty derived refreshes its own dirty dependencies first, so recomputation is topological and each derived computes at most once per flush (`[S1]`, `[S1c]`). Static dependency cycles (`WL2020`) remain a compiler concern; runtime cycles throw `WL5002` (`[S3d]`).

10. **Harness scheduling artifact (not a design conflict).** `effect()` both enqueues and schedules a microtask; `mount()` then drains the initial queue synchronously per §5.4.1, leaving the already-queued microtask to execute as an empty no-op flush. No extra effect run results; noted so future readers do not mistake it for a second cycle.

11. **§12.1 — "80 adversarial tests" is not an enumerated corpus.** The row names roughly ten families and a set of gate metrics, not 80 numbered specs. This prototype therefore reports **51 named tests**, not "80/80".

---

## 7. Remaining Gaps vs. Full §12.1 Gate

**Covered at the runtime-algorithm level (this prototype):** diamond/`Object.is`/traps/cap/batching; the exact async tracking boundary; `AbortSignal` races and cleanup ordering; freeze safety; SVZ keys + `WL5005`; LIS planning and node/move accounting on a fake DOM with reactive item/index cells; reactive refs and primitive teardown order; read-only isolated stores plus real ESM binding behavior.

**Not covered / explicitly unproven:**

- **The literal 80-spec corpus and its "100% pass across all 80" claim** — only 51 named tests exist here, and the 80 are not enumerated in the design.
- **Real DOM reconciliation (the largest gap).** `harness/list.js` uses an in-memory `FakeNode`; it proves key/LIS/identity/move *logic*, not browser behavior. Still unproven: comment anchors (`<!--fi-->`/`<!--/fi-->`), zero-wrapper multi-node fragments, component roots moving atomically, `createElementNS` table/SVG/MathML construction (§5.7.1/§5.7.5), exact DOM node reuse in a real engine, and preservation of input focus, scroll offset, and CSS animations (§5.7.3).
- **Reactive `#for item, idx` through compiled markup and real per-item component instances/props** — modeled as reactive cells + a fake item view only.
- **Refs on real elements**, `#if`/`#else` shared-ref departure/entry ordering in the reconciler, the scalar-ref-in-`#for` compile ban `WL3006`, and refs inside `<slot>` (§5.6).
- **Stores compiled from actual `.wl` utility modules**, hydration adoption of serialized store state (§7.3), and per-page isolation inside the prerender VM / real browser loads (only factory isolation and a Node ESM fixture are shown).
- **Phase 2 DOM/ref sync "before paint" timing** — Node has no paint; the microtask checkpoint is the analog. No layout/paint/focus measurement.
- **`window.__wlOnError` / dev-overlay routing** — only the `globalThis.__wl_reportError` function hook and an in-runtime sink are exercised (`[S8b]`); the `console.error` fallback path and overlay are not.
- **Compile-time diagnostics** `WL2014` (nested mutation), `WL2019` (write in derived), `WL2020` (static cycle), `WL3005`/`WL3006` (ref rules) — no parser/compiler in this prototype.
- **Unkeyed `#for` as a separate reconciler** — index-key identity is emulated by feeding the index as the key (`[S7i]`); the dedicated index-identity path and the `WL3007` warning are not implemented.
- **Scale/performance** (large-list move counts at n=10k, memory, flush latency) and the Prototype 6 two-tier runner (happy-dom/linkedom/Playwright) are out of scope.
- **Props reactivity, slots, and component instance lifecycle** (§5.1–§5.3) are adjacent D6 concerns but were not required for the 10 mandated specs and are not implemented.

---

## 8. Reproduction

```bash
# No installs, no network. Node >= 18 (developed on v24.24.0).
node harness/test.js     # 51 passed / 0 failed; prints "ALL 51 ADVERSARIAL TESTS PASSED SUCCESSFULLY!"
node harness/evidence.mjs # prints the gate metrics
/usr/bin/python3 -m unittest discover -s tests -v
```

The runner exits non-zero if any spec fails, so it is CI-friendly.

---

## 9. Issue #3 — Better Discoverability (Milestone v0.1.0)

To maximize discoverability (`iolite-Team/iolite#3`), package keywords / metadata tags and git tags have been expanded to 20 items:
- **Package keywords (`harness/package.json`)**: 20 descriptive keywords (`iolite`, `iolite-language`, `ai-first`, `ai-agents`, `transpiler`, `html-css-js`, `reactivity`, `signals`, `effects`, `parser`, `lexer`, `compiler`, `dsl`, `zero-boilerplate`, `single-file`, `canonical-formatter`, `lsp`, `frontend`, `ecosystem`, `v0.1.0`).
- **Git tags**: 20 semantic and topic-based tags created in the repository.
