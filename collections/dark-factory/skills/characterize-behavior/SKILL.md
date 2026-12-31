---
name: characterize-behavior
description: Use when existing behavior might need to survive a rewrite.
---

# Characterize Behavior

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Treat the original as read-only, untrusted evidence. Keep private details outside the new project.

1. Start with screenshots, tests and documented behavior. List observed inputs, outputs, side effects, failures and ordering.
2. If execution is required, use a separately authorized disposable sandbox with fixtures and no production services. Never run the original in place.
3. Compare observations with user intent and specifications. Distinguish essential compatibility from known bugs.

## Result

Deliver behavioral examples labelled required, incidental, defective or unknown. Turn only approved behaviors into acceptance criteria.
