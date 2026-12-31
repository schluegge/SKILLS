---
name: preflight
description: Use when the environment changes, a project is resumed or a tool-dependent stage is about to begin.
---

# Preflight

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Use plain language. Keep technical decisions inside the factory.

1. Read the project's profiles and the last readiness result. Use preflight to probe each required operation with a fixture. A binary name is insufficient, especially sg on Linux.
2. Repair a missing tool in the managed environment. Exercise any substitute with a passing example and an intentionally bad one. Report the exact gap if it cannot be covered.
3. Separate offline research limitations from local build failures. Do not treat a failed query as an empty search.

## Result

Report ready, degraded or blocked, list the affected stage and give the safe next action. Continue unaffected work.
