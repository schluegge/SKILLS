---
name: design-architecture
description: Use when a validated need requires engineering changes across components.
---

# Design Architecture

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Map each user journey to the smallest components that can deliver it. Inspect the selected reuse decision before inventing a boundary.
2. Define data ownership, invariants, error behavior, input validation, change frequency and rollback. Use the existing language and native conventions where feasible.
3. Test the riskiest dependency or runtime assumption first. Add a structural check only for an invariant that warrants enforcement.

## Result

Record a scoped design with the chosen approach, rejected option, evidence and replacement route. Connect it to the choice and current requirements.
