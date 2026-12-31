---
name: evaluate-skills
description: Use when a new skill or revision claims to improve agent judgment.
---

# Evaluate Skills

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Act only within the configured policy. Keep a restorable checkpoint and reject stale work.

1. Replay a real failure with a fresh agent without the skill. Save its actions and measurable result. Include misleading evidence, time pressure and a case when the skill should stay inactive.
2. Repeat with the candidate under the same constraints. Score observed outcomes, completeness, unnecessary actions and cost. Inspect false positives and regressions.
3. Retest on unrelated holdout tasks. Prefer a deterministic check whenever it enforces the rule reliably.

## Result

Return the evidence for adopting, revising or retiring the skill. Label untested claims and never automatically weaken a release guard.
