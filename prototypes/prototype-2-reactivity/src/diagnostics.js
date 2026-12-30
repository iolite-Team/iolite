// Structured runtime diagnostics for Prototype 2.
// Codes are taken verbatim from design.md §9.5 (lines ~848) and §5.4–§5.8.
// WL5010 is NOT in the design's code table; it is a prototype-local bucket for
// uncaught effect callbacks (the design routes these through __wl_reportError
// with phase:"effect" but assigns no dedicated WL code — see REPORT.md).

export const CODES = Object.freeze({
  DERIVED_WRITE_OR_CYCLE: 'WL5002', // §5.4: state write in derived / runtime derived cycle
  EFFECT_LOOP: 'WL5003',            // §5.4.5: >100 flush cycles in one tick
  INVALID_EFFECT_RETURN: 'WL5004',  // §5.5.3: effect returned non-function/non-Promise
  BAD_KEY: 'WL5005',                // §5.7.3: NaN or duplicate list key
  STORE_OR_REF_READONLY: 'WL2011',  // §5.8 / §4.3.4: assignment to imported binding / ref
});

export class WLRuntimeError extends Error {
  constructor(code, message, extra = {}) {
    super(`[${code}] ${message}`);
    this.name = 'WLRuntimeError';
    this.code = code;
    for (const [k, v] of Object.entries(extra)) this[k] = v;
  }
}

// The design (§5.10) requires routing through globalThis.__wl_reportError in
// both dev and prod, falling back to console.error when no hook is registered.
// A runtime may also carry its own sink for test isolation.
export function emitDiagnostic(diag, sink) {
  const record = {
    schemaVersion: '1.0.0',
    reportedAt: new Date().toISOString(),
    ...diag,
  };
  if (typeof sink === 'function') {
    try { sink(record); } catch { /* a broken sink must not change semantics */ }
  }
  const hook = globalThis.__wl_reportError;
  if (typeof hook === 'function') {
    try { hook(record); } catch { /* ignore host hook failure */ }
  } else if (!sink) {
    // Design fallback: never swallow silently.
    try { console.error(record); } catch { /* no console */ }
  }
  return record;
}
