---
name: explain-existing-system
description: Use when a change depends on understanding an old subsystem, convention or workaround.
---

# Explain existing system

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Inspect authorized sources without running the old checkout. Trace an observable input through entry points, transformations, stored data, side effects and failure paths. Cite symbols and tested examples.
2. Distinguish current behavior from stated intent. Seek the original constraint behind each workaround. Verify whether an updated dependency removes it.
3. For a fresh build hand off only an implementation-independent contract. Keep source material and historical assumptions in private evidence. Compare with a separately derived design before selecting an approach.

## Result

Return a short explanation, confidence level and unresolved behavior that could change the decision.
