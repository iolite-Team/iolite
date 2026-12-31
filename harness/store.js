// Shared stores for Prototype 2 (design §5.8).
//
// The authored form is `export let count = state(0)` in a utility module;
// the compiler rewrites bare reads/writes (§4.3). At the runtime-helper
// level this prototype exposes the same CONTRACT:
//   * state/derived bindings are read-only live reactive views to importers;
//   * direct assignment traps with WL2011;
//   * mutation goes exclusively through exported mutator functions;
//   * a store instance is per page/runtime — factories give zero cross-page
//     leakage.
//
// `defineStore(rt, setup)` runs `setup` against the runtime's primitives and
// returns `{ store, bindings, mutators }`. `setup` returns
// `{ bindings: { name: handle }, mutators: { name: fn } }`.

import { CODES, WLRuntimeError } from './diagnostics.js';

export function defineStore(rt, setup) {
  const { bindings = {}, mutators = {} } = setup({
    state: rt.state,
    derived: rt.derived,
  });

  // Public store object: each binding is an accessor whose getter returns the
  // read-only live view's current value? No — keep the view object so `.value`
  // reads stay reactive through the same node. The store property itself is
  // also assignment-protected (WL2011) to model the immutable ESM binding.
  const store = {};
  const views = {};

  for (const [name, handle] of Object.entries(bindings)) {
    const view = rt.readonly(handle);
    views[name] = view;
    Object.defineProperty(store, name, {
      enumerable: true,
      configurable: false,
      get() {
        return view;
      },
      set(_v) {
        throw new WLRuntimeError(
          CODES.STORE_OR_REF_READONLY,
          `cannot assign to imported store binding "${name}"; use an exported mutator`,
          { phase: 'store-binding-write', binding: name },
        );
      },
    });
  }

  for (const [name, fn] of Object.entries(mutators)) {
    if (typeof fn !== 'function') throw new TypeError(`mutator ${name} must be a function`);
    Object.defineProperty(store, name, {
      enumerable: true,
      configurable: false,
      writable: false,
      value: fn,
    });
  }

  // Freeze the store object itself (accessors/methods only; reactive values
  // live behind views and are not frozen as a consequence).
  Object.freeze(store);

  return { store, views, bindings, mutators };
}

// The canonical counter store from design §3.10 example 3 (lines 300-310):
//   export let count = state(0)
//   export const doubled = derived(() => count * 2)
//   export function increment(step = 1) { count += step }
export function createCounterStore(rt, initial = 0) {
  return defineStore(rt, ({ state, derived }) => {
    const count = state(initial);
    const doubled = derived(() => count.value * 2);
    function increment(step = 1) {
      count.value += step;
    }
    function reset() {
      count.value = initial;
    }
    return {
      bindings: { count, doubled },
      mutators: { increment, reset },
    };
  });
}
