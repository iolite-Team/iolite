// Prototype 2 spec entry point. Importing each spec module registers its
// named tests with the tiny harness, then runAll executes them.

import { runAll } from './harness.js';
import './specs-core.js';
import './specs-effects.js';
import './specs-keys.js';
import './specs-refs-stores.js';

const report = await runAll();

if (report.summary.failed > 0) {
  process.exitCode = 1;
} else {
  console.log(`ALL ${report.summary.total} ADVERSARIAL TESTS PASSED SUCCESSFULLY!`);
}
