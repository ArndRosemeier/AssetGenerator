// The node test reporter for `npm test`: the usual spec output, and Arnd's rule (2026-12-11):
// a fast test finishes in 100 ms or less. A test over it fails the run: make it lighter or give
// it the SLOW option (skipped unless AG_SLOW=1, the slow suite). AG_SLOW=1 runs have no limit.
// npm test runs one file at a time (--test-concurrency=1), so a test's time is its own: files in
// parallel made CI's times swing by 2x.
import { Readable } from 'node:stream';
import { spec } from 'node:test/reporters';

const LIMIT_MS = 100;

export default async function* fastReporter(source) {
  const over = [];
  const times = [];
  const passOn = async function* () {
    for await (const event of source) {
      if (event.type === 'test:pass' && !event.data.skip && event.data.details?.type !== 'suite') {
        const ms = event.data.details?.duration_ms ?? 0;
        times.push([ms, event.data.name]);
        if (ms > LIMIT_MS) over.push([ms, event.data.name, event.data.file]);
      }
      yield event;
    }
  };
  for await (const chunk of Readable.from(passOn(), { objectMode: true }).pipe(new spec())) yield chunk;
  if (process.env.AG_SLOW === '1') return;
  times.sort((a, b) => b[0] - a[0]);
  for (const [ms, name] of times.slice(0, 3)) yield `slowest: ${name}: ${Math.round(ms)} ms\n`;
  over.sort((a, b) => b[0] - a[0]);
  for (const [ms, name, file] of over) {
    yield `over 100 ms: ${name} (${file}): ${Math.round(ms)} ms. Make it lighter or give it the SLOW option.\n`;
  }
  if (over.length) process.exitCode = 1;
}
