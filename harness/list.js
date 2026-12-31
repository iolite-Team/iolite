// Minimal keyed-list reconciler over a FAKE DOM for Prototype 2.
//
// This is NOT a browser-DOM implementation and does not prove real layout,
// but it exercises the exact §5.7.3 algorithm the gate names:
//   * keys indexed in a Map (SameValueZero) — see keys.js
//   * reused keyed slices keep the SAME node/instance identity
//   * LIS of surviving old positions decides which nodes are not moved
//   * backward anchor walk performs the minimum insertBefore moves
//   * item/index are reactive per-item cells updated in place (§5.7.3,
//     design lines 462 and 1151-1152)
//
// Every DOM mutation is recorded in `ops` and per-node move counts so the
// "exact DOM reuse on LIS reorder" gate can be checked with real numbers.

import { lisIndices, validateKeyPass } from './keys.js';

let nodeSeq = 0;

export class FakeNode {
  constructor(kind = 'element', tag = null) {
    this.id = ++nodeSeq;
    this.kind = kind; // 'element' | 'text'
    this.tag = tag;
    this.children = [];
    this.parent = null;
    this.text = '';
    this.key = undefined;
  }

  appendChild(child) {
    if (child.parent) child.parent.removeChild(child);
    child.parent = this;
    this.children.push(child);
    return child;
  }

  insertBefore(child, ref) {
    if (child.parent) child.parent.removeChild(child);
    child.parent = this;
    if (ref === null || ref === undefined) {
      this.children.push(child);
    } else {
      const i = this.children.indexOf(ref);
      if (i === -1) throw new Error('FakeNode.insertBefore: reference node not a child');
      this.children.splice(i, 0, child);
    }
    return child;
  }

  removeChild(child) {
    const i = this.children.indexOf(child);
    if (i === -1) throw new Error('FakeNode.removeChild: node not a child');
    this.children.splice(i, 1);
    child.parent = null;
    return child;
  }

  // Concatenated text of descendant text nodes (test convenience).
  get textContent() {
    if (this.kind === 'text') return this.text;
    return this.children.map((c) => c.textContent).join('');
  }
}

export function createElement(tag) {
  return new FakeNode('element', tag);
}
export function createText(text = '') {
  const n = new FakeNode('text', null);
  n.text = text;
  return n;
}

let instanceSeq = 0;

// Default item view: <li key> with one text node bound to
// `${index}:${item.label}` through a real effect, proving item/index cells
// drive text updates without recreating the slice.
function defaultRenderItem(rt, slice) {
  const root = createElement('li');
  const text = createText('');
  root.appendChild(text);
  const effectHandle = rt.effect(() => {
    const item = slice.itemCell.value;
    const idx = slice.indexCell.value;
    text.text = `${idx}:${item && item.label != null ? item.label : String(item)}`;
  });
  slice.dispose = () => effectHandle.dispose();
  return root;
}

export class KeyedList {
  // host: FakeNode element that owns the item roots.
  // options: { key: (item,index)=>key, renderItem?: (rt,slice)=>FakeNode }
  constructor(rt, host, options = {}) {
    this.rt = rt;
    this.host = host;
    this.keyFn = options.key ?? ((item) => item.id);
    this.renderItem = options.renderItem ?? defaultRenderItem;
    this.slices = [];
    this.ops = [];
    this.moveCountByKey = new Map();
    this.createCount = 0;
    this.removeCount = 0;
    this.moveCount = 0;
  }

  _record(op) {
    this.ops.push({ at: this.ops.length, ...op });
  }

