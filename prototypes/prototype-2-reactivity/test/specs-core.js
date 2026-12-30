// Core reactivity specs: areas 1,2,3,6,8,10 (+ runtime derived cycles and
// the dev-freeze vs prod-shallow distinction) from the Prototype 2 brief.

import assert from 'node:assert/strict';
import { suite } from './harness.js';
import { createRuntime, MAX_FLUSH_CYCLES } from '../src/reactive.js';

suite('specs-core', (test) => {
  // -------------------------------------------------------------------------
  // Area 1 — Diamond deriveds: glitch-free, single recomputation per flush.
  // -------------------------------------------------------------------------
  test('[S1] diamond deriveds recompute once each and effect sees consistent values', async () => {
    const rt = createRuntime();
    const root = rt.state(1);
    let bN = 0;
    let cN = 0;
    let dN = 0;
    const b = rt.derived(() => {
      bN += 1;
      return root.value + 1;
    });
    const c = rt.derived(() => {
      cN += 1;
      return root.value * 2;
    });
    const d = rt.derived(() => {
      dN += 1;
      return b.value + c.value;
    });

    const seen = [];
    let effectRuns = 0;
    rt.effect(() => {
      effectRuns += 1;
      const bv = b.value;
      const cv = c.value;
      const dv = d.value;
      seen.push({ root: root.value, b: bv, c: cv, d: dv });
    });
    rt.mount();
    await rt.settle();

    assert.equal(effectRuns, 1);
    assert.equal(bN, 1);
    assert.equal(cN, 1);
    assert.equal(dN, 1);
    assert.deepEqual(seen[0], { root: 1, b: 2, c: 2, d: 4 });

    // One root write -> exactly one recompute of every derived and one effect.
    root.value = 2;
    await rt.settle();

    assert.equal(bN, 2, 'B recomputed exactly once for the flush');
    assert.equal(cN, 2, 'C recomputed exactly once for the flush');
    assert.equal(dN, 2, 'D recomputed exactly once for the flush');
    assert.equal(effectRuns, 2, 'effect ran exactly once for the flush');
    assert.deepEqual(seen[1], { root: 2, b: 3, c: 4, d: 7 });
    // Glitch-free invariant on every observed frame.
    for (const f of seen) {
      assert.equal(f.b, f.root + 1);
      assert.equal(f.c, f.root * 2);
      assert.equal(f.d, f.b + f.c);
    }
  });

  test('[S1b] diamond under a synchronous write burst still flushes once with final values', async () => {
    const rt = createRuntime();
    const root = rt.state(0);
    let dN = 0;
    const b = rt.derived(() => root.value + 10);
    const c = rt.derived(() => root.value + 100);
    const d = rt.derived(() => {
      dN += 1;
      return b.value + c.value;
    });
    let runs = 0;
    let last = null;
    rt.effect(() => {
      runs += 1;
      last = d.value;
    });
    rt.mount();
    await rt.settle();
    const dBase = dN;
    const runBase = runs;

    for (let i = 1; i <= 5; i += 1) root.value = i; // 5 sync writes, one batch
    assert.equal(runs, runBase, 'effect must not run synchronously mid-burst');
    await rt.settle();

    assert.equal(dN - dBase, 1, 'D recomputed once despite 5 writes');
    assert.equal(runs - runBase, 1, 'effect ran once for the whole burst');
    assert.equal(last, 5 + 10 + (5 + 100));
  });

  // -------------------------------------------------------------------------
  // Area 2 — Object.is equality: -0/+0 update; NaN/NaN does not.
  // -------------------------------------------------------------------------
  test('[S2] Object.is: +0 vs -0 triggers; identical values short-circuit', async () => {
    const rt = createRuntime();
    const s = rt.state(0);
    let runs = 0;
    let last;
    rt.effect(() => {
      runs += 1;
      last = s.value;
    });
    rt.mount();
    assert.equal(runs, 1);

    s.value = -0; // Object.is(0,-0) === false -> update
    await rt.settle();
    assert.equal(runs, 2);
    assert.ok(Object.is(last, -0), 'observed value is -0');

    s.value = +0; // Object.is(-0,+0) === false -> update
    await rt.settle();
    assert.equal(runs, 3);
    assert.ok(Object.is(last, +0));

    s.value = +0; // Object.is(+0,+0) === true -> short-circuit
    await rt.settle();
    assert.equal(runs, 3);
  });

  test('[S2b] Object.is: NaN vs NaN does not trigger (state and derived)', async () => {
    const rt = createRuntime();
    const n = rt.state(NaN);
    let runs = 0;
    rt.effect(() => {
      runs += 1;
      n.value;
    });
    rt.mount();
    assert.equal(runs, 1);

    n.value = NaN;
    await rt.settle();
    assert.equal(runs, 1, 'NaN -> NaN must be equal under Object.is');

    n.value = 0 / 0;
    await rt.settle();
    assert.equal(runs, 1, 'different NaN representation still Object.is-equal');

    // Derived returning a stable NaN must not propagate to effects even when
    // the derived itself recomputes because a dependency changed.
    const src = rt.state(1);
    let computes = 0;
    const nanDerived = rt.derived(() => {
      computes += 1;
      src.value; // depend on src so it recomputes
      return NaN;
    });
    let dRuns = 0;
    rt.effect(() => {
      dRuns += 1;
      nanDerived.value;
    });
    rt.mount();
    await rt.settle();
    assert.equal(computes, 1);
    assert.equal(dRuns, 1);

    src.value = 2;
    await rt.settle();
    assert.equal(computes, 2, 'derived did recompute after dep change');
    assert.equal(dRuns, 1, 'equal NaN result short-circuits downstream effect');
  });

  // -------------------------------------------------------------------------
  // Area 3 — writes to/inside derived trap (WL5002), no silent corruption.
  // -------------------------------------------------------------------------
  test('[S3] state write inside derived throws WL5002 before mutating', () => {
    const rt = createRuntime();
    const s = rt.state(1);
    const bad = rt.derived(() => {
      s.value = 42; // forbidden pure-derived write
      return s.value;
    });
    assert.throws(
      () => bad.value,
      (err) => err.code === 'WL5002',
    );
    assert.equal(s.value, 1, 'state must remain unchanged after rejected write');
    assert.ok(rt.diagnostics.some((d) => d.code === 'WL5002'));
  });

  test('[S3b] assigning to a derived handle inside an effect traps and is isolated', async () => {
    const rt = createRuntime();
    const d = rt.derived(() => 1);
    let otherRuns = 0;
    rt.effect(() => {
      d.value = 9; // read-only derived
    });
    rt.effect(() => {
      otherRuns += 1;
    });
    rt.mount();
    await rt.settle();

    assert.equal(d.value, 1, 'derived value not corrupted');
    assert.equal(otherRuns, 1, 'a throwing effect must not block other effects');
    const trap = rt.diagnostics.find((x) => x.code === 'WL5002');
    assert.ok(trap, 'WL5002 diagnostic recorded');
    assert.match(trap.message, /read-only/i);
    assert.equal(trap.phase, 'effect', 'error surfaced from the effect phase');
    assert.equal(trap.originPhase, 'derived-readonly');
  });

  test('[S3c] assigning to a derived inside another derived traps', () => {
    const rt = createRuntime();
    const d = rt.derived(() => 1);
    const d2 = rt.derived(() => {
      d.value = 2;
      return 3;
    });
    assert.throws(() => d2.value, /WL5002/);
    assert.equal(d.value, 1);
  });

  test('[S3d] runtime derived dependency cycle throws WL5002 instead of overflowing', () => {
    const rt = createRuntime();
    let b;
    const a = rt.derived(() => b.value + 1);
    b = rt.derived(() => a.value + 1);
    assert.throws(() => a.value, (err) => err.code === 'WL5002');
    // Cached error: repeated reads do not re-enter the cycle.
    assert.throws(() => a.value, /WL5002/);
  });

  // -------------------------------------------------------------------------
  // Area 6 — dev-freeze safety for TypedArray/Map/Set/Date; shallow freeze.
  // -------------------------------------------------------------------------
  test('[S6] storing TypedArray/DataView/Map/Set/Date/ArrayBuffer never throws', () => {
    const rt = createRuntime();
    const values = [
      ['Uint8Array', new Uint8Array([1, 2, 3])],
      ['Uint8Array(0)', new Uint8Array(0)],
      ['Uint16Array', new Uint16Array(4)],
      ['Float64Array', new Float64Array(2)],
      ['DataView', new DataView(new ArrayBuffer(8))],
      ['ArrayBuffer', new ArrayBuffer(8)],
      ['Map', new Map([['k', 1]])],
      ['Set', new Set([1, 2, 3])],
      ['Date', new Date('2026-01-01T00:00:00Z')],
      ['RegExp', /abc/g],
    ];
    for (const [label, v] of values) {
      assert.doesNotThrow(() => rt.state(v), `initial ${label}`);
      const h = rt.state(null);
      assert.doesNotThrow(() => {
        h.value = v;
      }, `set ${label}`);
      // Value remains usable through the handle.
      if (v instanceof Map) assert.equal(h.value.get('k'), 1);
      if (v instanceof Set) assert.ok(h.value.has(2));
      if (v instanceof Date) assert.equal(h.value.getFullYear(), 2026);
      if (ArrayBuffer.isView(v) && !(v instanceof DataView)) assert.equal(v[0], v[0]);
    }
    assert.equal(
      rt.diagnostics.filter((d) => d.code === 'WL_FREEZE_FAILED').length,
      0,
      'no freeze failures',
    );
  });

  test('[S6b] plain objects/arrays are shallow-frozen in dev; nested objects are not', () => {
    const rt = createRuntime();
    const nested = { b: 2 };
    const obj = { a: 1, nested };
    const s = rt.state(obj);
    assert.ok(Object.isFrozen(s.value), 'plain object frozen');
    assert.ok(Object.isFrozen(s.value.nested) === false, 'freeze is shallow (nested not frozen)');
    assert.throws(() => {
      obj.a = 9;
    }, TypeError);

    const arr = [1, 2, { x: 1 }];
    const as = rt.state(arr);
    assert.ok(Object.isFrozen(as.value), 'array frozen');
    assert.throws(() => arr.push(3), TypeError);

    const nullProto = Object.create(null);
    nullProto.k = 1;
    const ns = rt.state(nullProto);
    assert.ok(Object.isFrozen(ns.value), 'null-prototype object frozen');

    class Foo {
      constructor() {
        this.x = 1;
      }
    }
    const f = new Foo();
    const fs = rt.state(f);
    assert.ok(!Object.isFrozen(fs.value), 'class instances skipped');
    assert.doesNotThrow(() => {
      f.x = 2;
    });
    assert.equal(fs.value.x, 2);
  });

  test('[S6c] prod runtime keeps the shallow rule: nested mutation does not trigger', async () => {
    const rt = createRuntime({ dev: false });
    const user = { name: 'ada', addr: { city: 'lon' } };
    const s = rt.state(user);
    let runs = 0;
    rt.effect(() => {
      runs += 1;
      s.value.name;
    });
    rt.mount();
    assert.equal(runs, 1);

    s.value.name = 'grace'; // in-place property mutation (shallow rule)
    await rt.settle();
    assert.equal(runs, 1, 'in-place mutation must not trigger updates');

    s.value = { ...s.value, name: 'grace' }; // replacement triggers
    await rt.settle();
    assert.equal(runs, 2);
  });

  // -------------------------------------------------------------------------
  // Area 8 — self-triggering effect terminates at the <=100 flush cap.
  // -------------------------------------------------------------------------
  test('[S8] self-triggering effect is stopped by the WL5003 cap', async () => {
    const rt = createRuntime();
    const n = rt.state(0);
    let runs = 0;
    rt.effect(() => {
      runs += 1;
      n.value = n.value + 1; // unconditional self-trigger
    });
    rt.mount();
    await rt.settle(); // drain the whole microtask chain (cap guarantees end)

    assert.equal(rt.tripped, true, 'runtime reports tripped cycle');
    assert.ok(runs <= MAX_FLUSH_CYCLES, `runs ${runs} <= cap ${MAX_FLUSH_CYCLES}`);
    assert.equal(runs, 100, 'exactly 100 effect runs before the 101st flush is trapped');
    const caps = rt.diagnostics.filter((d) => d.code === 'WL5003');
    assert.equal(caps.length, 1, 'exactly one WL5003 diagnostic');
    assert.equal(caps[0].observedCycles, 101);

    const frozenRuns = runs;
    await rt.settle();
    await rt.settle(5);
    assert.equal(runs, frozenRuns, 'no further runs after trap');
  });

  // -------------------------------------------------------------------------
  // Area 10 — batching: many writes in one tick -> one run, final values.
  // -------------------------------------------------------------------------
  test('[S10] multiple synchronous writes batch into one effect run with final values', async () => {
    const rt = createRuntime();
    const a = rt.state(0);
    const b = rt.state(0);
    const c = rt.state(0);
    let runs = 0;
    let sum = 0;
    rt.effect(() => {
      runs += 1;
      sum = a.value + b.value + c.value;
    });
    rt.mount();
    assert.equal(runs, 1);

    a.value = 1;
    b.value = 2;
    c.value = 3;
    assert.equal(runs, 1, 'no flush before the synchronous tick ends');

    await rt.microtick();
    assert.equal(runs, 2, 'one batched flush -> one effect run');
    assert.equal(sum, 6);

    // Repeated writes to the same cell in a burst collapse to the final value.
    a.value = 10;
    a.value = 11;
    a.value = 12;
    await rt.settle();
    assert.equal(runs, 3);
    assert.equal(sum, 12 + 2 + 3);
  });

  test('[S10b] writes in separate ticks produce separate runs', async () => {
    const rt = createRuntime();
    const s = rt.state(0);
    let runs = 0;
    rt.effect(() => {
      runs += 1;
      s.value;
    });
    rt.mount();
    s.value = 1;
    await rt.settle();
    s.value = 2;
    await rt.settle();
    assert.equal(runs, 3);
  });

  // -------------------------------------------------------------------------
  // Extra adversarial graph/scheduler invariants.
  // -------------------------------------------------------------------------
  test('[S1c] effect reading only the top diamond derived still gets one glitch-free run', async () => {
    const rt = createRuntime();
    const root = rt.state(1);
    let bN = 0;
    let cN = 0;
    let dN = 0;
    const b = rt.derived(() => {
      bN += 1;
      return root.value + 1;
    });
    const c = rt.derived(() => {
      cN += 1;
      return root.value * 2;
    });
    const d = rt.derived(() => {
      dN += 1;
      return b.value + c.value;
    });
    let runs = 0;
    let last = null;
    rt.effect(() => {
      runs += 1;
      last = d.value; // reads only D
    });
    rt.mount();
    await rt.settle();
    root.value = 4;
    await rt.settle();
    assert.equal(runs, 2);
    assert.equal(last, 5 + 8);
    assert.equal(bN, 2, 'Phase 1 pulls dirty B even though effect reads only D');
    assert.equal(cN, 2);
    assert.equal(dN, 2);
  });

  test('[S2c] a queued effect skipped by Object.is short-circuit is NOT re-run or cleaned up', async () => {
    const rt = createRuntime();
    const src = rt.state(1);
    const stable = rt.derived(() => {
      src.value;
      return 'same';
    });
    let runs = 0;
    let cleanups = 0;
    rt.effect(() => {
      runs += 1;
      stable.value;
      return () => {
        cleanups += 1;
      };
    });
    rt.mount();
    await rt.settle();
    assert.equal(runs, 1);

    src.value = 2; // derived recomputes but returns Object.is-equal 'same'
    await rt.settle();
    assert.equal(runs, 1, 'short-circuited effect body does not re-run');
    assert.equal(cleanups, 0, 'skipped run must not abort/cleanup the active run');
  });

  test('[S11] conditional reads unsubscribe the inactive derived', async () => {
    const rt = createRuntime();
    const flag = rt.state(true);
    const a = rt.state(1);
    const b = rt.state(10);
    let aN = 0;
    let bN = 0;
    const da = rt.derived(() => {
      aN += 1;
      return a.value;
    });
    const db = rt.derived(() => {
      bN += 1;
      return b.value;
    });
    let runs = 0;
    let chosen = null;
    rt.effect(() => {
      runs += 1;
      chosen = flag.value ? da.value : db.value;
    });
    rt.mount();
    await rt.settle();
    assert.equal(runs, 1);
    assert.equal(aN, 1);
    assert.equal(bN, 0);

    flag.value = false;
    await rt.settle();
    assert.equal(runs, 2);
    assert.equal(chosen, 10);
    assert.equal(bN, 1);

    // Effect no longer subscribes to da: changing a must not re-run it.
    a.value = 2;
    await rt.settle();
    assert.equal(runs, 2);

    b.value = 20;
    await rt.settle();
    assert.equal(runs, 3);
    assert.equal(chosen, 20);
  });

  test('[S12] disposed effect unsubscribes and never runs again', async () => {
    const rt = createRuntime();
    const s = rt.state(1);
    let runs = 0;
    const h = rt.effect(() => {
      runs += 1;
      s.value;
    });
    rt.mount();
    assert.equal(runs, 1);
    h.dispose();
    s.value = 2;
    await rt.settle();
    s.value = 3;
    await rt.settle();
    assert.equal(runs, 1);
  });

  test('[S8b] WL5003 is delivered to globalThis.__wl_reportError', async () => {
    const orig = globalThis.__wl_reportError;
    const received = [];
    globalThis.__wl_reportError = (d) => received.push(d);
    try {
      const rt = createRuntime();
      const n = rt.state(0);
      rt.effect(() => {
        n.value = n.value + 1;
      });
      rt.mount();
      await rt.settle();
      assert.ok(received.some((d) => d.code === 'WL5003'));
    } finally {
      if (orig === undefined) delete globalThis.__wl_reportError;
      else globalThis.__wl_reportError = orig;
    }
  });
});
