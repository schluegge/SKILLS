---
name: build-gap
description: Use when a concrete unmet requirement remains after research and composition.
---

# Build Gap

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Write the smallest failing test for the missing behavior. Verify it fails for the expected reason. Use generators or existing tools for mechanical work.
2. Implement only enough to satisfy the requirement in the local style. Run the focused check, then simplify and run all affected suites.
3. Record the task dependency, save through the controller and pass the candidate to independent verification. Never edit protected expectations.

## Result

Return the change, earlier failing example, final test evidence and residual limitations. Stop when the goal revision changes.
