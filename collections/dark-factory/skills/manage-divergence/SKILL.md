---
name: manage-divergence
description: Use when a dependency has local patches, a fork or a maintained cross-language port.
---

# Manage Divergence

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Record baseline and target versions, upstream commits considered, local intentional differences and skipped changes. Keep an ordered reproducible patch or translation recipe.
2. Test updates in a disposable copy. Classify conflicts by intent. Never overwrite local policy or requirements to make a sync pass.
3. Run native, differential and protected scenarios. Prepare an independent rollback for changes that affect data or compatibility.

## Result

Deliver the updated divergence record, remaining conflicts and maintenance cost. Reconsider the strategy when replay becomes unreliable.
