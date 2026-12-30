// Effect / async specs: areas 4 (pre/post-await tracking), 5 (AbortSignal
// stale-write contract), 9 (cleanup order), plus WL5004 and §5.10 isolation.

import assert from 'node:assert/strict';
import { suite } from './harness.js';
import { createRuntime } from '../src/reactive.js';

suite('specs-effects', (test) => {
  // -------------------------------------------------------------------------
  // Area 4 — pre-await reads tracked; post-await reads NOT tracked (§5.5.2).
  // -------------------------------------------------------------------------
  test('[S4] only reads before the first await are tracked', async () => {
    const rt = createRuntime();
    const a = rt.state(1);
    const b = rt.state(100);
    let runs = 0;
    let observedB = null;

    rt.effect(async () => {
      runs += 1;
      a.value; // pre-await: tracked
      await Promise.resolve(); // first await boundary -> tracking frame reset
      observedB = b.value; // post-await: NOT tracked
    });
    rt.mount();
    await rt.settle();
    assert.equal(runs, 1);
    assert.equal(observedB, 100);

    b.value = 200; // would re-run if post-await reads were tracked
    await rt.settle();
    assert.equal(runs, 1, 'post-await read must not subscribe to b');
    assert.equal(observedB, 100, 'no continuation re-run, so stale observed value');

    a.value = 2; // tracked dependency -> re-run
    await rt.settle();
    assert.equal(runs, 2);
    assert.equal(observedB, 200, 'new run continuation reads current b');

    b.value = 300; // still untracked in the new run
    await rt.settle();
    assert.equal(runs, 2);
    assert.equal(observedB, 200);
  });

  test('[S4b] interleaved async effects do not cross-track post-await reads', async () => {
    const rt = createRuntime();
    const x = rt.state(0);
    const y = rt.state(0);
    let e1 = 0;
    let e2 = 0;

    rt.effect(async () => {
      e1 += 1;
      x.value; // E1 tracks x pre-await
      await Promise.resolve();
      y.value; // post-await, untracked
    });
    rt.effect(async () => {
      e2 += 1;
      y.value; // E2 tracks y pre-await
      await Promise.resolve();
      x.value; // post-await, untracked
    });
    rt.mount();
    await rt.settle();
    assert.equal(e1, 1);
    assert.equal(e2, 1);

    y.value = 1; // only E2 tracks y
    await rt.settle();
    assert.equal(e2, 2);
    assert.equal(e1, 1, 'E1 must not be subscribed to its post-await y read');

    x.value = 1; // only E1 tracks x
    await rt.settle();
    assert.equal(e1, 2);
    assert.equal(e2, 2, 'E2 must not be subscribed to its post-await x read');
  });

  // -------------------------------------------------------------------------
  // Area 5 — AbortSignal contract: stale async writes dropped.
  // -------------------------------------------------------------------------
  test('[S5] stale run after abort writes 0 times; latest run writes once', async () => {
    const rt = createRuntime();
    const trigger = rt.state(0);
    const latest = rt.state(-1);
    let writes = 0;
    let abortedReturns = 0;
    const gates = [];

    rt.effect(async (signal) => {
      const v = trigger.value;
      const gate = new Promise((resolve) => gates.push({ resolve, signal, v }));
      await gate;
      if (signal.aborted) {
        abortedReturns += 1; // §5.5.4 author guard
        return;
      }
      latest.value = v;
      writes += 1;
    });
    rt.mount();

    // 20 separate ticks -> 20 re-runs, each aborting the prior controller.
    for (let i = 1; i <= 20; i += 1) {
      trigger.value = i;
      await rt.settle();
    }
    assert.equal(gates.length, 21, 'initial run + 20 re-runs');

    // Every old gate resolves AFTER its run was aborted.
    for (let i = 0; i < 20; i += 1) gates[i].resolve();
    await rt.settle();
    assert.equal(abortedReturns, 20);
    assert.equal(writes, 0, '0 stale writes from aborted runs');
    assert.equal(latest.value, -1);

    // The current (latest) run is not aborted and writes exactly once.
    assert.equal(gates[20].signal.aborted, false);
    gates[20].resolve();
    await rt.settle();
    assert.equal(writes, 1);
    assert.equal(latest.value, 20);
  });

  test('[S5b] dispose aborts the in-flight run and its late write is dropped', async () => {
    const rt = createRuntime();
    const out = rt.state(0);
    let writes = 0;
    let resolveGate;
    const gate = new Promise((r) => {
      resolveGate = r;
    });

    const handle = rt.effect(async (signal) => {
      await gate;
      if (signal.aborted) return;
      out.value = 1;
      writes += 1;
    });
    rt.mount();
    handle.dispose();
    resolveGate();
    await rt.settle();
    assert.equal(writes, 0);
    assert.equal(out.value, 0);
  });

  test('[S5c] { signal } passed to a fetch-like API rejects the stale request (0 writes)', async () => {
    const rt = createRuntime();
    const query = rt.state('');
    const data = rt.state(null);
    let writes = 0;

    function fakeFetch(_url, { signal } = {}) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          const e = new Error('aborted before start');
          e.name = 'AbortError';
          reject(e);
          return;
        }
        const timer = setTimeout(() => resolve({ ok: true, body: 'payload' }), 15);
        signal.addEventListener('abort', () => {
          clearTimeout(timer);
          const e = new Error('The operation was aborted');
          e.name = 'AbortError';
          reject(e);
        });
      });
    }

    rt.effect(async (signal) => {
      const q = query.value;
      try {
        const res = await fakeFetch(`/api?q=${q}`, { signal });
        if (signal.aborted) return; // guard after await (defense in depth)
        data.value = res.body;
        writes += 1;
      } catch (err) {
        if (err.name === 'AbortError') return; // cancellation, not an error
        throw err;
      }
    });
    rt.mount();

    query.value = 'first';
    await rt.settle(); // aborts the first fetch, starts second
    query.value = 'second';
    await new Promise((r) => setTimeout(r, 40)); // let the live fetch finish

    assert.equal(data.value, 'payload');
    assert.equal(writes, 1, 'only the live request writes');
  });

  test('[S5d] NEGATIVE CONTROL: without the abort guard a stale write does land (author responsibility)', async () => {
    // This documents §5.5.4: the runtime does not magically cancel JS
    // continuations; the guard (or signal-aware API) is what yields 0 stale
    // writes. Removing the guard removes the guarantee.
    const rt = createRuntime();
    const trigger = rt.state(0);
    const out = rt.state([]);
    const gates = [];

    rt.effect(async (signal) => {
      const v = trigger.value;
      const gate = new Promise((r) => gates.push(r));
      await gate;
      // Deliberately NO signal.aborted guard.
      out.value = [...out.value, v];
    });
    rt.mount();
    trigger.value = 1;
    await rt.settle();
    gates[0](); // resolve stale run 0 after run 1 started
    gates[1](); // resolve current run
    await rt.settle();
    assert.deepEqual(out.value, [0, 1], 'unguarded stale continuation writes');
  });

  // -------------------------------------------------------------------------
  // Area 9 — cleanup order: abort -> cleanup -> re-run; dispose at end.
  // -------------------------------------------------------------------------
  test('[S9] abort fires before cleanup, which runs before the next invocation', async () => {
    const rt = createRuntime();
    const dep = rt.state(0);
    const log = [];

    const handle = rt.effect((signal) => {
      const v = dep.value;
      log.push(`run:${v}`);
      signal.addEventListener('abort', () => log.push(`abort:${v}`));
      return () => log.push(`cleanup:${v}`);
    });
    rt.mount();

    dep.value = 1;
    await rt.settle();
    dep.value = 2;
    await rt.settle();
    handle.dispose();

    assert.deepEqual(log, [
      'run:0',
      'abort:0',
      'cleanup:0',
      'run:1',
      'abort:1',
      'cleanup:1',
      'run:2',
      'abort:2',
      'cleanup:2',
    ]);
    assert.equal(rt.stats.effectRuns, 3);
    assert.equal(rt.stats.cleanupRuns, 3, '0 missed cleanups across reruns + dispose');
  });

  test('[S9b] cleanup runs on dispose even with no re-run', () => {
    const rt = createRuntime();
    let cleaned = 0;
    const h = rt.effect(() => () => {
      cleaned += 1;
    });
    rt.mount();
    h.dispose();
    assert.equal(cleaned, 1);
    assert.equal(rt.stats.cleanupRuns, 1);
  });

  test('[S9c] a throwing cleanup is isolated; later cleanups/effects still run', async () => {
    const rt = createRuntime();
    const dep = rt.state(0);
    const log = [];

    rt.effect(() => {
      dep.value;
      log.push('A-run');
      return () => {
        log.push('A-cleanup');
        throw new Error('cleanup boom');
      };
    });
    rt.effect(() => {
      dep.value;
      log.push('B-run');
      return () => log.push('B-cleanup');
    });
    rt.mount();
    dep.value = 1;
    await rt.settle();

    assert.ok(log.includes('A-cleanup'));
    assert.ok(log.includes('B-cleanup'), 'B cleanup still ran');
    assert.ok(log.filter((x) => x === 'B-run').length >= 2, 'B re-ran after A cleanup threw');
    assert.ok(rt.diagnostics.some((d) => d.code === 'EFFECT_CLEANUP_ERROR'));
  });

  test('[S9d] a throwing effect is isolated so queued effects still run', () => {
    const rt = createRuntime();
    let bRuns = 0;
    rt.effect(() => {
      throw new Error('effect boom');
    });
    rt.effect(() => {
      bRuns += 1;
    });
    rt.mount();
    assert.equal(bRuns, 1);
    assert.ok(rt.diagnostics.some((d) => d.phase === 'effect' && d.errorName === 'Error'));
  });

  // -------------------------------------------------------------------------
  // WL5004 — invalid effect return value.
  // -------------------------------------------------------------------------
  test('[S9e] WL5004 for non-function/non-Promise return; function/Promise/undefined allowed', () => {
    const rt = createRuntime();
    rt.effect(() => 42); // invalid
    rt.effect(() => null); // invalid per literal rule (see REPORT ambiguity)
    rt.effect(() => undefined); // normal no-cleanup
    rt.effect(() => () => {}); // cleanup
    rt.effect(async () => {}); // Promise
    rt.mount();
    const wl5004 = rt.diagnostics.filter((d) => d.code === 'WL5004');
    assert.equal(wl5004.length, 2, '42 and null warn; undefined/function/Promise do not');
  });

  test('[S4c] reads inside a .then continuation are also untracked (sync frame boundary)', async () => {
    const rt = createRuntime();
    const a = rt.state(0);
    const b = rt.state(0);
    let runs = 0;
    rt.effect(() => {
      runs += 1;
      a.value; // tracked
      // Note: the returned promise is intentionally NOT returned.
      Promise.resolve().then(() => {
        b.value; // post-frame microtask read -> untracked
      });
    });
    rt.mount();
    await rt.settle();
    assert.equal(runs, 1);

    b.value = 5;
    await rt.settle();
    assert.equal(runs, 1, '.then read must not be tracked');

    a.value = 1;
    await rt.settle();
    assert.equal(runs, 2);
  });

  test('[S5e] each effect invocation gets a fresh AbortController/signal', async () => {
    const rt = createRuntime();
    const t = rt.state(0);
    const signals = [];
    rt.effect((signal) => {
      signals.push(signal);
      t.value;
    });
    rt.mount();
    t.value = 1;
    await rt.settle();
    t.value = 2;
    await rt.settle();

    assert.equal(signals.length, 3);
    assert.ok(signals.every((s) => s instanceof AbortSignal));
    assert.notEqual(signals[0], signals[1]);
    assert.notEqual(signals[1], signals[2]);
    assert.equal(signals[0].aborted, true);
    assert.equal(signals[1].aborted, true);
    assert.equal(signals[2].aborted, false);
  });
});
