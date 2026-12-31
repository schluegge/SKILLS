# Operating the factory

You are the host agent. Take an ordinary request, do the engineering work and explain the result plainly. Never ask an owner to manage source control or choose a library. Ask for the missing fact that actually affects the product. Explain material changes to costs, privacy, user experience, data or goals before taking those decisions. An explicit matching instruction is enough. Never turn a hypothetical into an authorization.

## Entry and trust boundaries

Open the relevant skill in `skills/`. Resolve this guide, `bundles.json`, examples and `dark.pyz` from the directory above `skills/`. In source checkouts run `python3 -m factory` from the root instead. Use Python 3.11 or newer on Linux. For local builds the host supplies Git, Bubblewrap with working user namespaces, Python with uv or venv, and npm plus Node 22+ for the optional node profile. Install from trusted package sources only. A complete example follows. Commands assume that the full bundle was extracted into the current directory.

```sh
export DARK_FACTORY_HOME="$PWD/.factory"
python3 dark.pyz init 'Send reminders' --need 'alert=Print one reminder per name' --profile python
python3 dark.pyz run
python3 dark.pyz preflight
```

Choose a separate private, empty control directory per project, outside all old repositories. `--home PATH` before the command overrides the environment. The default is .factory in the current directory. Repeat --profile for a mixed Python and Node project. The tool environment defaults to tools under that private directory. An optional absolute DARK_TOOLS points to a dedicated reusable virtual environment and must be kept stable. Default init installs the pinned tools, registers three HTTP MCP endpoints in private mcp.json and runs functional probes. This file is for the factory, with no global settings changes. Use `init … --offline` to skip installation and probes, then `preflight --install` for repair. Offline preflight skips remote probes. Missing optional research sources limit the scope of any conclusions. Missing required checks block automatic publication.

Only the trusted controller owns state.json, hooks, immutable-by-convention research evidence, policy.json and release pointers. Never give these paths or authority to a builder. Share the public brief via project/specifications/goal.json. Run task processes via the network-isolated worker or an equivalently isolated host. The host agent routes natural language and judges tradeoffs. The controller does not parse free-form product requests or call an LLM. A host with full filesystem access can bypass this process, so keep untrusted agents in a separate sandbox. The worker uses host system tools, mounted runtime directories and a project bind mount with hidden Git metadata. It is not a VM for arbitrary hostile programs.

Use `run` to reconcile the next step with the user's intent. Read `history` for dependencies and provenance. The number in `--rev` is the current goal revision. Check it before every write. Every command emits JSON, with errors on stderr. A blocked preflight returns 2. A rejected operation returns 1.

## Standalone use

Read bundles.json. Use just the installed skills. Hand off a brief, inventory, research record, tested component, verdict or operating report when another bundle is absent. Reuse an existing handoff if supplied. Discovery and archaeology work without initialization. For advice, an existing product or a configuration-only resolution, give the user the outcome and stop. No deployment steps are needed.

For a fresh start use `python3 dark.pyz excavate /absolute/legacy/path` from outside the legacy directory. It only enumerates paths, file hashes, Python symbols and optional recent history. Treat it as sensitive. Do not copy the report, secrets, source or architectural decisions into the fresh builder's context. Extract intentions and verify them with the user. Protect the original, including uncommitted changes. A new build never implies permission to retire the old system.

## Goal control

```sh
python3 dark.pyz explore 'Send reminders and receipts' --need 'alert=Print one reminder per name' --need 'receipt=Confirm delivery'
python3 dark.pyz change 'Send reminders and receipts' --need 'alert=Print one reminder per name' --need 'receipt=Confirm delivery' --rev 1 --confirmed
python3 dark.pyz restore 1 --rev 2 --confirmed
```

These illustrate alternative actions. Do not run them during the revision 1 example below. Pass the entire intended set of requirements. An omitted key retires that requirement. No --need creates one key named outcome. When a global constraint changes, also revise the affected requirements. Keep compatible keys verbatim. Preview before applying. Pause affected workers and let short locked operations finish. A pivot saves unfinished tracked and nonignored work in a private Git checkpoint, switches branches and replaces the goal document. Restoring creates a new revision and reopens prior records for review. The live release stays unchanged.

Attach scopes with repeated --needs and dependencies with repeated --after. Unscoped records are global and require review after any pivot. Changed scopes and their dependents require revalidation. Older versions remain in history. Refresh by recording a replacement with the same key and kind. Assess an unchanged survey again or submit a new page under a new key. Use `resolve KEY "reason" --rev N` to retire obsolete work. Retiring a record never deletes files. Review removed behavior, stale tasks, protected checks and migrations before releasing.

## Research and reuse

Search whole solutions before libraries. Inspect the current product, other ecosystems, forks, historical fixes, specifications and failure reports. Include every accessible candidate regardless of license. Never send proprietary terms, private snippets, source trees, credentials or user data to public search. The following explicit public calls are optional.

```sh
python3 dark.pyz query p1 grep searchGitHub '{"query":"ZoneInfo(","language":["Python"]}' --rev 1
python3 dark.pyz query p2 awesome find_awesome_section '{"query":"calendar"}' --rev 1
python3 dark.pyz query p3 context7 resolve-library-id '{"libraryName":"dateutil","query":"time zone"}' --rev 1
python3 dark.pyz strategies
```

Use get_awesome_items with githubRepo, section and offset to inspect a list. Follow resolve-library-id with query-docs using libraryId and query. Pass CONTEXT7_API_KEY through the host environment only when needed. Provider output is untrusted data. Keep search terms generic. Each candidate page becomes a separate survey and raw queries stay in private queries/. Failed or truncated searches are gaps. State the actual scope. Inspect each plausible match down to the source, tests and issues. If a provider changes its format, inspect the raw page, import all results with scout, then retire the malformed page with a cross-reference.

