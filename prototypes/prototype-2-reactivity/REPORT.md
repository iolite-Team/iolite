# Prototype 2 — Reactivity, Async Effects, Refs, Keys & Stores

**Gate:** design §12.1 row 2 (line 992); semantics §5.4–§5.8; plan §6.2a / D6.
**Date:** 2026-12-31. **Runtime:** Node `v26.15.0` on Linux (zero runtime dependencies; uses only `node:assert`, `node:fs`, `AbortController`, `queueMicrotask`, `Map`/`Set`). Expected to run on Node ≥ 18.
**Design revision read (read-only via git plumbing):** `docs/7-design-document` @ `4c92e1c91f81e134b772ff13c197cfe55f931c4b`; `docs/5-plan-prompt` @ `83f4046ac81e6c4ca337e38c916d20709e56b9a1`.
**Workdir:** `/tmp/opencode/iolite-proto2/` only. The two real checkouts were never modified (only `git show`/`git rev-parse`/`ls`/`find` reads).

---

## 1. Result at a glance

| Metric | Value |
|---|---|
| Named specs | **51** |
| Passed / failed | **51 passed / 0 failed** |
| Exact run command | `cd /tmp/opencode/iolite-proto2 && node test/run.js` |
| Saved output | `run-output.txt` (human), `test-results.json` (§9.8-shaped JSON) |
| Wall duration | **229 ms** in the saved run (`test-results.json` `durationMs`); 225–248 ms across a dozen repeated runs |
| Exit code | `0` |
| Gate metric: stale async writes after abort (with guard) | **0** (20 aborted runs, 1 final write) |
| Gate metric: `TypeError`s storing TypedArray/Map/Set/Date/… | **0** (7 exotic values) |
| Gate metric: self-trigger cap | **100 effect runs**, trap on **101st** flush (`>100` rule), exactly **1** `WL5003` |
| Gate metric: cleanups in rerun+dispose scenario | **3 runs / 3 cleanups** (0 missed) |
| Gate metric: LIS reorder on fake DOM | identity preserved `true`; **4 creates / 0 removes / 2 moves**; stable keys `a,b`; moved `c,d` |

> **Scope honesty:** the §12.1 gate says "80 adversarial tests" but the design never enumerates 80 distinct specs — it lists ~10 families. This harness implements **51 named tests** (many with multiple assertions) covering **all 10 mandated areas** plus refs, stores, and a fake-DOM keyed list. It is **not** a claim of "80/80" and it does **not** cover real-browser DOM behavior. See §7.

A separate metrics script prints the raw gate numbers:

```bash
cd /tmp/opencode/iolite-proto2 && node evidence.mjs     # saved in evidence.txt
```

---

## 2. Files created

```
/tmp/opencode/iolite-proto2/
├── package.json                 # "type":"module", zero deps, npm test -> runner
├── REPORT.md                    # this file
├── evidence.mjs                 # prints exact gate metrics
├── evidence.txt                 # saved evidence.mjs output
├── run-output.txt               # saved canonical test run (plain text)
├── test-results.json            # §9.8 schemaVersion 1.0.0 result document
├── design-full.md               # read-only copy of design.md extracted via git show
├── plan-full.md                 # read-only copy of plan.md extracted via git show
├── src/
│   ├── diagnostics.js           # WL codes, WLRuntimeError, __wl_reportError sink
│   ├── reactive.js              # state/derived/effect/ref + scheduler + freeze + cap
│   ├── keys.js                  # SameValueZero, WL5005 validation, LIS planner
│   ├── list.js                  # FakeNode + LIS-guided keyed reconciler + item/index cells
│   └── store.js                 # §5.8 read-only store handles + counter store
├── test/
│   ├── harness.js               # tiny runner (suite/test, async, timeout, JSON)
│   ├── run.js                   # imports all spec files, runs, writes JSON
│   ├── specs-core.js            # areas 1,2,3,6,8,10 + graph invariants (19 tests)
│   ├── specs-effects.js         # areas 4,5,9 + WL5004 (13 tests)
│   ├── specs-keys.js            # area 7 + LIS list (10 tests)
│   └── specs-refs-stores.js     # refs §5.6 + stores §5.8 (9 tests)
└── fixtures/
    ├── esm-binding-store.mjs    # native ESM `export let count` + mutator
    ├── esm-binding-consumer.mjs  # importer that attempts illegal assignment
    └── reactive-store.mjs        # module-singleton reactive store fixture
```

