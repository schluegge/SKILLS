---
name: verify-equivalence
description: Use when two implementations should agree across runtimes, versions or data formats.
---

# Verify Equivalence

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Keep the protected expectations and release permissions outside the builder's workspace.

1. Replay identical original inputs on both versions. Include malformed values, edge lengths, cancellation, rounding, encoding, nullability and platform behavior.
2. Compare outputs, errors, ordering and durable side effects. Normalize only differences explicitly allowed by the contract.
3. For an evolving source or extensions, test parity after change. Apply changes after the initial build and replay without manual repair. Include recovery.
4. Shrink any counterexample and classify it as a target defect, reference defect, environment issue or approved deviation.

## Result

Return compared revisions and reproducible discrepancies. Hold release for unexplained differences that affect an active requirement.
