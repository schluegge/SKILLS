---
name: synthesize-candidates
description: Use when independent candidates each satisfy different requirements.
---

# Combine complementary evidence

Read the [operating guide](../../GUIDE.md) and resolve the current goal with `run`.

Compare the protected failure lists and reproducible traces after blind review. Discard reviewer preference as proof. Check that the successful behaviors compose, licenses allow reuse and neither approach introduces hidden dependencies. Select complete regular files by relative path from both original candidates. Start from the unchanged base.

Use `synthesize FILE --rev N` once. When edits overlap in one file, use the next isolated builder round with the failing cases instead. Require fresh `review --rev N` across all three anonymous trees. Reject new regressions even when both earlier solutions had different defects.

## Result

Explain the useful behavior contributed by each candidate and the fresh verification. Keep promotion blocked until the exact selected tree passes the ordinary release gates.
