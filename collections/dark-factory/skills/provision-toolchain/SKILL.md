---
name: provision-toolchain
description: Use when project checks depend on missing local executables, language servers or research services.
---

# Provision Toolchain

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Use init or preflight --install with the selected profiles. Reuse an existing managed tool directory if its lock and health checks agree.
2. Install additional approved tools into their own prefix with a version and integrity record. For remote services add only the required tools and test with public examples.
3. Recheck on a clean shell without inherited project paths. Never put access keys into manifests or evidence.

## Result

Return the lock versions, successful sample results and limits. Stop only the operations whose required capability remains unavailable.
