---
name: detect-drift
description: Use when the system may differ from its verified behavior, documented design or locked environment.
---

# Detect Drift

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Act only within the configured policy. Keep a restorable checkpoint and reject stale work.

1. Compare active goal, live revision, dependency locks, configuration and observed behavior to the last verified baseline. Use a read-only health probe.
2. Identify unauthorized drift separately from intentional experiments. Check whether documentation, tests or tools have become stale.
3. Reproduce a consequential difference before recommending rollback or repair. Preserve evidence and keep monitoring independent of the builder.

## Result

Return the observed difference, affected requirement, first known date and recommended recovery or revalidation.
