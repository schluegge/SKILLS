# Dark Factory

90 agent skills in seven independent bundles. Start with a problem, recover ideas from an old repository, scout alternatives, change direction, or deliver a tested local build. The host agent does the reasoning. A Python controller handles operations that must be reproducible.

## Version 3 preview

One coordinator routes 25 capabilities across pinned pstack, Cursor Team Kit, Superpowers, How and Brainmaxxing workflows. The factory keeps control of the goal, grants and verification. Use the complete archive for new projects. The seven smaller profiles remain available. A separate local runner schedules explicitly authorized work. This alpha has no live host certification.

Ask your agent to extract the complete archive and run `python3 dark.pyz setup ROOT --host codex` in it, choosing a dedicated workspace for ROOT. Cursor uses `--host cursor` and Claude Code uses `--host claude`. Open that workspace and use dark-factory. Setup downloads pinned reference material. Reuse an existing cache offline or run local fallback workflows with limited coverage. The [operating guide](GUIDE.md) covers upgrades, trust boundaries, cancellation and recovery.

## Start with an agent

Extract the complete archive into an empty working directory and open it with your coding agent. Give it a request like this.

> Read AGENTS.md and use run-factory. I built a booking app, but my customers already schedule appointments elsewhere. Find out if I only need reminders. Preserve the old project and show me what would change before you build.

For direct archive use, keep the directory layout intact. Avoid placing the entire archive in a host skill discovery path. For a single bundle use its own empty directory. Each includes the shared entry points, operating guide, example formats and controller. There is no dependency on another skills package or model provider.

| Bundle | Can finish independently with |
|---|---|
| Harness | A tested, private toolchain and a new repository |
| Discovery | A validated brief, a change preview or a no-build recommendation |
| Archaeology | An inventory and an implementation-independent brief |
| Intelligence | A survey, reuse decision and exit strategy |
| Engineering | An integration, native port or narrowly scoped change |
| Assurance | Risks, independent scenarios and evidence |
| Operations | A verified local snapshot, recovery or drift report |

The [operating guide](GUIDE.md) contains the inputs and commands. Each bundle includes [init-factory](skills/init-factory/SKILL.md), [preflight](skills/preflight/SKILL.md), [run-factory](skills/run-factory/SKILL.md), [reconcile-guidance](skills/reconcile-guidance/SKILL.md), [challenge-incumbents](skills/challenge-incumbents/SKILL.md) and [maintain-decisions](skills/maintain-decisions/SKILL.md). The [manifest](bundles.json) lists every installed skill.

## When the first idea changes

The agent separates your goal from the tool you suggest. It checks the current product, looks for a ready-made solution and searches separately for ways to automate work that would repeat later. If an update must carry through, it tests a change made after the initial build. It explains what it tested and what remains uncertain.

You can say “I only need reminders now” or “Does my calendar already do that?” The first can change the goal. The second prompts an investigation. The agent remembers earlier commitments, revisits challenged decisions and explains what changed in chat. It maintains project instructions and preserves conflicting edits for review. You do not have to read or edit the repository.

## Version 2 capabilities

The host compares four routes before committing to a significant design. It checks release metadata, tests alternatives in disposable environments and can restore the working toolchain. It maintains project goals, design principles and evidence standards from the decision ledger.

High-risk delivery requires configured isolated builder and reviewer adapters and a protected behavior map. The controller runs local command adapters without network access. The integration queue verifies up to three exact changes in Linux clones. Additional targets require independent receipts. Winning skill experiments produce private patches for normal review. None of these commands grants remote repository permissions.

For an existing home, run the controller, review drift and sync managed guidance. Reassess the flagged legacy choices and verify again before delivery. Back up the private home before changing versions.

### Why the Node profile changed

The same small TypeScript project passed strict compilation, rejection of a bad assignment, definition lookup, references and rename on three toolchains. Median elapsed time across three local runs of each complete probe was 4.20 seconds for TypeScript 5.9.3 with typescript-language-server 5.1.3, 5.13 seconds for 6.0.3 with server 6.1.0, and 0.68 seconds for 7.1.2 with its built-in server. Run `python3 scripts/probe_typescript.py` followed by one or more installed Node profile directories to repeat the comparison.

