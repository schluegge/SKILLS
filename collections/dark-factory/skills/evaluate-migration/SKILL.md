---
name: evaluate-migration
description: Use when considering a major upgrade, language change, replacement or removal.
---

# Evaluate migration

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Recover the required behavior and migration constraints. Estimate ongoing effort for both approaches and include integration costs, support lifetime, compatibility and training. Exclude sunk expenditure.
2. Run the hardest transition using a disposable copy. Compare before and after results, including side effects, restoration and interrupted migration. Identify irreversible boundaries and stop before crossing them without explicit authority.
3. Keep the incumbent when gains are uncertain. Otherwise choose a reversible rollout, lock versions, update verification and specify rollback triggers. Reassess after upstream changes.

## Result

Return an evidence-backed recommendation and explain the material effect on the owner in ordinary language.
