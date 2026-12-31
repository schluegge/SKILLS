---
name: enforce-architecture
description: Use when a module boundary, dependency rule or invariant repeatedly breaks.
---

# Enforce Architecture

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Express the precise prohibited dependency or behavior, including generated code and test exceptions. Find a native architecture checker or use syntax-aware matching.
2. Make a legal and an illegal fixture. Ensure only the illegal case fails, then add a diagnostic with the module and allowed alternative.
3. Run against existing dependencies and address genuine violations before enabling enforcement.

## Result

Return an executable check, its test fixtures and the reason the boundary exists. Recheck direction after goal changes.
