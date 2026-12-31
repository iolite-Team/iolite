// List key semantics for Prototype 2 (design §5.7.3).
//
// Keys are indexed in a JS Map, whose lookup is SameValueZero: +0/-0 collide
// and NaN equals NaN. This is deliberately DIFFERENT from the Object.is
// equality used by state/derived (§5.4): Object.is(+0,-0) === false while
// SameValueZero(+0,-0) === true.
//
// Tension logged in REPORT.md: §5.7.3 says NaN keys (and duplicate keys,
// including +0/-0 collisions) in one pass emit WL5005 even though the Map
// layer can index NaN. We therefore provide BOTH:
//   - sameValueZero / KeyIndex: the equality + indexing primitive (accepts NaN)
//   - validateKeyPass: the list reconciler's WL5005 validity gate.

import { CODES, WLRuntimeError } from './diagnostics.js';

// SameValueZero per ECMAScript (Map/Set key equality).
export function sameValueZero(a, b) {
  if (a === b) return true; // +0 === -0 is true; identical values
  return Number.isNaN(a) && Number.isNaN(b);
}

// Thin Map wrapper that makes the SVZ contract explicit and testable.
export class KeyIndex {
  constructor(entries = []) {
    this.map = new Map(entries);
  }
  get size() {
    return this.map.size;
  }
  has(key) {
    return this.map.has(key);
  }
  get(key) {
    return this.map.get(key);
  }
  set(key, value) {
    this.map.set(key, value);
    return this;
  }
  // Explicit equality probe independent of Map storage.
  static eq(a, b) {
    return sameValueZero(a, b);
  }
}

// Validate one #for key pass. Returns { valid, records, index } where `index`
// maps each valid unique key to its first position. Every NaN occurrence and
// every duplicate (SVZ) occurrence produces a WL5005 record via `report`
// (or throws if `{ throwOnDiagnostic: true }`).
export function validateKeyPass(keys, report, options = {}) {
  const index = new Map();
  const records = [];
  const seen = new Map(); // key -> first index (Map uses SVZ)

  keys.forEach((key, i) => {
    if (typeof key === 'number' && Number.isNaN(key)) {
      const rec = {
        code: CODES.BAD_KEY,
        message: `NaN key at index ${i} is not a valid list key (WL5005)`,
        phase: 'list-key',
        index: i,
        reason: 'nan-key',
      };
      records.push(rec);
      report?.(rec.code, rec.message, rec);
      if (options.throwOnDiagnostic) throw new WLRuntimeError(rec.code, rec.message, rec);
    }

    if (seen.has(key)) {
      const first = seen.get(key);
      const rec = {
        code: CODES.BAD_KEY,
        message: `duplicate list key at index ${i} (first seen at ${first}); keys must be unique (WL5005)`,
        phase: 'list-key',
        index: i,
        firstIndex: first,
        reason: 'duplicate-key',
        // Expose whether the collision is the +0/-0 SVZ case for tests/report.
        zeroCollision:
          (key === 0 || Object.is(key, -0)) &&
          (keys[first] === 0 || Object.is(keys[first], -0)) &&
          !Object.is(key, keys[first]),
      };
      records.push(rec);
      report?.(rec.code, rec.message, rec);
      if (options.throwOnDiagnostic) throw new WLRuntimeError(rec.code, rec.message, rec);
    } else {
      seen.set(key, i);
      index.set(key, i);
    }
  });

  return { valid: records.length === 0, records, index };
}

// Longest Increasing Subsequence of a numeric sequence, returned as indices
// INTO `sequence` (not values). Used by the keyed reconciler to decide which
// surviving slices are already in relative order and need no move (§5.7.3).
// O(n log n).
export function lisIndices(sequence) {
  const n = sequence.length;
  if (n === 0) return [];
  const tails = []; // tail values
  const tailPos = []; // index into sequence of each tail
  const prev = new Array(n).fill(-1);

  for (let i = 0; i < n; i += 1) {
    const x = sequence[i];
    let lo = 0;
    let hi = tails.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (tails[mid] < x) lo = mid + 1;
      else hi = mid;
    }
    if (lo > 0) prev[i] = tailPos[lo - 1];
    if (lo === tails.length) {
      tails.push(x);
      tailPos.push(i);
    } else {
      tails[lo] = x;
      tailPos[lo] = i;
    }
  }

  const result = [];
  let k = tailPos[tailPos.length - 1];
  while (k >= 0) {
    result.push(k);
    k = prev[k];
  }
  result.reverse();
  return result;
}

// Plan a keyed reorder without touching a DOM: given old keys in current
// order and new keys in target order, classify creates/removes/reuses and
// compute the LIS-stable subset of reused keys.
export function planKeyedReorder(oldKeys, newKeys) {
  const oldPos = new Map(); // SVZ
  oldKeys.forEach((k, i) => oldPos.set(k, i));

  const reused = []; // { key, newIndex, oldIndex }
  const creates = []; // { key, newIndex }
  const newToOld = []; // old index or -1 per new position

  newKeys.forEach((key, newIndex) => {
    if (oldPos.has(key)) {
      const oldIndex = oldPos.get(key);
      reused.push({ key, newIndex, oldIndex });
      newToOld.push(oldIndex);
    } else {
      creates.push({ key, newIndex });
      newToOld.push(-1);
    }
  });

  const newKeySet = new Set(newKeys); // SameValueZero (NaN / ±0 aware)
  const removeKeys = oldKeys.filter((k) => !newKeySet.has(k));

  // LIS over old positions of reused items in new order.
  const reusedOldPositions = reused.map((r) => r.oldIndex);
  const lisPositions = new Set(lisIndices(reusedOldPositions));
  const stableKeys = new Set();
  const movedKeys = [];
  reused.forEach((r, seqIndex) => {
    if (lisPositions.has(seqIndex)) stableKeys.add(r.key);
    else movedKeys.push(r.key);
  });

  return {
    newToOld,
    reused,
    creates,
    removeKeys,
    stableKeys: Array.from(stableKeys),
    movedKeys,
  };
}
