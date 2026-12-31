---
name: design-scenarios
description: Use when an outcome needs independent executable acceptance criteria.
---

# Design Scenarios

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Keep the protected expectations and release permissions outside the builder's workspace.

1. Use the approved brief and failure analysis to define externally observable cases. Include normal behavior, a boundary and a plausible failure. Use synthetic data.
2. In the trusted controller write revision-specific checks in policy.json. Cover every requirement. Record only the public scenario descriptions in the project workflow.
3. Prove a known-bad candidate fails. Never let a builder change the protected expected result, policy or verdict.

## Result

Provide the coverage map, private evaluation policy and a scoped scenario record. Use exact output where deterministic and a separately trusted verifier for richer criteria.
