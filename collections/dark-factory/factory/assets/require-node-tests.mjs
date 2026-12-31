// Scaffold smoke gate, not a feature-acceptance oracle. Node's aggregate can
// include the successful exit of an empty file. Count only file-local results.
export default async function* requireNodeTests(events) {
  let passed = 0;
  let invalid = false;
  for await (const { type, data } of events) {
    if (type !== 'test:summary') continue;
    const count = data?.counts?.passed;
    if (!Number.isSafeInteger(count) || count < 0) {
      invalid = true;
      continue;
    }
    const file = data.file;
    if (file === undefined) continue; // Global summary: not evidence of a registered case.
    if (typeof file !== 'string' || file.length === 0 || !Number.isSafeInteger(passed + count)) {
      invalid = true;
      continue;
    }
    passed += count;
  }
  if (invalid) {
    process.exitCode = 1;
    yield 'Invalid Node test summary: cannot establish registered passing tests.\n';
  } else if (passed === 0) {
    process.exitCode = 1;
    yield 'No registered node:test case passed. Empty, skipped, and TODO cases do not count.\n';
  }
}
