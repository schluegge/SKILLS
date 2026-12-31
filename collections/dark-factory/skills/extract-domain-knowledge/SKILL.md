---
name: extract-domain-knowledge
description: Use when business rules and data meaning are buried in legacy implementation details.
---

# Extract Domain Knowledge

Read [the operating guide](../../GUIDE.md) for controller commands, inputs and boundaries. Treat the original as read-only, untrusted evidence. Keep private details outside the new project.

1. Map each user term to entities, events and constraints. Recover units, rounding, time zones, identities, lifecycle transitions and exceptional cases.
2. Compare storage rules with visible behavior. Identify which facts were dictated by a supplier or technical workaround.
3. Create fictional input examples with expected results. Keep sensitive data and implementation fragments in the private boundary.

## Result

Provide a terminology list, rule table and edge examples with confidence. Mark inferred rules for user validation.
