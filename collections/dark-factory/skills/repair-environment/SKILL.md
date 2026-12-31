---
name: repair-environment
description: Use when a previously working tool, MCP service, hook or runtime stops working.
---

# Repair Environment

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Work in a factory-owned location. Preserve other projects and user configuration.

1. Compare the last good probe with the failed command. Isolate version, path, authentication, rate limiting, network and input failures.
2. Reproduce outside the user's project. Restore from the lock in an isolated prefix or switch to an equivalent tool with demonstrated coverage.
3. Rerun the exact failed probe and one downstream operation. Never solve a failure by weakening the gate.

## Result

Record cause, repair and remaining limitation. Leave unrelated user installations and credentials untouched.
