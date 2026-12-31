---
name: pre-mortem
description: Use when the factory is choosing an approach, committing to a build or preparing a consequential release.
---

# Pre Mortem

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Keep the protected expectations and release permissions outside the builder's workspace.

1. Assume the change passed every ordinary test but failed for users. Work backward from a concrete harmful outcome. Examine hidden requirements, reuse, data loss, misuse, cost, recovery and stale goals.
2. Rank scenarios by severity and detectability. Link each serious risk to a failing input, a prevention mechanism, a runtime observation or a stop condition.
3. Record a risk against affected requirements and challenge it using an independent case. Revisit after a material pivot.

## Result

Return a prioritized risk register with observable checks and explicit residual uncertainty. Escalate unresolved irreversible risks.
