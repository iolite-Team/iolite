// Tiny zero-dependency test runner for Prototype 2.
// Supports named suites/tests, async tests, per-test timeout, and emits both
// human output and the §9.8 JSON result shape (schemaVersion 1.0.0).

import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const registered = [];
const color =
  process.stdout.isTTY && !process.env.NO_COLOR
    ? { green: (s) => `\x1b[32m${s}\x1b[0m`, red: (s) => `\x1b[31m${s}\x1b[0m` }
    : { green: (s) => s, red: (s) => s };

// suite(file, (it) => { it(name, fn) ... })
export function suite(file, body) {
  const it = (name, fn, opts = {}) => {
    registered.push({ file, name, fn, timeout: opts.timeout ?? 10000 });
  };
  body(it);
}

function withTimeout(promise, ms, name) {
  let timer;
  const timeout = new Promise((_resolve, reject) => {
    timer = setTimeout(() => reject(new Error(`test timed out after ${ms}ms: ${name}`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

export async function runAll({ jsonPath } = {}) {
  const started = Date.now();
  const results = [];
  let passed = 0;
  let failed = 0;

  for (const t of registered) {
    const t0 = Date.now();
    let status = 'passed';
    let error = null;
    try {
      await withTimeout(Promise.resolve().then(() => t.fn()), t.timeout, t.name);
      passed += 1;
      process.stdout.write(`  ${color.green('✓')} ${t.name}\n`);
    } catch (err) {
      status = 'failed';
      failed += 1;
      error = {
        name: err?.name ?? 'Error',
        message: err?.message ?? String(err),
        stack: (err?.stack ?? '').split('\n').slice(0, 6).join('\n'),
        code: err?.code ?? null,
      };
      process.stdout.write(`  ${color.red('✗ ' + t.name)}\n`);
      process.stdout.write(`      ${error.name}: ${error.message}\n`);
    }
    results.push({
      file: t.file,
      name: t.name,
      tier: 'unit',
      status,
      durationMs: Date.now() - t0,
      error,
    });
  }

  const durationMs = Date.now() - started;
  const summary = { passed, failed, skipped: 0, total: registered.length, durationMs };
  const report = { schemaVersion: '1.0.0', summary, results };

  if (jsonPath) {
    const abs = path.isAbsolute(jsonPath)
      ? jsonPath
      : path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', jsonPath);
    writeFileSync(abs, JSON.stringify(report, null, 2));
  }

  process.stdout.write('\n');
  process.stdout.write(
    `Tests: ${passed} passed, ${failed} failed, ${registered.length} total (${durationMs}ms)\n`,
  );
  return report;
}