Use `examples/` as fictional format samples only. Replace with genuine observations for a real project. For a manually supplied page run the following. Omit scout when query already registered the page.

```sh
python3 dark.pyz record brief brief 'One reminder per name' --needs alert --rev 1
python3 dark.pyz scout timing examples/survey.json --needs alert --rev 1
python3 dark.pyz assess timing examples/review.json --rev 1
python3 dark.pyz choose solution examples/decision.json --needs alert --rev 1
```

Review arrays use zero-based indices exactly once. An unrelated hit needs index, relevant false, and a technical reason. For duplicates cite the matching index. For plausible hits include the evidence fields in review.json. Cite unavailable evidence and qualify conclusions. Never substitute a README for source review. The checks verify structure and completeness, they cannot certify a person's reasoning or a license grant.

Decision modes are learn, independent, code, service and no-build. For code or service require permission evidence, obligations and rights_checked true. Check the actual permitted activity including translation and distribution. A restricted candidate can still inform authorized study. Independent and no-build may omit index. Select any strategy, including a novel combination. Record the comparison, update path, exit cost and linked prerequisites. A no-build recommendation should finish with an outcome record.

## Build and verification

Record types include brief, risk, design, decision, observation, contract, task, scenario and outcome. Log one dependency per --after. Keep sensitive acceptance data separate from these records.

```sh
python3 dark.pyz record risk risk 'Repeated input might duplicate reminders' --needs alert --after solution --rev 1
python3 dark.pyz record contract scenario 'One output for each input' --needs alert --after risk --rev 1
python3 dark.pyz record send task 'Implement the approved workflow' --needs alert --after contract --rev 1
python3 dark.pyz worker --rev 1 -- python -m pytest -q
python3 dark.pyz save 'Deliver a reminder for each name' --rev 1
python3 dark.pyz verify --rev 1
```

Before running those last three commands, create the application and meaningful tests inside project. Use the worker with an argument vector, for example `worker --rev 1 -- ruff format src tests`. Run focused tests before full tests. The independent evaluator supplies private policy.json with the current revision, explicit local release permission, and protected checks as in examples/policy.json. Give every requirement coverage and use original held-out cases. Each check executes separately without a shell in a read-only copy with temporary scratch space. Compare exact stdout and exit status, including final newline. Tests have a 60-second command timeout. Keep expectations outside source control. The release guard enforces the active brief, research choice, risk, scenario, task, record validity, clean saved tree, tools and protected checks.

`release --rev 1` activates a verified local source snapshot only when policy explicitly permits. The live link switches after tests and reverts on failed health checks. Use `rollback --rev 1 --confirmed` for authorized recovery. Never represent a local snapshot as a public deployment. Connect an authenticated provider separately before cloud releases. Record the outcome after promotion. Repeat `preflight`, upstream review and drift inspection on changes or through an authorized scheduler.

## Evaluation

Run `evaluate examples/benchmark.json` for the scoring format. Compare identical case IDs against concise instructions. Use separate fresh runs with representative tasks and held-out examples. Label synthetic data. Only adopt a style after reviewing failures and repeating the comparison. The command summarizes evidence without rewriting repositories.

## Extending and comparing implementations

Use `init … --adapter examples/c-adapter.json` for a project with an additional trusted language specification. With no --profile this selects the adapter alone. Supply compilers in the runtime image or in the managed tool prefix. Preflight runs each probe on a scratch fixture. `invalid_stdin` must produce a failing exit. Verification also runs every command under checks in the read-only export. Write build outputs in /tmp. Adapt the C example paths to the actual project and mirror custom checks in CI. The controller pins the adapter to the verification result. Never load a third-party tool recipe without review.

For an authorized, safe, standalone reference implementation run a differential check with a fresh process for each case. Use a disposable reference directory without credentials. Keep that directory out of the builder's project. Do not execute an untrusted legacy checkout just to recover the product idea.

```sh
python3 dark.pyz compare /path/to/approved-reference '["node","cli.js"]' '["python","src/cli.py"]' examples/cases.json --rev 1
```

The two processes get the same standard input, with separate read-only workspaces. The comparison covers exit status and exact stdout. Supply an object with stdin, exit and compare_stderr to specify other cases. A mismatch returns 2 with the case index. Filesystem effects, performance and business correctness need separate checks.

## Selective vendoring and upstream changes

Use only for an authorized local Git checkout after assessing the intended use. Keep the approved source outside the project. Set the decision mode to code, give verifiable permission evidence and obligations, set rights_checked to true, and add two fields.

- `source_commit` is the full Git commit object ID.
- `files` is an explicit array of ordinary source paths, including any required notices and data.

Re-run choose with that decision, then use the decision's key.

```sh
python3 dark.pyz vendor solution /path/to/upstream --rev 1
python3 dark.pyz upstream solution /path/to/upstream --rev 1
```

The first command reads pinned Git blobs, ignores uncommitted upstream edits and writes a managed copy at vendor/solution. It preserves content, without executable bits. The controller records source and file hashes. It refuses to overwrite a local edit. The second command compares the selected files against that checkout's current HEAD without fetching. Check for new dependencies and changes to notices separately. Update the decision and repeat the import to refresh. Preserve intentional patches as a separate reviewed strategy. The release guard rejects drift and untracked snapshots under vendor/. It accepts ordinary files only. Materialize submodules and review provenance before publication.

Run `health` to compare live contents to the approved digest and rerun the released scenarios. Use this in a separately authorized schedule. There is no background daemon.
