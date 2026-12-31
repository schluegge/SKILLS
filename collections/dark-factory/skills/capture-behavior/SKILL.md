---
name: capture-behavior
description: Use when a library, legacy feature or foreign reference will be replaced or ported.
---

# Capture Behavior

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Pin the permitted reference version and document inputs, output semantics, errors, side effects and nondeterminism.
2. Create original scenarios from approved requirements. Run them on a safe reference with boundary values, malformed data, ordering and platform differences.
3. Classify disagreements with the specification. Do not silently normalize behavior such as embedded CRLF or decimal precision.

## Result

Return a portable conformance suite, expected deviations and provenance. Keep protected examples separate from development fixtures.
