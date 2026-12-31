---
name: track-upstream
description: Use when a pinned library, snapshot, fork or translated implementation has a newer upstream revision.
---

# Track Upstream

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Act only within the configured policy. Keep a restorable checkpoint and reject stale work.

1. Compare the last processed revision with current changes. Review behavior, fixes, notices, deprecations, tests and dependencies. Include fixes already handled by the target runtime.
2. Classify each item as applicable, already covered, irrelevant or unresolved. Keep provenance for every skip.
3. Reopen a recommendation if new built-in support eliminates custom work or invalidates it. Prepare relevant changes in isolation, rerun conformance and post-update parity checks and advance the recorded baseline only after verification. Use an authorized scheduler for recurring runs.

## Result

Return a dated upstream ledger, tested updates, pending items and the next check trigger. Do not silently track an unpinned moving branch.
