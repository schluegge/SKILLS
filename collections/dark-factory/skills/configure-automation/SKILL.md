---
name: configure-automation
description: Use when repeated review comments or hand-run commands can be enforced mechanically.
---

# Configure Automation

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Classify the operation by trigger, maximum acceptable delay and failure impact. Prefer the stack's standard tool and bind the same operation to CI.
2. Use pre-commit for quick content checks, post-commit for records and pre-push for wider checks. Protected release verification must rerun important checks independently.
3. Inject a violation in a disposable copy. Confirm the gate fails, remove the violation and confirm recovery.

## Result

Document one command and its blocking condition. Eliminate manual formatting and maintenance steps the harness can perform.
