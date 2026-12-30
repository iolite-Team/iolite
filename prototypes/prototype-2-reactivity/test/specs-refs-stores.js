// Bonus coverage beyond the 10 mandated areas: reactive refs + §5.6 teardown
// ordering, and §5.8 read-only shared stores (including a real ESM fixture).

import assert from 'node:assert/strict';
import { suite } from './harness.js';
import { createRuntime } from '../src/reactive.js';
import { createCounterStore } from '../src/store.js';

suite('specs-refs-stores', (test) => {
  // -------------------------------------------------------------------------
  // Refs (§5.6)
  // -------------------------------------------------------------------------
  test('[R1] ref starts null and is populated by Phase 2 before initial effects', () => {
    const rt = createRuntime();
    const el = rt.ref();
    const node = { tag: 'div' };
    let seen = 'unset';

    rt.effect(() => {
      seen = el.value;
    });
    rt.phase2(() => rt.setRef(el, node)); // Phase 2 DOM/ref sync
    assert.equal(el.value, null, 'null before mount');

    rt.mount(); // Phase 2 jobs run, then Phase 3 initial effects

    assert.equal(seen, node, 'effect observes the populated node on first run');
    assert.equal(el.value, node);
  });

  test('[R2] ref null<->node transitions reactively re-run effects', async () => {
    const rt = createRuntime();
    const el = rt.ref(null);
    const nodeA = { id: 'A' };
    const nodeB = { id: 'B' };
    let runs = 0;
    const values = [];

    rt.effect(() => {
      runs += 1;
      values.push(el.value ? el.value.id : null);
    });
    rt.mount();
    assert.equal(runs, 1);
    assert.deepEqual(values, [null]);

    rt.setRef(el, nodeA);
    await rt.settle();
    rt.setRef(el, nodeB);
    await rt.settle();
    rt.setRef(el, nodeB); // same node -> Object.is short-circuit
    await rt.settle();
    rt.setRef(el, null);
    await rt.settle();

    assert.equal(runs, 4, 'A, B, null transitions each trigger; same B does not');
    assert.deepEqual(values, [null, 'A', 'B', null]);
  });

  test('[R3] unmount order: abort -> cleanup while ref still live -> then ref resets null', () => {
    const rt = createRuntime();
    const el = rt.ref(null);
    const nodeA = { id: 'A' };
    rt.setRef(el, nodeA); // branch mounted before its effect first runs

    const order = [];
    const handle = rt.effect((signal) => {
      order.push(`run:${el.value.id}`);
      signal.addEventListener('abort', () => order.push('abort'));
      return () => order.push(`cleanup:${el.value ? el.value.id : 'null'}`);
    });
    rt.mount();
    assert.deepEqual(order, ['run:A']);

    // §5.6 teardown: (1) abort, (2) cleanup while el still references the
    // live departing node, (3) DOM detach + el reset to null.
    handle.dispose();
    order.push('detach');
    rt.setRef(el, null);

    assert.deepEqual(order, ['run:A', 'abort', 'cleanup:A', 'detach']);
    assert.equal(el.value, null);
  });

  test('[R4] author assignment to a ref handle traps with WL2011', () => {
    const rt = createRuntime();
    const el = rt.ref();
    assert.throws(
      () => {
        el.value = { id: 'x' };
      },
      (err) => err.code === 'WL2011',
    );
    assert.equal(el.value, null);
  });

  // -------------------------------------------------------------------------
  // Stores (§5.8)
  // -------------------------------------------------------------------------
  test('[ST1] counter store: live derived + mutator-only writes', async () => {
    const rt = createRuntime();
    const { store } = createCounterStore(rt);
    let runs = 0;
    const seen = [];
    rt.effect(() => {
      runs += 1;
      seen.push(store.count.value);
    });
    rt.mount();
    assert.equal(runs, 1);
    assert.equal(store.doubled.value, 0);

    store.increment();
    await rt.settle();
    assert.equal(runs, 2);
    assert.equal(store.count.value, 1);
    assert.equal(store.doubled.value, 2);

    store.increment(4);
    await rt.settle();
    assert.equal(store.count.value, 5);
    assert.equal(store.doubled.value, 10);

    store.reset();
    await rt.settle();
    assert.equal(store.count.value, 0);
    assert.deepEqual(seen, [0, 1, 5, 0]);
  });

  test('[ST2] importer bindings are read-only: .value and binding assignment trap WL2011', () => {
    const rt = createRuntime();
    const { store } = createCounterStore(rt, 3);

    assert.throws(() => {
      store.count.value = 99;
    }, (e) => e.code === 'WL2011');
    assert.throws(() => {
      store.count = 99;
    }, (e) => e.code === 'WL2011');
    assert.throws(() => {
      store.doubled.value = 99;
    }, (e) => e.code === 'WL2011');

    assert.equal(store.count.value, 3, 'no write leaked through');
    assert.equal(store.doubled.value, 6);
    assert.ok(Object.isFrozen(store), 'store surface frozen');
  });

  test('[ST3] store instances are isolated per page/runtime', async () => {
    const pageA = createRuntime({ moduleId: 'page-a' });
    const pageB = createRuntime({ moduleId: 'page-b' });
    const a = createCounterStore(pageA);
    const b = createCounterStore(pageB);

    a.store.increment();
    a.store.increment();
    assert.equal(a.store.count.value, 2);
    assert.equal(b.store.count.value, 0);

    let bRuns = 0;
    pageB.effect(() => {
      bRuns += 1;
      b.store.count.value;
    });
    pageB.mount();
    await pageB.settle();
    assert.equal(bRuns, 1);

    a.store.increment();
    await pageA.settle();
    await pageB.settle();
    assert.equal(bRuns, 1, 'page B effect must not react to page A store');
    assert.equal(b.store.count.value, 0);
  });

  test('[ST4] real ESM imported binding assignment throws; mutator works', async () => {
    const consumer = await import('../fixtures/esm-binding-consumer.mjs');
    consumer.doReset();
    assert.equal(consumer.readCount(), 0);
    consumer.bump(2);
    assert.equal(consumer.readCount(), 2);

    assert.throws(() => consumer.illegalAssign(99), TypeError);
    assert.equal(consumer.readCount(), 2, 'illegal import assignment did not mutate binding');
  });

  test('[ST5] reactive store ESM module is a cached singleton with working reactivity', async () => {
    const mod1 = await import('../fixtures/reactive-store.mjs');
    const mod3 = await import('../fixtures/reactive-store.mjs'); // cached namespace
    assert.equal(mod1.counter, mod3.counter, 'same module graph -> same store singleton');

    const rt = mod1.rt;
    let runs = 0;
    rt.effect(() => {
      runs += 1;
      mod1.counter.count.value;
    });
    rt.mount();
    await rt.settle();
    const before = mod1.counter.count.value;
    mod1.counter.increment();
    await rt.settle();
    assert.equal(mod1.counter.count.value, before + 1);
    assert.equal(runs, 2);
  });
});
