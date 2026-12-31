# Dark Factory

63 agent skills in seven independent bundles. Start with a problem, recover ideas from an old repository, scout alternatives, change direction, or deliver a tested local build. The host agent does the reasoning. A Python controller handles operations that must be reproducible.

## Start with an agent

Extract the complete archive into an empty working directory and open it with your coding agent. Give it a request like this.

> Read AGENTS.md and use run-factory. I built a booking app, but my customers already schedule appointments elsewhere. Find out if I only need reminders. Preserve the old project and show me what would change before you build.

For a workspace that discovers Agent Skills in `.agents/skills`, extract the archive into a new, empty `.agents` directory and point your agent at its AGENTS.md. Keep the directory layout intact. For a single bundle use its own empty directory. Each includes the shared entry points, operating guide, example formats and controller. There is no dependency on another skills package or model provider.

| Bundle | Can finish independently with |
|---|---|
| Harness | A tested, private toolchain and a new repository |
| Discovery | A validated brief, a change preview or a no-build recommendation |
| Archaeology | An inventory and an implementation-independent brief |
| Intelligence | A survey, reuse decision and exit strategy |
| Engineering | An integration, native port or narrowly scoped change |
| Assurance | Risks, independent scenarios and evidence |
| Operations | A verified local snapshot, recovery or drift report |

The [operating guide](GUIDE.md) contains the inputs and commands. Each bundle includes [init-factory](skills/init-factory/SKILL.md), [preflight](skills/preflight/SKILL.md), [run-factory](skills/run-factory/SKILL.md) and [reconcile-guidance](skills/reconcile-guidance/SKILL.md). The [manifest](bundles.json) lists every installed skill.

## When the first idea changes

The agent separates your goal from the tool you suggest. It checks the current product, looks for a ready-made solution and searches separately for ways to automate work that would repeat later. If an update must carry through, it tests a change made after the initial build. It explains what it tested and what remains uncertain.

You can say “I only need reminders now” or “Does my calendar already do that?” The first can change the goal. The second prompts an investigation. The agent remembers earlier commitments, revisits challenged decisions and explains what changed in chat. It maintains project instructions and preserves conflicting edits for review. You do not have to read or edit the repository.

## Scope of the automation

- The seven bundles are agent instructions. The controller supports goal checkpoints, scoped records, approvals, research pages, comparison, selective vendoring, Git hooks, verification and local release. It does not host a model.
- Local software delivery requires Linux, Python 3.11+, Git and Bubblewrap with working user namespaces. The toolchain was tested with Python 3.12 and Node 24. The preflight installer uses uv or venv with pip, plus npm for Node. By default tools live in a project-specific environment. Optional system utilities include ripgrep and jq. The included profiles cover Python and Node with TypeScript tooling. Additional trusted toolchains use the adapter format.
- Default setup probes public examples on grep.app, Context7 and Context Awesome. Offline initialization is available. The host agent supplies public search terms and assesses relevance. The controller can check evidence structure and completeness. Source truth and permission assessments require independent judgment.
- A release is a local copy of the exact verified regular files with an atomic live pointer. No hosting provider, scheduler, public Git remote or credentials are provisioned. The host provides any production-specific deployment and monitoring integration.
- Keep the trusted controller separate from the builder. Do not give the builder shell access to the controller's account. Use a separate machine or stronger isolation for hostile software. Neither Git hooks nor filesystem conventions alone provide access control.
- Concise English is the default for agent guidance. Style scoring accepts real paired observations. The included numbers are illustrative. No compressed profile is assumed superior.

## Maintainers working from the source archive

Run the following from the source root with the pinned packaging-only Markdown parser installed in the active isolated Python environment. The first command builds the standalone Python zip application and the eight skill archives. Released archives and their controller do not require the parser. The second command sets up the matching test toolchain in the ignored .tools directory and creates a disposable example project. Use a fresh path for a new initialization.

Install the source packaging requirements with `python3 -m pip install --only-binary=:all: --require-hashes -r scripts/package-requirements.txt`, or use a previously verified wheelhouse with `--no-index --find-links`. The top-level catalogue tool environment already includes these versions.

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
