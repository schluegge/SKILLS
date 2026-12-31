---
name: compose-solutions
description: Use when existing components can satisfy an outcome with limited integration.
---

# Compose Solutions

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Identify the smallest supported interface for each component. Prefer native configuration, generated adapters or supported extension points.
2. Keep conversions, errors, resource limits and retries explicit at boundaries. Attach dependency locks, notices and permission evidence.
3. Test a realistic journey across components including supplier failure and recovery. Remove redundant glue identified by the trial.

## Result

Return the integration, contracts and update paths. Explain the remaining custom behavior in one sentence per boundary.
