---
name: test-change-parity
description: Use when behavior, appearance or data must stay equivalent after upstream, configuration or extension changes.
---

# Test parity after change

Read [the operating guide](../../GUIDE.md). Work with the independent evaluator. Define what “the same” means for each supported version, device and change mechanism.

1. Pin an authorized reference and a candidate. Record the initial state, actions and expected results. Include errors, focus, keyboard interaction, accessibility, timing and persistence where relevant. For appearance, capture comparable layouts and screenshots with explicit tolerances.
2. Run an initial comparison. After building, add an unseen extension or change a rule, theme, input schema or upstream version. Exercise the normal update mechanism without hand-editing the candidate. Repeat after changing, disabling and removing the extension. Include restart, failed update and recovery.
3. Compare visible results, semantics, events and side effects at each step. A screenshot cannot prove interaction. A matching state tree cannot prove appearance. Test unsupported features and show the actual fallback. Shrink the first discrepancy into a repeatable case.
4. Automate the comparison on supported upstream changes. For managed delivery, name a protected `change_check` in the decision and connect it to the private policy. Require it to exercise the update after installation. Keep fixtures and expected results separate from the builder. Stop promotion on a required mismatch. Preserve the last working version.

## Result

List tested combinations, mismatches, approved tolerances, unsupported cases and unknowns. Distinguish automatic propagation, regeneration, manual repair and unsupported changes. Report exact parity only within the tested contract. Reopen the approach when an essential case fails.
