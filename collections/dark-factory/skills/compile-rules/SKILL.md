---
name: compile-rules
description: Use when instructions repeat an observable invariant or a review keeps catching the same mistake.
---

# Compile rules

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Classify each instruction as decision, invariant, check, procedure or explanation. Keep intent, authority and subjective tradeoffs concise. Link each executable rule to a protected check.
2. Prefer existing types, linters, formatters, dependency analysis or syntax rules. For uncertain behavior compare property tests, mutation tools, fault simulation or formal models appropriate to the language and risk.
3. Use rules to validate mappings. Plant representative violations in disposable exports. Preserve explanatory text until the replacement detects each violation and accepts the corrected version.

## Result

Report protected checks, genuinely manual judgments, missed defects and the reason each retained instruction matters.
