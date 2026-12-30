// Minimal Iolite reactive runtime — Prototype 2.
//
// Implements the runtime-helper seam named in plan.md §7 ("signals/effects/
// list reconciliation, shared module stores") at the *lowered IR* level:
// handles expose `.value` get/set, whereas the authored language (design
// §4.3) rewrites bare `count` reads/writes to these get/set calls.
//
// Semantics implemented from design.md:
//   §5.4  Object.is equality; shallow dev freeze; three-phase microtask
//         batching; Phase-1 topological derived pull; WL5002 write/cycle trap;
//         >100 flush-cycle re-entrancy cap -> WL5003.
//   §5.5  per-run AbortController; pre-/post-await tracking boundary;
//         sync cleanup runs right after abort(); async effects use signal;
//         WL5004 invalid return.
//   §5.6  reactive ref cells, runtime-only Phase-2 population, teardown order.
//   §5.10 effect error isolation (remaining effects/cleanups still run).

import { CODES, WLRuntimeError, emitDiagnostic } from './diagnostics.js';

export const MAX_FLUSH_CYCLES = 100; // §5.4.5: trap when cycles exceed 100.

// Handles <-> graph nodes (so readonly/ref runtime ops can reach the node
// without exposing it to authored code).
const handleNodes = new WeakMap();

function isPlainObject(v) {
  if (v === null || typeof v !== 'object') return false;
  const proto = Object.getPrototypeOf(v);
  return proto === Object.prototype || proto === null;
}

// §5.4 Shallow State Rule: dev builds shallow-freeze plain objects and
// regular Arrays stored in state; skip TypedArrays/DataView, Map/Set/Date,
// DOM nodes and class instances. The normative rule is the *skip list*; the
// design's claim that Object.freeze throws for DataView is not true on
// Node 26 (it throws only for non-empty array-buffer views) — see REPORT.md.
function devFreezeIfNeeded(value, dev, report) {
  if (!dev || value === null || typeof value !== 'object') return value;
  const shouldFreeze = isPlainObject(value) || Array.isArray(value);
  if (!shouldFreeze) return value;
  try {
    Object.freeze(value);
  } catch (err) {
    // Defensive: a proxy or exotic plain-looking object could still throw.
    // Never let freezing break a state write (gate: 0 TypeErrors storing
    // exotic/collection values).
    report?.('WL_FREEZE_FAILED', `dev Object.freeze failed: ${err?.message}`, {
      phase: 'state-freeze',
      errorName: err?.name,
    });
  }
  return value;
}

