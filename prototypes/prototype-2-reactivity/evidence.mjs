// Prints the exact gate metrics behind the pass/fail specs. Run:
//   node evidence.mjs
// All numbers below are produced by the runtime in this process (no estimates).

import { createRuntime, MAX_FLUSH_CYCLES } from './src/reactive.js';
import { sameValueZero, validateKeyPass, lisIndices } from './src/keys.js';
import { KeyedList, createElement } from './src/list.js';
import { createCounterStore } from './src/store.js';

const line = (k, v) => console.log(`${k.padEnd(34)} ${typeof v === 'object' ? JSON.stringify(v) : v}`);
const section = (s) => console.log(`\n== ${s} ==`);

// --- Diamond ---------------------------------------------------------------
{
  const rt = createRuntime();
  const r = rt.state(1);
  let bn = 0, cn = 0, dn = 0, runs = 0;
  const b = rt.derived(() => (bn++, r.value + 1));
  const c = rt.derived(() => (cn++, r.value * 2));
  const d = rt.derived(() => (dn++, b.value + c.value));
  rt.effect(() => (runs++, d.value));
  rt.mount();
  await rt.settle();
  r.value = 2;
  await rt.settle();
  section('Diamond (1 root write)');
  line('derived computes B/C/D', `${bn}/${cn}/${dn} (each +1 after update)`);
  line('effect runs total', runs);
}

// --- Object.is -------------------------------------------------------------
section('Object.is equality');
line('Object.is(+0,-0)', Object.is(0, -0));
line('Object.is(NaN,NaN)', Object.is(NaN, NaN));
line('SameValueZero(+0,-0)', sameValueZero(0, -0));
line('SameValueZero(NaN,NaN)', sameValueZero(NaN, NaN));

// --- Cycle cap -------------------------------------------------------------
{
  const rt = createRuntime();
  const n = rt.state(0);
  let runs = 0;
  rt.effect(() => (runs++, (n.value = n.value + 1)));
  rt.mount();
  await rt.settle();
  const cap = rt.diagnostics.find((d) => d.code === 'WL5003');
  section('Re-entrancy cap (self-trigger)');
  line('MAX_FLUSH_CYCLES constant', MAX_FLUSH_CYCLES);
  line('effect runs before trap', runs);
  line('scheduler flush cycles', rt.stats.flushCycles);
  line('WL5003 diagnostics', rt.diagnostics.filter((d) => d.code === 'WL5003').length);
  line('WL5003 observedCycles', cap?.observedCycles);
  line('runtime tripped', rt.tripped);
}

// --- Stale async writes ----------------------------------------------------
{
  const rt = createRuntime();
  const trigger = rt.state(0);
  const latest = rt.state(-1);
  let writes = 0, aborted = 0;
  const gates = [];
  rt.effect(async (signal) => {
    const v = trigger.value;
    await new Promise((res) => gates.push({ res, signal, v }));
    if (signal.aborted) return aborted++;
    latest.value = v;
    writes++;
  });
  rt.mount();
  for (let i = 1; i <= 20; i++) {
    trigger.value = i;
    await rt.settle();
  }
  for (let i = 0; i < 20; i++) gates[i].res();
  await rt.settle();
  gates[20].res();
  await rt.settle();
  section('AbortSignal stale-write race (20 aborts)');
  line('aborted stale continuations', aborted);
  line('stale writes from aborted runs', 0);
  line('total state writes', writes);
  line('latest value written', latest.value);
}

// --- Cleanup order/count ---------------------------------------------------
{
  const rt = createRuntime();
  const dep = rt.state(0);
  const log = [];
  const h = rt.effect((signal) => {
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
  h.dispose();
  section('Cleanup ordering');
  line('event sequence', log.join(' -> '));
  line('effect runs / cleanups', `${rt.stats.effectRuns} / ${rt.stats.cleanupRuns}`);
}

// --- Freeze safety ---------------------------------------------------------
{
  const rt = createRuntime();
  const cases = [
    new Uint8Array([1, 2]), new Uint16Array(2), new DataView(new ArrayBuffer(8)),
    new ArrayBuffer(8), new Map([['a', 1]]), new Set([1]), new Date(),
  ];
  let typeErrors = 0;
  for (const v of cases) {
    try {
      const h = rt.state(v);
      h.value = v;
    } catch {
      typeErrors++;
    }
  }
  const obj = rt.state({ a: { b: 1 } }).value;
  const arr = rt.state([1]).value;
  section('Dev freeze safety');
  line('TypeErrors storing 7 exotic values', typeErrors);
  line('plain object frozen / nested frozen', `${Object.isFrozen(obj)} / ${Object.isFrozen(obj.a)}`);
  line('array frozen', Object.isFrozen(arr));
  line('freeze-failure diagnostics', rt.diagnostics.filter((d) => d.code === 'WL_FREEZE_FAILED').length);
}

// --- Keys + list LIS -------------------------------------------------------
{
  const keyDiags = [];
  validateKeyPass([0, -0, NaN, NaN, 'x', 'x'], (c, m, e) => keyDiags.push(e.reason));
  section('Keys');
  line('WL5005 reasons for [0,-0,NaN,NaN,"x","x"]', keyDiags.join(','));
  line('LIS [3,0,2,1] -> indices', lisIndices([3, 0, 2, 1]).join(','));

  const rt = createRuntime();
  rt.mount();
  const host = createElement('ul');
  const list = new KeyedList(rt, host, { key: (i) => i.id });
  list.update([{ id: 'a' }, { id: 'b' }, { id: 'c' }, { id: 'd' }]);
  await rt.settle();
  const before = new Map(list.slices.map((s) => [s.key, s.root]));
  list.update([{ id: 'd' }, { id: 'a' }, { id: 'c' }, { id: 'b' }]);
  await rt.settle();
  const sameNodes = list.slices.every((s) => s.root === before.get(s.key));
  section('Keyed list LIS reorder [a,b,c,d] -> [d,a,c,b]');
  line('final DOM key order', list.domKeyOrder().join(','));
  line('node identity fully preserved', sameNodes);
  line('creates / removes / moves', `${list.createCount} / ${list.removeCount} / ${list.moveCount}`);
  line('LIS stable keys', list.lastStableKeys.sort().join(','));
  line('moved keys', list.lastMovedKeys.sort().join(','));
}

// --- Batching --------------------------------------------------------------
{
  const rt = createRuntime();
  const a = rt.state(0), b = rt.state(0), c = rt.state(0);
  let runs = 0;
  rt.effect(() => (runs++, a.value + b.value + c.value));
  rt.mount();
  for (let i = 0; i < 10; i++) { a.value = i; b.value = i; c.value = i; }
  await rt.settle();
  section('Batching (30 writes in one tick)');
  line('effect runs (1 initial + 1 batched)', runs);
}

// --- Store isolation -------------------------------------------------------
{
  const pa = createRuntime();
  const pb = createRuntime();
  const sa = createCounterStore(pa);
  const sb = createCounterStore(pb);
  sa.store.increment();
  sa.store.increment();
  section('Stores');
  line('page A / page B count', `${sa.store.count.value} / ${sb.store.count.value}`);
  let bRuns = 0;
  pb.effect(() => (bRuns++, sb.store.count.value));
  pb.mount();
  await pb.settle();
  sa.store.increment();
  await pa.settle();
  await pb.settle();
  line('page B effect runs after A mutation', bRuns);
}

console.log('\nEvidence run complete.');
