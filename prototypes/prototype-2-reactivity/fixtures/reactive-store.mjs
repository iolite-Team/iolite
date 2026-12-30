// A module-scoped reactive store singleton, the runtime-helper analog of a
// utility module (design §5.8). ESM module caching gives one store per module
// graph (per page load); createCounterStore(rt) factories give per-page
// isolation when a fresh runtime/graph is created.
import { createRuntime } from '../src/reactive.js';
import { createCounterStore } from '../src/store.js';

export const rt = createRuntime({ moduleId: 'fixture:counter-store' });
export const counter = createCounterStore(rt).store;
