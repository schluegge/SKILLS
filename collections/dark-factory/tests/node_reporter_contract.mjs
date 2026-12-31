import assert from 'node:assert/strict';
import test from 'node:test';
import report from '../factory/assets/require-node-tests.mjs';

const summary = counts => ({type: 'test:summary', data: {file: 'synthetic.test.mjs', counts}});
const pass = summary({passed: 1});
const total = summary({passed: Number.MAX_SAFE_INTEGER});
const aggregate = {type: 'test:summary', data: {counts: {passed: 1}}};
const cases = [
  ['registered pass', [pass], 0],
  ['zero registered passes', [summary({passed: 0})], 1],
  ['aggregate pseudo-pass', [aggregate], 1],
  ['missing passed count', [summary({})], 1],
  ['negative count', [summary({passed: -1})], 1],
  ['string count', [summary({passed: '0'})], 1],
  ['null count', [summary({passed: null})], 1],
  ['fractional count', [summary({passed: 1.5})], 1],
  ['NaN count', [summary({passed: NaN})], 1],
  ['infinite count', [summary({passed: Infinity})], 1],
  ['out-of-range count', [summary({passed: Number.MAX_SAFE_INTEGER + 1})], 1],
  ['valid maximum count', [total], 0],
  ['sum overflow', [total, pass], 1],
  ['missing summary data', [{type: 'test:summary'}], 1],
  ['missing counts object', [summary(undefined)], 1],
  ['malformed followed by valid', [summary({}), pass], 1],
  ['valid followed by malformed', [pass, summary({passed: -1})], 1],
  ['invalid file', [pass, {type: 'test:summary', data: {file: null, counts: {passed: 1}}}], 1],
  ['empty file', [pass, {type: 'test:summary', data: {file: '', counts: {passed: 1}}}], 1],
  ['malformed global summary', [pass, {type: 'test:summary', data: {counts: {}}}], 1],
  ['valid complete event stream', [{type: 'test:enqueue'}, pass, aggregate], 0],
];

for (const [label, events, expected] of cases) {
  test(label, async () => {
    const saved = process.exitCode;
    process.exitCode = 0;
    try {
      let diagnostic = '';
      for await (const chunk of report(events)) diagnostic += chunk;
      assert.equal(process.exitCode, expected);
      assert.equal(Boolean(diagnostic), expected !== 0);
    } finally {
      process.exitCode = saved;
    }
  });
}
