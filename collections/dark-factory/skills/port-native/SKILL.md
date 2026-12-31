---
name: port-native
description: Use when a strong reference lives in a foreign stack and native execution is preferred.
---

# Port Native

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Verify the intended translation is permitted. Establish the behavior contract first, with independent cases for defects the reference may contain.
2. Prefer a supported generator or translator where it preserves intent. Otherwise port in small idiomatic units. Account for memory ownership, concurrency, error semantics, text, numbers and time.
3. Run shared fixtures and differential tests. Reject unexplained mismatches. Pin the reference and document the next upstream sync.

## Result

Deliver the port, provenance, intentional deviations, performance evidence and an update procedure. Keep the foreign runtime out of production when unnecessary.