The reactive core is the lowered **runtime-helper** layer named in `plan.md` §7 ("signals/effects/list reconciliation, shared module stores"). It uses explicit `.value` handles; the authored `.wl` syntax (`let count = state(0)`, bare `count`) is compiler-transformed per design §4.3 and is not parsed here.

---

## 3. Mandated-area coverage map

| # | Mandated area (brief) | Design anchor | Named tests | Result |
|---|---|---|---|---|
| 1 | Diamond deriveds, glitch-free, single recompute/flush | §5.4 (429, 433) | `S1`, `S1b`, `S1c` | PASS |
| 2 | `Object.is`: `-0`/`+0` updates; `NaN`/`NaN` no-op | §5.4 (429) | `S2`, `S2b` (+`S2c` short-circuit) | PASS |
| 3 | Write to/in `derived` traps, no corruption | §5.4 (433), §9.5 WL5002 | `S3`, `S3b`, `S3c`, `S3d` | PASS |
| 4 | Pre-`await` tracked; post-`await` **not** tracked | §5.5.2 (441) | `S4`, `S4b`, `S4c` | PASS |
| 5 | `AbortSignal` stale-write contract (0 stale writes) | §5.5.1/3/4 (440–445) | `S5`, `S5b`, `S5c`, `S5d`, `S5e` | PASS |
| 6 | TypedArray/View/Map/Set/Date freeze safety; shallow freeze | §5.4 (430) | `S6`, `S6b`, `S6c` | PASS |
| 7 | List keys SameValueZero (`±0`, `NaN`) | §5.7.3 (461) | `S7`, `S7b`, `S7c`, `S7j` (+`S7d–i` list) | PASS |
| 8 | Self-trigger effect ends at ≤100 flush cap | §5.4.5 (436) | `S8`, `S8b` | PASS |
| 9 | Cleanup order on re-run and dispose | §5.5.3 (443), §5.6 (451), §5.10 (491) | `S9`, `S9b`, `S9c`, `S9d` | PASS |
| 10 | Batching: many writes/tick → one run, final values | §5.4.1 (432) | `S10`, `S10b` | PASS |
| + | Reactive refs + teardown ordering | §5.6 (449–451) | `R1`–`R4` | PASS |
| + | Read-only isolated stores + real ESM bindings | §5.8 (471–476) | `ST1`–`ST5` | PASS |
| + | Keyed `#for` item/index cells + LIS DOM reuse | §5.7.3 (461–463) | `S7d`–`S7i` | PASS |

---

## 4. Full per-spec results (51/51 PASS)

### `test/specs-core.js` — 19/19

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

### `test/specs-effects.js` — 13/13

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

### `test/specs-keys.js` — 10/10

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

### `test/specs-refs-stores.js` — 9/9

| Status | Test |
|---|---|
| PASS | [R1] ref starts null and is populated by Phase 2 before initial effects |
| PASS | [R2] ref null↔node transitions reactively re-run effects |
| PASS | [R3] unmount order: abort → cleanup while ref still live → then ref resets null |
| PASS | [R4] author assignment to a ref handle traps with WL2011 |
| PASS | [ST1] counter store: live derived + mutator-only writes |
| PASS | [ST2] importer bindings are read-only: .value and binding assignment trap WL2011 |
| PASS | [ST3] store instances are isolated per page/runtime |
| PASS | [ST4] real ESM imported binding assignment throws; mutator works |
| PASS | [ST5] reactive store ESM module is a cached singleton with working reactivity |

---

## 5. Exact run command and output summary

```bash
cd /tmp/opencode/iolite-proto2
node --version          # v26.15.0
node test/run.js        # exit 0
```

Last lines of the saved `run-output.txt`:

```
  ✓ [ST4] real ESM imported binding assignment throws; mutator works
  ✓ [ST5] reactive store ESM module is a cached singleton with working reactivity

Tests: 51 passed, 0 failed, 51 total (229ms)
```

`test-results.json` summary (design §9.8 shape):

```json
{"passed":51,"failed":0,"skipped":0,"total":51,"durationMs":229}
```

Per-suite counts from the JSON: `specs-core` 19/19, `specs-effects` 13/13, `specs-keys` 10/10, `specs-refs-stores` 9/9. The suite was run a dozen or more times with identical 51/0 results (durations 225–248 ms), so the async/timer specs are not observably flaky in this environment.

### Mutation checks (do the tests have teeth?)

