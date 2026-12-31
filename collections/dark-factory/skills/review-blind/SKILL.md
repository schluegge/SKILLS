---
name: review-blind
description: Use when competing implementations or a significant change require independent acceptance.
---

# Review blind

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Have the trusted controller assign anonymous labels and separate reviewer contexts. Exclude authors, Git history, other votes and protected answers. Use review with the same acceptance criteria for all candidates.
2. Ask reviewers to explain the preferred result and cite reproducible failures. Replay claims with protected cases. A stylistic preference cannot override a failing acceptance test. Missing evidence and safety violations still block release.
3. Integrate only the winning tree after inspecting its diff. Rerun verification against the identical content. After two failed rounds diagnose or reconsider the design rather than extending debate.

## Result

Report evidence, uncertainty, shared models, the recovery point and any unsupported target. Keep the identity mapping private.