  update(items) {
    const rt = this.rt;
    const keys = items.map((item, i) => this.keyFn(item, i));

    // §5.7.3: NaN keys and duplicate keys (SVZ, incl. +0/-0) emit WL5005.
    validateKeyPass(keys, (code, message, extra) => rt.report(code, message, extra));

    const oldIndexByKey = new Map(); // SVZ
    this.slices.forEach((s, i) => oldIndexByKey.set(s.key, i));

    const newSlices = new Array(items.length);
    const newIndexToOldIndex = new Array(items.length).fill(-1);
    const reusedSeq = []; // { newIndex, oldIndex, key }

    // 1) Build new slices: reuse + in-place cell update, or create.
    items.forEach((item, newIndex) => {
      const key = keys[newIndex];
      const oldIndex = oldIndexByKey.has(key) ? oldIndexByKey.get(key) : -1;

      if (oldIndex !== -1) {
        const slice = this.slices[oldIndex];
        slice.item = item;
        slice.index = newIndex;
        // Reactive per-item cells update in place (§5.7.3).
        slice.itemCell.value = item;
        slice.indexCell.value = newIndex;
        newIndexToOldIndex[newIndex] = oldIndex;
        reusedSeq.push({ newIndex, oldIndex, key });
        this._record({ type: 'reuse', key, nodeId: slice.root.id, newIndex, oldIndex });
        newSlices[newIndex] = slice;
      } else {
        const itemCell = rt.state(item);
        const indexCell = rt.state(newIndex);
        const slice = {
          key,
          item,
          index: newIndex,
          itemCell,
          indexCell,
          root: null,
          dispose: null,
          instanceId: ++instanceSeq,
        };
        slice.root = this.renderItem(rt, slice);
        slice.root.key = key;
        newIndexToOldIndex[newIndex] = -1;
        this.createCount += 1;
        this._record({ type: 'create', key, nodeId: slice.root.id, newIndex });
        newSlices[newIndex] = slice;
      }
    });

    // 2) Remove old slices absent from the new key set (dispose effects first).
    const newKeySet = new Set(newSlices.map((s) => s.key));
    for (const slice of this.slices) {
      if (!newKeySet.has(slice.key)) {
        try {
          slice.dispose?.();
        } catch {
          /* disposal errors must not break reconciliation */
        }
        this.host.removeChild(slice.root);
        this.removeCount += 1;
        this._record({ type: 'remove', key: slice.key, nodeId: slice.root.id });
      }
    }

    // 3) LIS over old positions of reused slices in new order.
    const lisSeqIndices = lisIndices(reusedSeq.map((r) => r.oldIndex));
    const stableNewIndices = new Set(lisSeqIndices.map((si) => reusedSeq[si].newIndex));
    this.lastStableKeys = reusedSeq
      .filter((r) => stableNewIndices.has(r.newIndex))
      .map((r) => r.key);
    this.lastMovedKeys = reusedSeq
      .filter((r) => !stableNewIndices.has(r.newIndex))
      .map((r) => r.key);

    // 4) Backward anchor walk: insert/move only non-stable + new nodes.
    let anchor = null;
    for (let i = newSlices.length - 1; i >= 0; i -= 1) {
      const slice = newSlices[i];
      const el = slice.root;
      const isNew = newIndexToOldIndex[i] === -1;
      const isStable = stableNewIndices.has(i);

      if (isNew) {
        this.host.insertBefore(el, anchor);
        this._record({ type: 'insert-new', key: slice.key, nodeId: el.id, newIndex: i });
      } else if (!isStable) {
        const wasConnected = el.parent === this.host;
        this.host.insertBefore(el, anchor);
        this.moveCount += 1;
        this.moveCountByKey.set(slice.key, (this.moveCountByKey.get(slice.key) ?? 0) + 1);
        this._record({
          type: 'move',
          key: slice.key,
          nodeId: el.id,
          newIndex: i,
          wasConnected,
        });
      }
      // Stable reused nodes receive NO insertBefore call.
      anchor = el;
    }

    this.slices = newSlices;
    return this.slices;
  }

  // Current host root keys in DOM order.
  domKeyOrder() {
    return this.host.children.map((c) => c.key);
  }
}