export function createRuntime(options = {}) {
  const dev = options.dev !== false; // dev freeze on unless explicitly prod.
  const diagnostics = [];
  const sink = options.onDiagnostic;

  function report(code, message, extra = {}) {
    const record = emitDiagnostic(
      { code, message, moduleId: options.moduleId ?? 'proto2-harness', ...extra },
      (d) => {
        diagnostics.push(d);
        if (typeof sink === 'function') sink(d);
      },
    );
    return record;
  }

  // ---------------------------------------------------------------------------
  // Reactive graph + dynamic tracking frame.
  //
  // `trackingStack` is the single current-observer stack. For an async effect
  // the frame is popped when the synchronous call returns (including at the
  // first await), exactly per §5.5.2, so post-await reads see an empty stack
  // and are not tracked.
  // ---------------------------------------------------------------------------
  const trackingStack = [];
  const currentObserver = () => trackingStack[trackingStack.length - 1] ?? null;

  // ---------------------------------------------------------------------------
  // Scheduler state (one scheduler per runtime => one component/page scope).
  // ---------------------------------------------------------------------------
  const effectQueue = new Set(); // effects awaiting their next run
  const dirtyDerived = new Set(); // deriveds marked dirty, pulled in Phase 1
  const allEffects = new Set();
  const phase2Jobs = [];

  let scheduled = false; // a queueMicrotask flush is pending
  let flushing = false; // inside runOneFlush (sync drain)
  let cycle = 0; // flush cycles in the current unbroken chain ("one tick")
  let tripped = false; // WL5003 terminal for this runtime
  let mounted = false;

  const stats = {
    effectRuns: 0,
    cleanupRuns: 0,
    flushCycles: 0,
    derivedComputes: 0,
    staleWrites: 0, // tests increment via guard; core never writes stale itself
  };

  // ---------------------------------------------------------------------------
  // Graph linking
  // ---------------------------------------------------------------------------
  function link(observer, node) {
    if (!observer.deps.has(node)) observer.deps.add(node);
    node.subs.add(observer);
  }

  // Run `fn` with `observer` as the active tracking frame. Works for both
  // derived computions and effect synchronous frames. The `finally` pops the
  // frame when the sync frame returns — for async effects that is the first
  // await suspension, which is precisely the §5.5.2 boundary.
  function withTracking(observer, fn) {
    const freshDeps = new Set();
    const previousDeps = observer.deps;
    observer.deps = freshDeps;
    // Versions are recorded at READ time (see readNode), not after the body:
    // an effect may write a dependency during its run, and a post-body snapshot
    // would wrongly record the effect's own write version and suppress the
    // required self-triggered re-run.
    observer.depVersions.clear();
    trackingStack.push(observer);
    try {
      return fn();
    } finally {
      trackingStack.pop();
      // Unsubscribe dependencies the observer no longer reads, iterating the
      // PREVIOUS set (observer.deps already points at freshDeps).
      for (const oldNode of previousDeps) {
        if (!freshDeps.has(oldNode)) oldNode.subs.delete(observer);
      }
      observer.deps = freshDeps;
    }
  }

  // ---------------------------------------------------------------------------
  // Derived recomputation (Phase 1 pull, topological via recursive refresh).
  // ---------------------------------------------------------------------------
  function refreshDerived(d) {
    if (!d.dirty) return d.value;
    if (d.computing) {
      // Runtime dependency cycle (e.g. a -> b -> a). Design §5.4 Phase 1:
      // runtime cycles fail with WL5002 (static cycles are WL2020 compile).
      d.dirty = false;
      d.error = new WLRuntimeError(
        CODES.DERIVED_WRITE_OR_CYCLE,
        'runtime dependency cycle detected in derived()',
        { phase: 'derived' },
      );
      throw d.error;
    }
    dirtyDerived.delete(d);
    d.computing = true;
    let next;
    try {
      next = withTracking(d, d.fn);
    } catch (err) {
      // Do not hot-retry a broken derived every flush: cache the error until
      // a dependency change re-marks it dirty. Report once per failed compute.
      d.dirty = false;
      d.error =
        err instanceof WLRuntimeError
          ? err
          : new WLRuntimeError(CODES.DERIVED_WRITE_OR_CYCLE, err?.message ?? String(err), {
              phase: 'derived',
              cause: err,
            });
      report(d.error.code, d.error.message, { phase: 'derived' });
      throw d.error;
    } finally {
      d.computing = false;
    }
    d.error = null;
    const changed = !Object.is(d.value, next); // §5.4 Object.is equality
    d.value = next;
    d.dirty = false;
    if (changed) d.version += 1;
    stats.derivedComputes += 1;
    return d.value;
  }

  function readNode(node) {
    const observer = currentObserver();
    if (node.kind === 'derived') {
      if (node.dirty) refreshDerived(node); // may bump node.version
      if (node.error) throw node.error;
    }
    if (observer) {
      link(observer, node);
      // Record the version observed at this read, after any lazy recompute.
      observer.depVersions.set(node, node.version);
    }
    return node.value;
  }

  // ---------------------------------------------------------------------------
  // Notification: traverse state -> derived -> derived/effect closure.
  // Iterative + visited set so a cyclic derived graph cannot recurse forever
  // during marking (the compute-time cycle trap is the normative WL5002).
  // ---------------------------------------------------------------------------
  function notify(startNode) {
    const visitedDerived = new Set();
    const work = [startNode];
    while (work.length) {
      const node = work.pop();
      for (const sub of node.subs) {
        if (sub.kind === 'derived') {
          if (!sub.dirty) {
            sub.dirty = true;
            sub.error = null;
            dirtyDerived.add(sub);
          }
          if (!visitedDerived.has(sub)) {
            visitedDerived.add(sub);
            work.push(sub);
          }
        } else if (sub.kind === 'effect') {
          enqueueEffect(sub);
        }
      }
    }
  }

  // ---------------------------------------------------------------------------
  // state()
  // ---------------------------------------------------------------------------
  function state(initial) {
    const node = {
      kind: 'state',
      value: devFreezeIfNeeded(initial, dev, report),
      version: 0,
      subs: new Set(),
    };
    const handle = {
      get value() {
        return readNode(node);
      },
      set value(next) {
        setState(node, next);
      },
    };
    handleNodes.set(handle, node);
    return handle;
  }

  function setState(node, next) {
    // §5.4 Phase 1: any state write inside a derived callback throws WL5002.
    // Reject BEFORE applying so there is no partial / silent corruption.
    const observer = currentObserver();
    if (observer && observer.kind === 'derived') {
      throw new WLRuntimeError(
        CODES.DERIVED_WRITE_OR_CYCLE,
        'state write inside a derived() callback is forbidden; deriveds are pure',
        { phase: 'derived-write' },
      );
    }
    if (Object.is(node.value, next)) return; // §5.4 short-circuit
    node.value = devFreezeIfNeeded(next, dev, report);
    node.version += 1;
    notify(node);
  }

  // ---------------------------------------------------------------------------
  // derived() — read-only memo handle.
  // ---------------------------------------------------------------------------
  function derived(fn) {
    if (typeof fn !== 'function') {
      throw new TypeError('derived() requires a function');
    }
    const node = {
      kind: 'derived',
      fn,
      value: undefined,
      dirty: true,
      computing: false,
      error: null,
      version: 0,
      deps: new Set(),
      depVersions: new Map(),
      subs: new Set(),
    };
    const handle = {
      get value() {
        return readNode(node);
      },
      set value(_next) {
        // A derived has no mutator (§5.8: exported derived bindings have no
        // mutators). WL5002 covers "derived write/cycle" (§9.5).
        throw new WLRuntimeError(
          CODES.DERIVED_WRITE_OR_CYCLE,
          'cannot assign to a derived() value; deriveds are read-only',
          { phase: 'derived-readonly' },
        );
      },
    };
    handleNodes.set(handle, node);
    return handle;
  }

  // ---------------------------------------------------------------------------
  // ref() — §5.6 reactive ref cell. Author handle is read-only; the Phase-2
  // DOM sync step uses setRef() (the codegen/runtime operation).
  // ---------------------------------------------------------------------------
  function ref(initial = null) {
    const node = { kind: 'ref', value: initial, version: 0, subs: new Set() };
    const handle = {
      get value() {
        return readNode(node);
      },
      set value(_next) {
        throw new WLRuntimeError(
          CODES.STORE_OR_REF_READONLY,
          'ref is populated by the runtime (Phase 2); direct JS assignment is rejected',
          { phase: 'ref-write' },
        );
      },
    };
    handleNodes.set(handle, node);
    return handle;
  }

  // Runtime-only Phase-2 population (design §5.4 Phase 2 / §5.6).
  function setRef(handle, value) {
    const node = handleNodes.get(handle);
    if (!node || node.kind !== 'ref') throw new TypeError('setRef: not a ref handle');
    if (Object.is(node.value, value)) return;
    node.value = value;
    node.version += 1;
    notify(node);
  }

  // Read-only live view over a state/derived handle for store importers
  // (§5.8). Reads stay reactive; writes trap with WL2011.
  function readonly(sourceHandle) {
    const node = handleNodes.get(sourceHandle);
    if (!node) throw new TypeError('readonly: unknown reactive handle');
    const view = {
      get value() {
        return readNode(node);
      },
      set value(_next) {
        throw new WLRuntimeError(
          CODES.STORE_OR_REF_READONLY,
          'imported store binding is read-only; mutate through an exported mutator',
          { phase: 'store-import-write' },
        );
      },
    };
    return view;
  }

  // ---------------------------------------------------------------------------
  // Effects (§5.5)
  // ---------------------------------------------------------------------------
  function enqueueEffect(e) {
    if (e.stopped || tripped) return;
    effectQueue.add(e);
    requestFlush();
  }

  function effect(fn) {
    if (typeof fn !== 'function') throw new TypeError('effect() requires a function');
    const e = {
      kind: 'effect',
      fn,
      deps: new Set(),
      depVersions: new Map(),
      cleanup: null,
      controller: null,
      needsInitialRun: true,
      stopped: false,
      runs: 0,
    };
    allEffects.add(e);
    effectQueue.add(e);
    requestFlush();
    return {
      dispose: () => disposeEffect(e),
      get runs() {
        return e.runs;
      },
    };
  }

  function invokeCleanup(e) {
    if (typeof e.cleanup !== 'function') return;
    const cleanup = e.cleanup;
    e.cleanup = null;
    try {
      cleanup();
      stats.cleanupRuns += 1;
    } catch (err) {
      // §5.10: a throwing cleanup/effect is isolated so remaining cleanups
      // and effects still run.
      report('EFFECT_CLEANUP_ERROR', err?.message ?? String(err), {
        phase: 'effect-cleanup',
        errorName: err?.name,
      });
    }
  }

  function runEffect(e) {
    e.needsInitialRun = false;

    // §5.5.3 / §5.6 teardown order: abort() FIRST, then synchronous cleanup.
    if (e.controller) {
      try {
        e.controller.abort();
      } catch {
        /* abort must not throw */
      }
    }
    invokeCleanup(e);

    const controller = new AbortController();
    e.controller = controller;
    e.runs += 1;
    stats.effectRuns += 1;

    let returned;
    try {
      returned = withTracking(e, () => e.fn(controller.signal));
    } catch (err) {
      // depVersions was populated at read time before the throw.
      reportEffectError(e, err);
      return;
    }

    if (returned && typeof returned.then === 'function') {
      // Async effect: the returned Promise means no sync cleanup may be
      // returned (§5.5.3). Rejection is reported, never unhandled.
      e.cleanup = null;
      Promise.resolve(returned).catch((err) => reportEffectError(e, err));
    } else if (typeof returned === 'function') {
      e.cleanup = returned;
    } else if (returned !== undefined) {
      // §5.5.3 WL5004: invalid non-function/non-Promise return. `undefined`
      // (the no-return case) is the normal "no cleanup" value. The literal
      // rule also classifies `null` as invalid (it is non-function/
      // non-Promise); see REPORT.md ambiguity note on null cleanups.
      e.cleanup = null;
      report(
        CODES.INVALID_EFFECT_RETURN,
        `effect returned ${returned === null ? 'null' : typeof returned}; expected a cleanup function, a Promise, or undefined`,
        { phase: 'effect-return', returnedType: returned === null ? 'null' : typeof returned },
      );
    } else {
      e.cleanup = null;
    }
    // e.depVersions already holds read-time versions from withTracking.
  }

  function reportEffectError(e, err) {
    const code = err instanceof WLRuntimeError ? err.code : 'EFFECT_THROW';
    report(code, err?.message ?? String(err), {
      phase: 'effect',
      originPhase: err instanceof WLRuntimeError ? err.phase ?? null : null,
      errorName: err?.name,
      effectRuns: e.runs,
    });
  }

  function effectIsDirty(e) {
    if (e.needsInitialRun) return true;
    for (const [node, version] of e.depVersions) {
      if (node.version !== version) return true;
    }
    return false;
  }

  function runEffectIfDirty(e) {
    if (e.stopped) return;
    if (!effectIsDirty(e)) return; // Object.is/version short-circuit: no run,
    // no abort, no cleanup for a non-dirty queued effect.
    runEffect(e);
  }

  function disposeEffect(e) {
    if (e.stopped) return;
    e.stopped = true;
    effectQueue.delete(e);
    if (e.controller) {
      try {
        e.controller.abort();
      } catch {
        /* ignore */
      }
    }
    invokeCleanup(e);
    for (const node of e.deps) node.subs.delete(e);
    e.deps.clear();
    e.depVersions.clear();
    allEffects.delete(e);
  }

  // ---------------------------------------------------------------------------
  // Flush: Phase 1 (pull deriveds) then Phase 3 (effect queue). Phase 2 is the
  // DOM/ref sync step represented by registered phase2 jobs + setRef calls.
  // ---------------------------------------------------------------------------
  function runPhase1() {
    // Snapshot: recursive refresh deletes each node from dirtyDerived and
    // pulls dirty dependencies topologically.
    const dirty = Array.from(dirtyDerived);
    for (const d of dirty) {
      try {
        refreshDerived(d);
      } catch {
        /* already reported + cached on d; dependents rethrow on read */
      }
    }
  }

  function tripCycleCap() {
    tripped = true;
    effectQueue.clear();
    dirtyDerived.clear();
    // Abort in-flight runs and invoke their cleanups so the trap does not
    // leak resources (§5.10 isolation spirit).
    for (const e of Array.from(allEffects)) {
      if (e.controller) {
        try {
          e.controller.abort();
        } catch {
          /* ignore */
        }
      }
      invokeCleanup(e);
    }
    report(
      CODES.EFFECT_LOOP,
      `effect re-entrancy cap exceeded: >${MAX_FLUSH_CYCLES} flush cycles in one tick; cycle aborted`,
      { phase: 'scheduler', maxCycles: MAX_FLUSH_CYCLES, observedCycles: cycle },
    );
  }

  function runOneFlush() {
    if (tripped) return;
    if (effectQueue.size === 0 && dirtyDerived.size === 0) {
      cycle = 0; // idle chain resets the per-tick counter
      return;
    }
    cycle += 1;
    stats.flushCycles += 1;
    if (cycle > MAX_FLUSH_CYCLES) {
      tripCycleCap();
      return;
    }

    flushing = true;
    try {
      runPhase1();
      const batch = Array.from(effectQueue); // insertion order, deduped by Set
      effectQueue.clear();
      for (const e of batch) {
        if (tripped) break;
        runEffectIfDirty(e);
      }
    } finally {
      flushing = false;
    }

    // Writes made by effects during Phase 3 enqueue more work. Under the
    // literal §5.4 model each batch schedules one microtask flush, so chain
    // another microtask rather than looping inline; the cycle counter spans
    // the unbroken chain ("one tick") and the cap terminates it.
    if (!tripped && (effectQueue.size > 0 || dirtyDerived.size > 0)) {
      scheduleMicrotaskFlush();
    } else if (!tripped) {
      cycle = 0; // chain drained fully
    }
  }

  function scheduleMicrotaskFlush() {
    if (scheduled || tripped) return;
    scheduled = true;
    queueMicrotask(() => {
      scheduled = false;
      runOneFlush();
    });
  }

  function requestFlush() {
    if (tripped) return;
    if (flushing) return; // end-of-flush continuation observes the new work
    scheduleMicrotaskFlush();
  }

  // ---------------------------------------------------------------------------
  // Mount (§5.4.1): Phase 2 DOM/ref sync jobs run synchronously, then the
  // initial effect queue (Phase 3) flushes synchronously at end of mount.
  // ---------------------------------------------------------------------------
  function phase2(job) {
    if (typeof job !== 'function') throw new TypeError('phase2 job must be a function');
    phase2Jobs.push(job);
  }

  function mount() {
    if (mounted) return;
    mounted = true;
    for (const job of phase2Jobs) {
      try {
        job();
      } catch (err) {
        report('PHASE2_ERROR', err?.message ?? String(err), { phase: 'dom-ref-sync' });
      }
    }
    // Run the initial queue synchronously. A microtask may already be pending
    // from effect() registration; it becomes a harmless empty flush.
    runOneFlush();
  }

  // Wait for the full microtask chain (including effect-triggered chains and
  // promise reactions) to drain. A macrotask timer runs after all pending
  // microtasks; the WL5003 cap guarantees a runaway chain still terminates.
  function settle(ms = 0) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  // A single microtask checkpoint (used for precise batching-order checks).
  function microtick() {
    return Promise.resolve();
  }

  function dispose() {
    for (const e of Array.from(allEffects)) disposeEffect(e);
    effectQueue.clear();
    dirtyDerived.clear();
    tripped = true;
  }

  return {
    // primitives
    state,
    derived,
    effect,
    ref,
    setRef,
    readonly,
    // lifecycle / scheduling
    mount,
    phase2,
    settle,
    microtick,
    dispose,
    // observability / diagnostics
    diagnostics,
    report,
    stats,
    get tripped() {
      return tripped;
    },
    get cycle() {
      return cycle;
    },
    MAX_FLUSH_CYCLES,
  };
}
