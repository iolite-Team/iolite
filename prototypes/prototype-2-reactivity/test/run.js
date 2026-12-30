// Prototype 2 spec entry point. Importing each spec module registers its
// named tests with the tiny harness, then runAll executes them and writes
// test-results.json (design §9.8 shape).

import { runAll } from './harness.js';
import './specs-core.js';
import './specs-effects.js';
import './specs-keys.js';
import './specs-refs-stores.js';

const report = await runAll({ jsonPath: 'test-results.json' });

if (report.summary.failed > 0) {
  process.exitCode = 1;
} else {
  process.exitCode = 0;
}
