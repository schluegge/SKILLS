---
name: review-quality
description: Use when a change appears functional but could contain redundant, brittle or unnecessary code.
---

# Review Quality

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Keep the protected expectations and release permissions outside the builder's workspace.

1. Trace each new dependency, abstraction and branch to a requirement. Look for an existing tool or smaller design that removes custom code.
2. Use static analysis, dependency graphs, clone detection and type checking where applicable. Check that failing behavior is actually detected by tests.
3. Review diagnostics against user impact. Avoid guessing authorship from style. Demonstrate any proposed simplification with the same behavior tests.

## Result

Provide specific findings with locations, consequences and a way to verify each fix. Preserve successful checks as automated rules.
