---
name: eliminate-complexity
description: Use when a proposed component duplicates behavior or introduces recurring synchronization.
---

# Eliminate complexity

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Trace each layer to a requirement or measurable operational need. Check the current platform, configuration and upstream capabilities for an existing implementation.
2. Prototype removing one layer in isolation. Keep contracts, data semantics, access boundaries and failure handling intact. Test updates, rollback, cold startup and malformed inputs.
3. Compare total upkeep, failure modes, ongoing costs and remaining dependencies. Count work moved into a service or generator. Retain the incumbent if the benefit is uncertain.

## Result

Return a verified reduction, an explicit recovery path and the evidence that no required behavior was lost.
