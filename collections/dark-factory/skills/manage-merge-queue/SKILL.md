---
name: manage-merge-queue
description: Use when verified changes compete to enter the same integration branch.
---

# Manage merge queue

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Check available native merge queues and server protections first. Use a single authorized integration process. Check dependencies and batch at most three compatible changes. Keep builders away from the integration ref.
2. Run queue on full candidate IDs. Verify the exact combined commit on every supported target. When it fails, split the batch and retry remaining work against the newly verified prefix. Treat missing platform results separately from defects.
3. Use the local integration ref only within the configured policy. Confirm remote protection and exact commit checks before claiming a remote merge. Repeat when the target moves. Never silently force a branch.

## Result

Report exact commit IDs, cold and cached timings, rejected changes, platform coverage, integration authority and recovery point.
