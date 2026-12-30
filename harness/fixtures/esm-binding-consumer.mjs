// Simulates an importer module. ESM imported bindings are immutable: the
// assignment below is legal syntax but throws a TypeError at runtime when
// executed (verified on Node v26). The Iolite compiler would additionally
// emit WL2011 before runtime (design §5.8).
import { count, increment, reset } from './esm-binding-store.mjs';

export function readCount() {
  return count;
}
export function bump(step) {
  increment(step);
}
export function doReset() {
  reset();
}
export function illegalAssign(v) {
  count = v; // eslint-disable-line no-import-assign
}
