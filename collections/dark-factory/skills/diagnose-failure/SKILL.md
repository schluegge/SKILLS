---
name: diagnose-failure
description: Use when a test, deployed workflow, tool or integration fails unexpectedly.
---

# Diagnose Failure

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Capture a minimal reproduction, expected outcome and exact observed behavior. Trace the first incorrect state across boundaries.
2. Compare against a working revision and test one explanation at a time. Use native debuggers, profiles and traces before guessing.
3. Write a regression that fails before the fix. Correct the cause, rerun the reproduction and verify affected neighbors.

## Result

Report the cause, evidence and regression guard. If unresolved, preserve the reproduction and list eliminated causes.
