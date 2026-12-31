---
name: benchmark-alternatives
description: Use when selecting between tools, implementation routes or competing candidates.
---

# Benchmark alternatives

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Fix the desired outcome, input corpus, resource limits and decision criteria before running candidates. Include a realistic change after initial delivery, a bad input and a held-out task.
2. Repeat under equivalent conditions. Separate cold and warm runs. Measure correctness first, then time, resource use, ongoing work and migration cost. Record uncertainty rather than inferring a winner from a noisy run.
3. Use benchmark for paired evidence. Reject a faster solution that drops required behavior. Challenge the apparent winner with a disconfirming case.

## Result

Preserve reproducible observations, any missing evidence, the advantage over the baseline and a tested recovery path.
