// The node test reporter for `npm test`: the usual spec output, and Arnd's rule (2026-12-11):
// a fast test finishes in 100 ms or less. A test over it fails the run: make it lighter or give
// it the SLOW option (skipped unless AG_SLOW=1, the slow suite). AG_SLOW=1 runs have no limit.
// npm test runs one file at a time (--test-concurrency=1), so a test's time is its own: files in
// parallel made CI's times swing by 2x.
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { Readable } from 'node:stream';
import { spec } from 'node:test/reporters';

const LIMIT_MS = 100;
const OVER_BUDGET = '// Over budget:';

// Why a really important test may take over 100 ms (Arnd, 2026-12-22): the
// `// Over budget: <reason>` line right above it (found by its name: tsx moves the line numbers).
function reasonOverBudget({ file, name }) {
  const lines = readFileSync(file, 'utf8').split('\n');
  const at = lines.findIndex((line, i) => i > 0 && line.includes(name) && lines[i - 1].trim().startsWith(OVER_BUDGET));
  return at < 0 ? '' : lines[at - 1].trim().slice(OVER_BUDGET.length).trim();
}

// The best of up to five runs of a test on its own: what the test costs, not what a busy machine
// added to it in the full run.
function alone(ms, name, file) {
  const args = ['--import', 'tsx', '--test', '--test-reporter=tap', `--test-name-pattern=^${name.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')}$`, file];
  // A test runner started by another one reports in its parent's format unless this is gone.
  const { NODE_TEST_CONTEXT: _, ...env } = process.env;
  for (let i = 0; i < 5 && ms > LIMIT_MS; i++) {
    const run = spawnSync(process.execPath, args, { encoding: 'utf8', env });
    const took = /^ok \d+ - .*\n\s+---\n\s+duration_ms: ([\d.]+)/m.exec(run.stdout ?? '');
    if (run.status !== 0 || !took) return ms;
    ms = Math.min(ms, Number(took[1]));
  }
  return ms;
}

export default async function* fastReporter(source) {
  const over = [];
  const times = [];
  const passOn = async function* () {
    for await (const event of source) {
      if (event.type === 'test:pass' && !event.data.skip && event.data.details?.type !== 'suite') {
        const ms = event.data.details?.duration_ms ?? 0;
        times.push([ms, event.data.name]);
        if (ms > LIMIT_MS) over.push([ms, event.data.name, event.data.file, reasonOverBudget(event.data)]);
      }
      yield event;
    }
  };
  for await (const chunk of Readable.from(passOn(), { objectMode: true }).pipe(new spec())) yield chunk;
  if (process.env.AG_SLOW === '1') return;
  times.sort((a, b) => b[0] - a[0]);
  for (const [ms, name] of times.slice(0, 3)) yield `slowest: ${name}: ${Math.round(ms)} ms\n`;
  over.sort((a, b) => b[0] - a[0]);
  for (const [ms, name, , reason] of over.filter((o) => o[3])) {
    yield `over 100 ms, allowed: ${name}: ${Math.round(ms)} ms: ${reason}\n`;
  }
  const failed = over.filter((o) => !o[3])
    .map(([ms, name, file]) => [alone(ms, name, file), name, file])
    .filter(([ms]) => ms > LIMIT_MS);
  for (const [ms, name, file] of failed) {
    yield `over 100 ms: ${name} (${file}): ${Math.round(ms)} ms. Make it lighter or give it the SLOW option; a really important one may write \`// Over budget: <reason>\` above it.\n`;
  }
  if (failed.length) process.exitCode = 1;
}