New profiles use the built-in server. This fixture establishes basic editor support only. Repeat project checks and any plugin-specific workflows before migrating. Retain the previous profile for rollback.

## Scope of the automation

- The seven bundles are agent instructions. The controller supports goal checkpoints, scoped records, approvals, research pages, comparison, selective vendoring, Git hooks, verification and local release. It does not host a model.
- Local software delivery requires Linux, Python 3.11+, Git and Bubblewrap with working user namespaces. The toolchain was tested with Python 3.12 and Node 24. The preflight installer uses uv or venv with pip, plus npm for Node. By default tools live in a project-specific environment. Optional system utilities include ripgrep and jq. The included profiles cover Python and Node with TypeScript tooling. Additional trusted toolchains use the adapter format.
- Default setup probes public examples on grep.app, Context7 and Context Awesome. Offline initialization is available. The host agent supplies public search terms and assesses relevance. The controller can check evidence structure and completeness. Source truth and permission assessments require independent judgment.
- A release is a local copy of the exact verified regular files with an atomic live pointer. No hosting provider, scheduler, public Git remote or credentials are provisioned. The host provides any production-specific deployment and monitoring integration.
- Keep the trusted controller separate from the builder. Do not give the builder shell access to the controller's account. Use a separate machine or stronger isolation for hostile software. Neither Git hooks nor filesystem conventions alone provide access control.
- Concise English is the default for agent guidance. Style scoring accepts real paired observations. The included numbers are illustrative. No compressed profile is assumed superior.

## Maintainers working from the source archive

Run the following from the source root. The first command builds the standalone Python zip application and the eight skill archives plus the separate runner. The second command sets up the matching test toolchain in the ignored .tools directory and creates a disposable example project. Use a fresh path for a new initialization.

```sh
python3 scripts/package.py
DARK_TOOLS="$PWD/.tools" python3 -m factory --home .smoke/setup init "Exercise the harness" --profile python --profile node
python3 -m unittest discover -s tests -v
.tools/bin/ruff check factory tests scripts
.tools/bin/ruff format --check factory tests scripts
.tools/bin/basedpyright --level error
python3 scripts/smoke.py
```

The smoke rehearsal uses a temporary local workspace and fictional research fixtures. The first Python program matches a JavaScript reference on four initial cases. A protected test rejects it when a reminder moves. The rehearsal fixes that failure, checks two local releases, rolls back and attempts a stale release. It never publishes externally.

To recheck an existing setup use `DARK_TOOLS="$PWD/.tools" python3 -m factory --home .smoke/setup preflight --install`. For an existing working tree, run `python3 -m factory --help` for controller commands. Never commit generated environments, research results, credentials or control directories.

## Qualification from source

Build the archives first. Run `python3 scripts/qualify_hosts.py --cache DIR` with a populated setup cache. It checks all routes and repeated installation in disposable roots, reports host versions when available and queries native Codex discovery. Run the synthetic browser exercise with `python3 scripts/probe_ui.py` on a host with Playwright and Chromium. Run `python3 scripts/qualify_runner.py` for the packaged local runner. Supply `--adapters FILE` for other candidates only after vetting the absolute executable arrays in that JSON mapping. These trusted programs receive the runner command line, isolated test homes and synthetic jobs. The harness requires compatible private queue storage for the crash injection case.

Noodle, Agent Orchestrator, Symphony, Temporal and GitHub Agentic Workflows remain candidates. Compare recovery, correct results, resource use, permissions and integration costs on the same workloads before adoption. A missing bridge leaves the candidate unqualified. The preview does not provision external infrastructure.

For each host, require independent live runs covering restart, changed goal, missing provider, repeated feedback, protected verification and revocation. Record the actual versions, prompts, outcomes and redacted receipts privately. Keep preview versions until all three hosts pass and an independent reviewer checks the evidence. Preview tags run checks and packaging only.
