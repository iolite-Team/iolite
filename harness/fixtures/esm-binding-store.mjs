// Native ESM live-binding store (design §5.8 / §3.10 example 3 shape).
// `export let` gives importers a live but read-only binding by ESM semantics.
export let count = 0;

export function increment(step = 1) {
  count += step;
}

export function reset() {
  count = 0;
}