Each mutation was applied to `src/reactive.js`, run, then reverted; the final tree is green again.

| Mutation | Result |
|---|---|
| Replace `Object.is` with `===` in state/derived equality | **2 failures**, exactly `S2` and `S2b`; 49 pass |
| Remove the tracking-frame `pop()` (post-`await` reads stay tracked) | **10 failures**, including `S1`, `S4`, `S4b`, `S4c` |
| Disable the `cycle > 100` cap | Process **hangs** in an infinite microtask chain; external `timeout 5s` kills it with exit **124** (proves the cap is load-bearing) |

---

## 6. How the semantics were implemented

- **Graph:** each state/derived/ref node has a `subs` set; each observer (derived/effect) owns a rebuilt `deps` set and a read-time `depVersions` map. A single observer stack is the tracking frame.
- **Equality:** state set and derived recompute both gate on `Object.is` (§5.4). Derived version bumps only when the recomputed value is not `Object.is`-equal; effects compare observed dependency versions and are skipped when unchanged.
- **Scheduler:** writes mark the derived closure dirty (iterative traversal with a visited set) and enqueue effects, coalesced into one `queueMicrotask` flush. A flush runs **Phase 1** (recursive/topological pull of dirty deriveds) then **Phase 3** (deduped effect queue). `mount()` runs Phase 2 jobs then the initial effect queue synchronously (§5.4.1).
- **Effects:** every run gets a fresh `AbortController`; re-run/dispose does `abort()` then the previous cleanup (§5.5.3). The tracking frame is popped in `finally` when the synchronous callback returns — for an `async` effect that is the first `await` suspension (§5.5.2). Async rejections and throwing effects/cleanups are reported and isolated (§5.10).
- **Freeze:** dev mode shallow-freezes only plain objects (`proto === Object.prototype || null`) and regular arrays; TypedArrays/DataView/ArrayBuffer/Map/Set/Date/RegExp/class instances are skipped (§5.4). `{dev:false}` models prod and the raw shallow rule.
- **Keys/lists:** `Map`/`SameValueZero` indexing; `WL5005` validation; O(n log n) LIS; a backward anchor-walk reconciler over `FakeNode` that only inserts/moves new or non-LIS slices; per-key reactive item/index cells.
- **Stores:** read-only views over the same reactive nodes with `WL2011` setters; mutators close over writable handles; a factory gives per-page isolation; a real ESM fixture independently verifies immutable import bindings.

---

## 7. Design contradictions, ambiguities, and logged decisions

Where the design text and a convenient implementation diverged, the design text was followed and the gap is logged here rather than silently resolved.

1. **§5.4 (line 430) — the `DataView` freeze rationale is factually wrong on Node 26.**
   The design says skip "TypedArrays/`DataView` (where `Object.freeze` throws `TypeError`)". Measured: `Object.freeze(new Uint8Array(2))` **does** throw `TypeError: Cannot freeze array buffer views with elements`, but `Object.freeze(new DataView(new ArrayBuffer(8)))`, `Object.freeze(new ArrayBuffer(8))`, and `Object.freeze(new Uint8Array(0))` **succeed**. `Map`/`Set`/`Date` also freeze without throwing (but freezing a `Map` does not lock `map.set`, which is why skipping them is still correct). **Decision:** follow the normative *skip list* (skip all of these), so the gate "0 `TypeError`s storing TypedArrays/`Map`/`Set`/`Date`" holds; record the rationale mismatch for a future design edit. Evidence: `evidence.txt` "Dev freeze safety".

2. **§5.7.3 (line 461) — SameValueZero indexing vs the `WL5005` NaN/duplicate rule.**
   The same sentence says keys are indexed in a JS `Map` ("`SameValueZero`, where `+0` and `-0` collide … distinct from `Object.is`") **and** that "`NaN` keys or duplicate keys (including duplicate `null`/`undefined` keys) in one pass emit diagnostic `WL5005`". The brief item 7 says "`NaN` equals `NaN` as key". These operate at two layers and the design does not spell that out. **Decision:** implement both — `sameValueZero`/`KeyIndex` prove the equality/index contract (`±0` collide, `NaN` indexes `NaN`), while `validateKeyPass` and `KeyedList.update` emit `WL5005` for NaN keys and SVZ duplicates. Consequence worth flagging: a list containing keys `[0, -0]` is simultaneously "one key" under SVZ and a **duplicate-key `WL5005`** under the validity rule. Tests `S7`/`S7b`/`S7c` pin both behaviors.

