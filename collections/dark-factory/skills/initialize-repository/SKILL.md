---
name: initialize-repository
description: Use when a new build needs a reproducible repository that a fresh agent can navigate.
---

# Initialize Repository

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Initialize the workspace once with the approved brief. Read specifications/goal.json and specifications/context.json. Trace one requirement to a test and an owning module.
2. Leave the managed root AGENTS.md as a short navigation guide. Check nested instructions when scope changes. Put stable decisions where they apply and generate dependency views from manifests. Do not copy the legacy tree into the new project.
3. Smoke-test a clean checkout, hook installation and the documented test command. Keep private control data outside the checkout.

## Result

Deliver the repository path, current revision and reproducible first check. A fresh worker must be able to locate the active requirement without chat history.
