---
name: verify-capabilities
description: Use when a tool appears installed but its actual behavior or coverage is uncertain.
---

# Verify Capabilities

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Probe a representative workspace, language and input. For language servers initialize the protocol and exercise a supported reference lookup. For search use a known positive pattern and a near miss.
2. Prove failure detection by supplying malformed input to the checker. A zero exit on both samples warrants inspection.
3. Compare with the behavior needed by the project. Reject substitutes that only produce a similar report.

## Result

Capture the sample, verdict, tool version and affected guarantees in the readiness assessment.
