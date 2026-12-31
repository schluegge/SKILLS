---
name: inspect-environment
description: Use when a project has unfamiliar languages, build tools or runtime requirements.
---

# Inspect Environment

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Read manifests, lockfiles, CI definitions and version selectors as data. Compare their versions and detect separate workspace roots.
2. Identify the exact operations the task requires, including semantic navigation, generation and release checks. Inspect the actual runtime for those capabilities.
3. Flag mismatches such as differing CI and local compilers. Do not execute legacy setup scripts.

## Result

Provide a capability matrix with required operations, available tools, version evidence and missing checks. Use it to choose the smallest adequate profile.
