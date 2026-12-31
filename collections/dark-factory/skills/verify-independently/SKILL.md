---
name: verify-independently
description: Use when a saved candidate must demonstrate readiness for the current goal.
---

# Verify Independently

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Keep the protected expectations and release permissions outside the builder's workspace.

1. Read the approved revision and coverage before inspecting the candidate. Confirm independence of expectations, risk evidence, complete research and the scoped choice.
2. For continuing compatibility, test parity after change. Check that the named protected test actually changes state after startup and catches a stale result.
3. Run verify from the controller. Check the commit, policy fingerprint, release digest and scenario results. Treat timeouts, missing commands and stale work as incomplete verification.
4. Explain failures with the smallest observable reproduction without disclosing protected answers to the builder. Require a new verdict after changes.

## Result

Report the exact revision and artifact that passed or the actual blocker. A successful test suite alone does not grant release permission.