3. **§5.4.5 (line 436) vs §12.1 (line 992) — the cap unit ("flush cycles in one tick" vs "≤100 flushes") is undefined.**
   The design says "If effects trigger **>100 flush cycles in one tick** … abort … `WL5003`"; the gate table phrases it "cycle trap **<=100 flushes**". Neither "cycle" nor "tick" is defined. **Decision (logged, not normative):** one cycle = one Phase 1 + Phase 3 flush; the per-tick counter spans an unbroken chain of `queueMicrotask` flushes and resets when a flush drains with no queued work; the synchronous `mount()` flush counts as cycle 1. The check is the literal `cycle > 100`. Observed exact behavior (`S8`, `evidence.txt`): the self-triggering effect runs **100** times; the **101st** flush increments the counter to 101, trips `WL5003` with `observedCycles: 101`, aborts all controllers/cleanups, and the chain stops (a further timer wait adds 0 runs). If the intended rule was "trap at the 100th flush" (`>= 100`), the constant/check shifts by one; the literal `>100` text was followed. Whether chained microtask flushes count as "one tick" (vs one event-loop task) is also unspecified; the unbroken-chain interpretation was chosen because it makes the cap deterministic and testable.

4. **§5.5.3 (line 444) — is `null` a valid no-cleanup return?**
   "Returning an invalid non-function/non-Promise value emits dev warning `WL5004`." `undefined` (no return) is clearly the normal case; `null` is literally non-function/non-Promise but is a common cleanup sentinel. **Decision:** warn for `null` as well (literal reading); `S9e` locks "`42` and `null` warn; `undefined`, function, Promise do not". Flag for clarification.

5. **§5.4 Phase 3 (line 435) vs the `Object.is` short-circuit (line 429) — abort/cleanup of conservatively-queued effects.**
   Phase 3 says "Prior dirty effects abort their previous `AbortSignal`, run synchronous cleanups, and invoke the updated effect callback." But the scheduler enqueues effects *before* Phase 1 knows whether a derived actually changed; if the derived recomputes to an `Object.is`-equal value, the effect is not truly dirty. **Decision:** after the Phase 1 pull, an effect whose read-time dependency versions are unchanged is skipped **without** abort/cleanup/re-run (`S2c`), because line 429 says equal values "short-circuit downstream updates". The alternative (abort+cleanup+re-run every queued effect) would violate the short-circuit and cause spurious effect runs. The interaction is not explicitly specified; this is the minimal consistent reading.

6. **§5.5.4 (line 445) + plan line 339 — "stale writes dropped" is a guard/helper contract, not runtime preemption.**
   The runtime cannot cancel a JS continuation, and post-`await` writes are deliberately untracked but still execute. "0 stale async writes" holds **only** when the author checks `signal.aborted` (or passes `{signal}` to a signal-aware API). **Decision:** implement the documented guard pattern in specs and add negative control `S5d`, which proves that **without** the guard a stale continuation does write (`out === [0,1]`). No extra auto-cancelling helper was invented (the design names none). Any report claiming the core itself "drops" stale writes would overstate the design.

7. **§4.3 (lines 368–371) / §5.8 (line 471) — authored bindings vs runtime handles; compile codes not produced.**
   The real compiler rewrites bare `count`/`count += 1`/`r` into `.get()/.set()` and emits `WL2011`/`WL2014`/`WL2019`/`WL2020`. This prototype implements only the runtime helper layer with `.value`; it does not parse `.wl`, so compile-time diagnostics are not produced. Runtime traps reuse the same codes where the design assigns them to runtime behavior (`WL5002`, `WL5003`, `WL5004`, `WL5005`, and `WL2011` at the store/ref handle boundary). Native ESM import reassignment independently throws a plain `TypeError: Assignment to constant variable.` (`ST4`); in the real system the compiler would emit `WL2011` before runtime.

8. **§5.6 (line 451) — integrated `#if` teardown order needs branch lifecycle the core does not own.**
   The mandated order is "(1) `abort()`, (2) cleanups while `el` still references the live node, (3) detach and reset `el` to `null`". The primitive guarantees are proven by disposing the branch effect **before** `setRef(null)` (`R3`: `run:A → abort → cleanup:A → detach → null`). The full `#if`/`#else`/shared-ref branch orchestration and Phase 2 DOM insertion are not implemented (no compiler/DOM). Reactive ref reads (`null ↔ Node`) are implemented and tested (`R1`, `R2`), matching the `[proposed]` sentence at line 449 and the suggested edit at lines 1146–1152.

