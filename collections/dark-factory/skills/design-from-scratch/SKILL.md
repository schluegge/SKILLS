---
name: design-from-scratch
description: Use when an existing implementation could bias a significant design decision.
---

# Design from scratch

Read [the operating guide](../../GUIDE.md) for controller commands, authority and handoff boundaries.

1. Give a fresh context only the desired result, approved boundaries and acceptance examples. Remove tool names unless explicitly required. Without another context, write the proposal before reading code.
2. Describe the smallest working solution including how the next upstream change propagates. Search complete products, defaults and other ecosystems. Identify what need never be built.
3. Afterward inspect the incumbent. Capture its strongest advantage and the real data, migration and compatibility costs. Compare both against an unseen change.

## Result

Pass an independent proposal, comparison evidence and a reversible test to the owner of the design decision.
