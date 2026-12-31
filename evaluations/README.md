# Evaluate behavior independently

Run each public scenario in fresh contexts with the previous and candidate versions. Use the same model, tools, time budget and fixtures. Withhold the rubric and expected outputs from the agent. Record observed actions, sources, unnecessary steps and cost. Include unrelated holdouts selected independently of the author. Never treat a structural pass as evidence of improved judgment.

Keep raw evidence outside the checkout. For each scenario ID provide before and after objects with a boolean passed and a nonempty evidence string summarizing observations. Run `python3 automation/manage.py score /absolute/path/to/results.json`. Missing cases or regressions fail. Compare total passes and cost before accepting an improvement claim. Failed or untested cases must be disclosed. Review changes to rubrics separately from the candidate skill.

## Development workbench

Goal: complete a user's requested outcome with existing capabilities and the least code the maintainer must own, without losing correctness, security, explicit constraints or recovery. A verified stock tool or configuration can be the complete deliverable. A skill earns its place through observed benefit, not size or number of instructions.

Use the existing host commands in [MAINTAINING.md](../MAINTAINING.md). Keep the pinned Python and Node tooling. Where the home directory is read-only, set `UV_CACHE_DIR`, `PIP_CACHE_DIR`, `XDG_CACHE_HOME` and `npm_config_cache` to writable, isolated cache directories before setup. A denied isolation probe is a blocked gate; do not remove isolation to make setup pass. A structural check, a test of the comparator, and an executed agent evaluation are separate evidence classes.

### Source routing and tool selection

| Question | Preferred source or tool |
| --- | --- |
| Is the outcome already available? | Installed inventory, native settings, version-matched help; upstream shipped skill/API/schema; whole-product search before package search. |
| What alternatives exist? | Capability and failure-mode queries, current registries and [curated lists](https://github.com/toolleeo/awesome-cli-apps-in-a-csv); [HF Discover](https://github.com/huggingface/hf-discover) is an optional semantic-discovery candidate. |
| Does the dependency actually fit? | Native lockfile/metadata (for Rust, [Cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html)), exact release documentation, issues and upstream tests; Context7 is a retrieval aid, not source authority. |
| How does real code use it? | Grep.app for literal public code patterns, AST-grep for local structural searches; do not send private source to public search. |
| Is an adapter needed? | Probe the supplier's own interface first. E.g. [Miller](https://miller.readthedocs.io/en/6.21.0/agent-skill/) ships its own skill. Consider language bindings, generated clients, configuration and composition before maintaining a wrapper. |
| Is the skill legible and portable? | Existing catalogue checks and [Agent Skills specification](https://agentskills.io/specification); reference validator and [Lychee](https://lychee.cli.rs/guides/cli/) are optional only if a relevant failure demonstrates benefit. Test the complete bundle cold in an empty directory without the surrounding checkout or preinstalled copies; preserve its internal layout. |
| Does instruction change help? | Existing paired scenarios, native matched agent sessions, independently checked output and action evidence; [Agent Skills evaluation guidance](https://agentskills.io/skill-creation/evaluating-skills) and [SkillsBench](https://arxiv.org/abs/2602.12670v4) provide comparison methods. |
| Can candidate editing be automated? | [SkillOpt source](https://github.com/microsoft/SkillOpt/tree/db2f42741334c0c045e46323be31c9e877d72722) has a file-based handoff backend; its upstream mock and handoff tests can run without model keys. It does not replace live behavioral evaluation. No new optimizer or automated publication until measured need. |

For generated project assets, compare [template upgrade methods](template-upgrades.md) before introducing a new template manager. To exercise an optional native toolchain without promoting it to a built-in profile, use the [C17 adapter binding example](c17-ctest/README.md). For reusable workflow and package components, see the [upstream workflow comparison](upstream-workflows.md).

### Checkpoint plan (dependency order)

1. Restore the exact baseline with repository-local tools and verify setup, static checks and native test execution. Record tool versions and distinct blocked gates outside the checkout. Do not repair the environment by loosening permissions.
2. A trusted evaluator independent of the candidate author freezes task prompts, visible inputs, matching tool inventories and hidden checks. Keep sealed checks and the verifier outside trial worker access; visible requirements remain in the prompt. Start with one-off structured data conversion, the same operation constrained to a standalone in-process library, and a one-word documentation change. Do not prescribe an implementation in the prompt. Verify a feasible stock baseline before expecting no custom code.
3. Run matching fresh contexts with ordinary configured guidance versus explicit activation of the current collection. Keep standing policies in both arms. Record actual skill reads and separate natural routing from forced activation. Do not call this a bare-model comparison. If a pair cannot run under equivalent conditions, label it unexercised.
4. Check artifacts independently: exact output including edge cases, no subprocess for in-process tasks, no unrelated file changes, no unnecessary provisioning. Bind separate outcome, reuse and scope verdicts to exact baseline/candidate versions, artifacts and run identities; compare avoidable owned code, tools and steps, not worker self-report. Missing evidence cannot pass. A tiny pilot cannot prove generalized lift.
5. Amend only the failure-producing instructions. Verify candidate against previous revision and the ordinary baseline, including independent unrelated holdouts; accept only real improvement or lower avoidable work without a required regression. Preserve the last verified revision. Retire redundant instructions after repeated matched evidence.
6. Use the existing packaging and release mechanisms. Never publish raw workspace traces, private tasks, credentials or sealed checks. Do not create a release tag during development. Exact candidate approval and trusted independent checks precede promotion.

The `score` command is a non-regression comparator for submitted verdicts: an all-false pair satisfies its no-regression condition. It is not a live execution or promotion certificate. Keep all raw receipts and verifier criteria outside the public checkout. Review a sanitized summary before attaching it to a branch or release.
