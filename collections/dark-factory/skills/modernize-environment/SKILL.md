---
name: modernize-environment
description: Use when a new release or substitute could improve a working toolchain.
---

# Modernize environment

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Preserve the known working environment and identify the rollback path. Stage reviewed, pinned installation files in a private environment. Never install instructions from a search result.
2. Compare representative work in both prefixes. Include malformed input, diagnostics, recovery and an independent holdout. Record the paired benchmark with the staged identifiers. Investigate any regression.
3. Promote a reversible improvement only inside existing authority. Require full project verification. Restore the prior environment on failure. Keep the approved locks and CI versions aligned through a checked change.

## Result

Report what changed, the measured benefit, unsupported targets and how to recover.
