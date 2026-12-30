// Area 7 — SameValueZero key equality — plus the §5.7 LIS keyed-list
// reconciliation evidence (DOM reuse, item/index cells, removal cleanup).

import assert from 'node:assert/strict';
import { suite } from './harness.js';
import { createRuntime } from '../src/reactive.js';
import { sameValueZero, KeyIndex, validateKeyPass, lisIndices, planKeyedReorder } from '../src/keys.js';
import { KeyedList, createElement } from '../src/list.js';

suite('specs-keys', (test) => {
  // -------------------------------------------------------------------------
  // Area 7 — SameValueZero.
  // -------------------------------------------------------------------------
  test('[S7] key equality is SameValueZero: +0/-0 collide, NaN equals NaN', () => {
    // The required SVZ contract.
    assert.equal(sameValueZero(0, -0), true);
    assert.equal(sameValueZero(-0, 0), true);
    assert.equal(sameValueZero(NaN, NaN), true);
    assert.equal(sameValueZero(Number.NaN, 0 / 0), true);
    assert.equal(sameValueZero(1, 1), true);
    assert.equal(sameValueZero('x', 'x'), true);
    assert.equal(sameValueZero(null, null), true);
    assert.equal(sameValueZero(undefined, undefined), true);
    assert.equal(sameValueZero(null, undefined), false);
    assert.equal(sameValueZero(1, '1'), false);

    // Contrast with state/derived equality (Object.is, §5.4).
    assert.equal(Object.is(0, -0), false, 'Object.is distinguishes zeros');
    assert.equal(Object.is(NaN, NaN), true);
  });

  test('[S7b] Map-backed KeyIndex exhibits SVZ lookup for zeros and NaN', () => {
    const ki = new KeyIndex();
    ki.set(0, 'zero');
    assert.equal(ki.get(-0), 'zero', '-0 retrieves the +0 keyed entry');
    assert.ok(ki.has(-0));

    ki.set(NaN, 'nan');
    assert.equal(ki.get(NaN), 'nan', 'NaN retrieves the NaN-keyed entry');

    ki.set(1, 'one');
    assert.equal(ki.size, 3);

    // Plain Map behaves identically (the design says keys index in a Map).
    const m = new Map();
    m.set(-0, 'z');
    assert.equal(m.get(0), 'z');
    m.set(NaN, 'n');
    assert.equal(m.get(NaN), 'n');
  });

  test('[S7c] WL5005 validation: +0/-0 duplicates, NaN keys, null/undefined duplicates', () => {
    const records = [];
    const report = (code, message, extra) => records.push({ code, message, ...extra });

    // Valid pass.
    let r = validateKeyPass(['a', 'b', 1, 2, Symbol('s'), {}], report);
    assert.equal(r.valid, true);

    // +0/-0 collide under SVZ -> duplicate WL5005, flagged as zero collision.
    records.length = 0;
    r = validateKeyPass([0, -0, 1], report);
    assert.equal(r.valid, false);
    const dup = records.find((x) => x.reason === 'duplicate-key');
    assert.ok(dup, 'duplicate recorded');
    assert.equal(dup.code, 'WL5005');
    assert.equal(dup.zeroCollision, true);

    // NaN key is diagnosed even though Map can index it.
    records.length = 0;
    r = validateKeyPass([NaN, 1], report);
    assert.equal(r.valid, false);
    assert.ok(records.some((x) => x.reason === 'nan-key' && x.code === 'WL5005'));

    // NaN === NaN as a key: second NaN is both a NaN key and a duplicate.
    records.length = 0;
    r = validateKeyPass([NaN, NaN], report);
    assert.ok(records.some((x) => x.reason === 'nan-key'));
    assert.ok(records.some((x) => x.reason === 'duplicate-key'));
    assert.equal(r.index.get(NaN), 0, 'index still maps NaN via SVZ');

    // Duplicate null / undefined / string keys.
    for (const keys of [
      [null, null],
      [undefined, undefined],
      ['a', 'a'],
    ]) {
      const recs = [];
      validateKeyPass(keys, (c, m, e) => recs.push(e));
      assert.ok(recs.some((x) => x.reason === 'duplicate-key'), `duplicate for ${keys}`);
    }
  });

  // -------------------------------------------------------------------------
  // LIS planner.
  // -------------------------------------------------------------------------
  test('[S7d] LIS indices and keyed reorder plan are correct', () => {
    assert.deepEqual(lisIndices([]), []);
    assert.deepEqual(lisIndices([1, 2, 3]), [0, 1, 2]);
    assert.deepEqual(lisIndices([3, 2, 1]), [2]); // any one is a valid LIS
    assert.deepEqual(lisIndices([3, 0, 2, 1]), [1, 3]); // values [0,1]

    const plan = planKeyedReorder(['a', 'b', 'c', 'd'], ['d', 'a', 'c', 'b']);
    assert.deepEqual(plan.creates, []);
    assert.deepEqual(plan.removeKeys, []);
    assert.deepEqual(plan.stableKeys.sort(), ['a', 'b']);
    assert.deepEqual(plan.movedKeys.sort(), ['c', 'd']);
  });

  // -------------------------------------------------------------------------
  // Keyed list over the fake DOM: exact reuse + LIS move minimality.
  // -------------------------------------------------------------------------
  test('[S7e] keyed reorder reuses every node, moves exactly the non-LIS keys', async () => {
    const rt = createRuntime();
    rt.mount();
    const host = createElement('ul');
    const list = new KeyedList(rt, host, { key: (item) => item.id });

    const items4 = [
      { id: 'a', label: 'A' },
      { id: 'b', label: 'B' },
      { id: 'c', label: 'C' },
      { id: 'd', label: 'D' },
    ];
    list.update(items4);
    await rt.settle();
    assert.deepEqual(list.domKeyOrder(), ['a', 'b', 'c', 'd']);
    assert.equal(list.createCount, 4);

    const nodeBefore = new Map(list.slices.map((s) => [s.key, s.root]));
    const instanceBefore = new Map(list.slices.map((s) => [s.key, s.instanceId]));

    list.update([
      { id: 'd', label: 'D' },
      { id: 'a', label: 'A' },
      { id: 'c', label: 'C' },
      { id: 'b', label: 'B' },
    ]);
    await rt.settle();

    assert.deepEqual(list.domKeyOrder(), ['d', 'a', 'c', 'b']);
    assert.equal(list.createCount, 4, 'zero nodes recreated on reorder');
    assert.equal(list.removeCount, 0);

    // Exact DOM reuse: same FakeNode and same item instance per key.
    for (const s of list.slices) {
      assert.equal(s.root, nodeBefore.get(s.key), `node reused for ${s.key}`);
      assert.equal(s.instanceId, instanceBefore.get(s.key), `instance preserved for ${s.key}`);
    }

    // LIS-stable keys receive zero insertBefore/move operations.
    assert.deepEqual([...list.lastStableKeys].sort(), ['a', 'b']);
    assert.deepEqual([...list.lastMovedKeys].sort(), ['c', 'd']);
    for (const key of list.lastStableKeys) {
      assert.equal(list.moveCountByKey.get(key) ?? 0, 0, `stable ${key} not moved`);
    }
    assert.equal(list.moveCount, 2, 'exactly two physical moves');
    const moveOps = list.ops.filter((o) => o.type === 'move');
    assert.deepEqual(moveOps.map((o) => o.key).sort(), ['c', 'd']);
  });

  test('[S7f] reactive item/index cells update text in place after reorder', async () => {
    const rt = createRuntime();
    rt.mount();
    const host = createElement('ul');
    const list = new KeyedList(rt, host, { key: (item) => item.id });
    list.update([
      { id: 'a', label: 'A' },
      { id: 'b', label: 'B' },
    ]);
    await rt.settle();

    list.update([
      { id: 'b', label: 'B2' },
      { id: 'a', label: 'A2' },
    ]);
    await rt.settle();

    const byKey = new Map(list.slices.map((s) => [s.key, s]));
    assert.equal(byKey.get('b').indexCell.value, 0);
    assert.equal(byKey.get('a').indexCell.value, 1);
    assert.equal(byKey.get('b').itemCell.value.label, 'B2');
    assert.equal(byKey.get('a').itemCell.value.label, 'A2');

    // Bound text nodes updated through the per-item effects (no recreation).
    assert.equal(byKey.get('b').root.textContent, '0:B2');
    assert.equal(byKey.get('a').root.textContent, '1:A2');
    assert.deepEqual(list.domKeyOrder(), ['b', 'a']);
  });

  test('[S7g] removal disposes item effects and detaches nodes; creation appends', async () => {
    const rt = createRuntime();
    rt.mount();
    const host = createElement('ul');
    const cleaned = [];
    const list = new KeyedList(rt, host, {
      key: (item) => item.id,
      renderItem: (runtime, slice) => {
        const root = createElement('li');
        const h = runtime.effect(() => {
          slice.itemCell.value; // track
        });
        slice.dispose = () => {
          cleaned.push(slice.key);
          h.dispose();
        };
        return root;
      },
    });

    list.update([{ id: 'a' }, { id: 'b' }, { id: 'c' }, { id: 'd' }]);
    await rt.settle();
    list.update([{ id: 'a' }, { id: 'c' }, { id: 'e' }]);
    await rt.settle();

    assert.deepEqual(list.domKeyOrder(), ['a', 'c', 'e']);
    assert.equal(list.removeCount, 2);
    assert.equal(list.createCount, 5); // a,b,c,d then e
    assert.deepEqual(cleaned.sort(), ['b', 'd'], 'removed slices disposed');
    for (const key of ['b', 'd']) {
      const removed = list.ops.find((o) => o.type === 'remove' && o.key === key);
      assert.ok(removed);
    }
    // Detached roots have no parent.
    const removedRoots = list.ops
      .filter((o) => o.type === 'remove')
      .map((o) => o.nodeId);
    assert.equal(removedRoots.length, 2);
  });

  test('[S7h] duplicate keys in a list pass emit WL5005 through the runtime', () => {
    const rt = createRuntime();
    rt.mount();
    const host = createElement('ul');
    const list = new KeyedList(rt, host, { key: (item) => item.k });
    list.update([{ k: 'x' }, { k: 'x' }, { k: 'y' }]);
    const codes = rt.diagnostics.filter((d) => d.code === 'WL5005');
    assert.ok(codes.length >= 1, 'WL5005 emitted for duplicate list keys');
  });

  test('[S7i] index keys model unkeyed identity: in-place updates, zero moves', async () => {
    const rt = createRuntime();
    rt.mount();
    const host = createElement('ul');
    // Unkeyed #for uses strict index identity (§5.7.4); expressing the key as
    // the index through the same reconciler yields exactly that behavior.
    const list = new KeyedList(rt, host, { key: (_item, index) => index });

    list.update([{ label: 'A' }, { label: 'B' }, { label: 'C' }]);
    await rt.settle();
    const nodes = new Map(list.slices.map((s) => [s.key, s.root]));

    list.update([{ label: 'X' }, { label: 'Y' }, { label: 'Z' }]);
    await rt.settle();

    assert.deepEqual(list.domKeyOrder(), [0, 1, 2]);
    assert.equal(list.createCount, 3, 'no nodes recreated for same-length index list');
    assert.equal(list.moveCount, 0, 'index identity never reorders');
    for (const s of list.slices) assert.equal(s.root, nodes.get(s.key));
    assert.equal(list.slices[0].root.textContent, '0:X');
    assert.equal(list.slices[2].root.textContent, '2:Z');
  });

  test('[S7j] symbol and stable object identity keys work; shape-equal objects differ', () => {
    const sym = Symbol('row');
    const objKey = { id: 'obj-1' };
    const report = [];
    const r = validateKeyPass([sym, objKey, 's', 42, null], (c, m, e) => report.push(e));
    assert.equal(r.valid, true);

    const ki = new KeyIndex();
    ki.set(sym, 'symbol');
    ki.set(objKey, 'object');
    assert.equal(ki.get(sym), 'symbol');
    assert.equal(ki.get(objKey), 'object');

    // Different object references are distinct keys even with equal shape.
    ki.set({ id: 'obj-1' }, 'lookalike');
    assert.equal(ki.size, 3);
    assert.equal(ki.get({ id: 'obj-1' }), undefined);
  });
});
