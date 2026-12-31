---
name: release-or-revert
description: Use when a verified candidate is ready for authorized activation or a recent change needs reversal.
---

# Release Or Revert

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Act only within the configured policy. Keep a restorable checkpoint and reject stale work.

1. Check the current revision, candidate identity and explicit target policy. The bundled release command publishes locally only. Require a separate authorized provider for a remote deployment.
2. Activate the identical verified candidate, run independent health checks and observe user outcomes. Stop promotion on a regression and return to the last good version.
3. Use rollback for a confirmed local recovery. Handle incompatible data migrations separately. Never silently undo external actions.

## Result

Return the actual target, live version, checks and recovery point. Explain any unresolved data or availability impact.
