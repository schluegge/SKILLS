---
name: plan-execution
description: Use when several dependent changes need coordination or must survive a pivot.
---

# Plan Execution

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work inside the builder workspace. Check the current revision before editing and again before saving.

1. Split the work into independently observable increments. Give each task a requirement key, acceptance scenario, implementation boundary and prerequisite records.
2. Identify shared data and worker conflicts. Sequence irreversible effects after proof and applicable authorization.
3. Record one task per increment using --after and --needs. Recheck the revision before handing it to a worker.

## Result

Return the task order, ownership boundaries, verification commands and recovery checkpoints. Keep unrelated work independently resumable.
