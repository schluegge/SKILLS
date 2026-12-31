---
name: test-the-tests
description: Use when a new guard, migration or critical rule needs evidence that its checks actually detect faults.
---

# Test the tests

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Verify a good candidate first. Select representative faults across boundaries, missing behavior, ordering, duplication and error recovery. Use mutate or a suitable language-native mutation tool in isolation.
2. Inject one change per disposable case. Require the intended check to fail for the right reason. Record timeouts and harness failures separately. Never damage a working project to test its defenses.
3. Inspect survivors. Separate equivalent mutations from actual coverage gaps. Add a focused regression and replay both valid and invalid examples. Keep holdout checks independent of builders.

## Result

Return the observed detection matrix and any unproved claims. Begin each new enforcement system with at least five distinct defects.