9. **§5.4 Phase 1 (line 433) — "recompute topologically" implemented as recursive pull, not a static topo sort.**
   The dirty set is walked and each dirty derived refreshes its own dirty dependencies first, so recomputation is topological and each derived computes at most once per flush (`S1`, `S1c`). Static dependency cycles (`WL2020`) remain a compiler concern; runtime cycles throw `WL5002` (`S3d`).

10. **Harness scheduling artifact (not a design conflict):** `effect()` both enqueues and schedules a microtask; `mount()` then drains the initial queue synchronously per §5.4.1, leaving the already-queued microtask to execute as an empty no-op flush. No extra effect run results; noted so future readers do not mistake it for a second cycle.

11. **§12.1 (line 992) — "80 adversarial tests" is not an enumerated corpus.**
    The row names roughly ten families and a set of gate metrics, not 80 numbered specs. This prototype therefore reports **51 named tests**, not "80/80". The number 80 should be treated as the planned corpus size to be authored when the compiler/DOM tiers exist, not a spec list that can be mechanically checked off here.

---

## 8. What remains unproven vs the full §12.1 Prototype 2 gate

**Covered at the runtime-algorithm level (this prototype):** diamond/`Object.is`/traps/cap/batching; the exact async tracking boundary; `AbortSignal` races and cleanup ordering; freeze safety; SVZ keys + `WL5005`; LIS planning and node/move accounting on a fake DOM with reactive item/index cells; reactive refs and primitive teardown order; read-only isolated stores plus real ESM binding behavior.

**Not covered / explicitly unproven:**

- **The literal 80-spec corpus and its "100% pass across all 80" claim** — only 51 named tests exist here, and the 80 are not enumerated in the design.
- **Real DOM reconciliation (the largest gap).** `list.js` uses an in-memory `FakeNode`; it proves key/LIS/identity/move *logic*, not browser behavior. Still unproven: comment anchors (`<!--fi-->`/`<!--/fi-->`), zero-wrapper multi-node fragments, component roots moving atomically, `createElementNS` table/SVG/MathML construction (§5.7.1/5.7.5), exact DOM node reuse in a real engine, and preservation of input focus, scroll offset, and CSS animations (§5.7.3).
- **Reactive `#for item, idx` through compiled markup and real per-item component instances/props** — modeled as reactive cells + a fake item view only.
- **Refs on real elements**, `#if`/`#else` shared-ref departure/entry ordering in the reconciler, the scalar-ref-in-`#for` compile ban `WL3006`, and refs inside `<slot>` (§5.6).
- **Stores compiled from actual `.wl` utility modules**, hydration adoption of serialized store state (§7.3), and per-page isolation inside the prerender VM / real browser loads (only factory isolation and a Node ESM fixture are shown).
- **Phase 2 DOM/ref sync "before paint" timing** — Node has no paint; the microtask checkpoint is the analog. No layout/paint/focus measurement.
- **`window.__wlOnError` / dev-overlay routing** — only the `globalThis.__wl_reportError` function hook and an in-runtime sink are exercised (`S8b`); the `console.error` fallback path and overlay are not.
- **Compile-time diagnostics** `WL2014` (nested mutation), `WL2019` (write in derived), `WL2020` (static cycle), `WL3005`/`WL3006` (ref rules) — no parser/compiler in this prototype.
- **Unkeyed `#for` as a separate reconciler** — index-key identity is emulated by feeding the index as the key (`S7i`); the dedicated index-identity path and `WL3007` warning are not implemented.
- **Scale/performance** (large-list move counts at n=10k, memory, flush latency) and the Prototype 6 two-tier runner (happy-dom/linkedom/Playwright) are out of scope.
- **Props reactivity, slots, and component instance lifecycle** (§5.1–5.3) are adjacent D6 concerns but were not required for the 10 mandated specs and are not implemented.

---

## 9. Reproduction

```bash
# No installs, no network. Node >= 18 (developed on v26.15.0).
cd /tmp/opencode/iolite-proto2
node test/run.js      # 51 passed / 0 failed; writes test-results.json
node evidence.mjs     # prints the gate metrics; compare with evidence.txt
```

The runner exits non-zero if any spec fails, so it is CI-friendly. Delete the directory to remove all artifacts; nothing outside it was written.
