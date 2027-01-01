"""Entrypoint for python -m factory and the standalone dark.pyz."""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
from pathlib import Path

from . import assurance, core, harness, intelligence, memory, operations, team, technology, vendor
from .core import git, head, latest, load, now, require, write


def parser():
    p = argparse.ArgumentParser(
        prog="dark", description="Versioned product goals, research and isolated delivery"
    )
    p.add_argument(
        "--home",
        type=Path,
        default=Path(os.environ.get("DARK_FACTORY_HOME", ".factory")),
        help="private control directory, separate from legacy and builder workspaces",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    def action(verb, info, version=False, confirm=False):
        a = sub.add_parser(verb, help=info)
        if version:
            a.add_argument("--rev", type=int, required=True, help="expected current goal number")
        if confirm:
            a.add_argument(
                "--confirmed", action="store_true", help="user explicitly chose this direction"
            )
        return a

    a = action("runner", "schedule and recover isolated proposals", True)
    a.add_argument(
        "action", choices=["enqueue", "status", "tick", "drain", "cancel", "retry", "pause", "resume"]
    )
    a.add_argument("file", type=Path, nargs="?")
    a.add_argument("--key")
    a.add_argument("--confirmed", action="store_true")
    a = action("setup", "install the single host entry and locked workflows")
    a.add_argument("root", type=Path)
    a.add_argument("--host", choices=["codex", "cursor", "claude"], required=True)
    a.add_argument("--cache", type=Path, default=Path.home() / ".cache/dark-factory")
    a.add_argument("--offline", action="store_true")
    action("capabilities", "list workflow providers, checks and fallbacks")
    action("provider-updates", "compare locked providers with current upstream commits")
    a = action("route", "resolve one owner for a capability")
    a.add_argument("installation", type=Path)
    a.add_argument("capability")
    for cmd in ("init", "change", "explore"):
        a = action(
            cmd,
            {
                "init": "create project",
                "change": "apply complete new brief",
                "explore": "preview complete new brief",
            }[cmd],
            cmd == "change",
            cmd == "change",
        )
        a.add_argument("goal")
        a.add_argument(
            "--need",
            action="append",
            default=[],
            metavar="KEY=OUTCOME",
            help="repeat for every requirement to keep",
        )
        if cmd == "change":
            a.add_argument("--reason", help="why the requested outcome changed")
        if cmd == "init":
            a.add_argument("--adapter", type=Path, help="trusted language probes and build checks")
            a.add_argument("--profile", choices=["python", "node"], action="append")
            a.add_argument(
                "--offline",
                action="store_true",
                help="initialize without downloads or online probes",
            )
    a = action("preflight", "probe local tools and public examples")
    a.add_argument("--install", action="store_true")
    a.add_argument("--offline", action="store_true")
    action("experiment", "run blind paired trials and propose proven improvements", True).add_argument(
        "file"
    )
    action("improve", "record friction and list pending proposals", True).add_argument(
        "reason", nargs="?"
    )
    a = action("queue", "verify one to three integration commits", True)
    a.add_argument("commits", nargs="+")
    a.add_argument("--land", action="store_true")
    action("compete", "run isolated candidate builders", True).add_argument("task")
    action("synthesize", "combine files and request new blind review", True).add_argument(
        "file", type=Path
    )
    action("journeys", "generate and run private behavior checks", True)
    action("review", "evaluate anonymous candidate trees", True)
    for verb in ("feature-map", "rules", "mutate"):
        action(verb, "map behavior, classify rules or run disposable mutations", True).add_argument(
            "file"
        )
    action("inventory", "inspect installed and pinned versions")
    a = action("freshness", "refresh public registry evidence")
    a.add_argument("--offline", action="store_true")
    a.add_argument("--force", action="store_true")
    action("benchmark", "record a paired tool comparison", True).add_argument("file")
    a = action("modernize", "stage, promote or restore isolated tools", True)
    a.add_argument("operation", choices=["stage", "promote", "restore"])
    a.add_argument("--locks", type=Path)
    action("run", "summarize the current outcome and next step")
    action("history", "show revision history")
    for verb in ("reflect", "triage"):
        action(verb, "record one scoped observation", True).add_argument("file", type=Path)
    action("recall", "recover scoped observations", True)
    action("recap", "recover commitments, uncertainties and the reasons for recent changes")
    action("frame", "distinguish the desired outcome from proposed means", True, True).add_argument(
        "file"
    )
    a = action("challenge", "compare the incumbent against a fresh design", True)
    a.add_argument("key")
    a.add_argument("reason")
    a = action("reopen", "revisit a solution when new evidence arrives", True)
    a.add_argument("key")
    a.add_argument("reason")
    action("sync-guidance", "preserve edits and restore the managed project instructions", True)
    a = action("restore", "resume a checkpoint as a new revision", True, True)
    a.add_argument("number", type=int)
    a.add_argument("--reason", help="why this direction is being restored")
    action("excavate", "read a legacy inventory without running the project").add_argument(
        "source", type=Path
    )
    action("evaluate", "compare paired writing style runs").add_argument("file")
    action("strategies", "list open-ended reuse methods")
    for cmd in ("record", "scout", "choose"):
        a = action(
            cmd,
            {
                "record": "save an artifact",
                "scout": "ingest a complete search page",
                "choose": "save a reuse assessment",
            }[cmd],
            True,
        )
        a.add_argument("key")
        if cmd == "record":
            a.add_argument(
                "kind",
                choices=[
                    "brief",
                    "risk",
                    "task",
                    "decision",
                    "scenario",
                    "outcome",
                    "observation",
                    "design",
                    "contract",
                ],
            )
            a.add_argument("summary")
        else:
            a.add_argument("file")
        a.add_argument("--needs", action="append", default=[])
        a.add_argument("--after", action="append", default=[])
    for cmd in ("vendor", "upstream"):
        a = action(
            cmd,
            "import approved files"
            if cmd == "vendor"
            else "inspect changes to selected upstream paths",
            True,
        )
        a.add_argument("key")
        a.add_argument("source", type=Path)
    a = action("assess", "attach technical review to each hit", True)
    a.add_argument("key")
    a.add_argument("file")
    a = action("resolve", "retire an obsolete record with a reason", True)
    a.add_argument("key")
    a.add_argument("reason")
    a = action("query", "send explicit public search terms through MCP and retain the result", True)
    a.add_argument("key")
    a.add_argument("provider", choices=harness.PROVIDERS)
    a.add_argument("tool")
    a.add_argument("arguments")
    a.add_argument("--needs", action="append", default=[])
    a.set_defaults(after=[])
    a = action("worker", "run an isolated project command without controller files", True)
    a.add_argument("command", nargs=argparse.REMAINDER)
    action("save", "create a checked commit", True).add_argument("message")
    action("health", "rerun deployed checks and detect live content drift")
    a = action("compare", "check a permitted reference in a separate read-only sandbox", True)
    a.add_argument("reference", type=Path)
    a.add_argument("original", type=json.loads)
    a.add_argument("candidate", type=json.loads)
    a.add_argument("cases")
    action("verify", "run project and protected checks on the saved tree", True)
    action("release", "activate the verified tree locally", True)
    action("rollback", "recover the previous local release", True, True)
    return p


def dispatch(home, state, args):
    rev = latest(state)
    cmd = args.cmd
    if hasattr(args, "rev"):
        require(args.rev == rev["revision"], "Goal changed. Stop stale work and read the new brief.")
    if cmd == "upstream":
        return vendor.inspect(home, rev, args)
    if cmd == "compare":
        return operations.compare(home, args.reference, args.original, args.candidate, args.cases)
    if cmd == "health":
        return operations.health(home, state)
    if cmd == "history":
        revisions = [{k: v for k, v in r.items() if k != "observations"} for r in state["revisions"]]
        return {
            **state,
            "revisions": revisions,
            "releases": {k: x["proof"] for k, x in state.get("releases", {}).items()},
        }
    from . import insights

    if cmd in ("reflect", "triage"):
        return insights.ingest(home, rev, cmd, load(args.file))
    if cmd == "recall":
        return insights.recall(home, rev)
    if cmd == "recap":
        return memory.recap(state)
    if cmd == "mutate":
        return assurance.mutations(home, rev, load(args.file))
    if cmd == "inventory":
        return technology.inventory(home, state["profiles"])
    if cmd == "freshness":
        return technology.freshness(home, state["profiles"], args.offline, args.force)
    if cmd == "run":
        out = core.summary(state)
        proof = rev.get("verified")
        if proof and proof.get("environment") != technology.fingerprint(home, state["profiles"]):
            out["next"] = "verify-independently"
            out["environment_changed"] = True
        versions = technology.freshness(home, state["profiles"], state.get("offline", True))
        out["version_review"] = [k for k, v in versions.items() if v["current"] is False]
        out["unknown_versions"] = [k for k, v in versions.items() if v["stale"]]
        out["reconsider"] = [
            k
            for k, r in rev["records"].items()
            if r["kind"] == "choice" and r["status"] == "active" and not memory.current(r["payload"])
        ]
        if out["reconsider"]:
            out["next"] = "choose-reuse-strategy"
        policy = load(home / "policy.json")
        out["risk"] = assurance.risk(rev, policy)
        if out["risk"] in ("significant", "high") and out["next"] == "verify-independently":
            evidence = rev.get("team", {})
            if not rev.get("feature-map"):
                out["next"] = "map-user-behavior"
            elif not evidence or ("verdict" in evidence and not evidence["verdict"]["passed"]):
                out["next"] = "compete-implementations"
            elif "verdict" not in evidence:
                out["next"] = "review-blind"
        out["recap"] = memory.recap(state)
        out["observations"] = {k: len(v) for k, v in insights.recall(home, rev).items()}
        out["guidance_drift"] = memory.drift(home, rev)
        if out["guidance_drift"]:
            out["next"] = "reconcile-guidance"
        out["pending_improvements"] = [e["skill"] for e in rev["events"] if "patch" in e]
        out["project"] = str(home / "project")
        readiness = home / "readiness.json"
        out["environment"] = load(readiness)["state"] if readiness.exists() else "unchecked"
        return out
    if cmd == "preflight":
        require(
            not (args.install and args.offline),
            "Use --install with network or --offline to inspect",
        )
        if args.install:
            require(
                not (home / "toolsets/active.json").exists(),
                "Restage managed environments with modernize",
            )
            harness.install(home, state["profiles"])
        return harness.preflight(home, state["profiles"], args.offline)
    if cmd in {"change", "restore", "explore"}:
        return core.pivot(home, state, args)
    if cmd in ("experiment", "improve"):
        from . import learning

        if cmd == "experiment":
            return learning.experiment(home, rev, load(args.file))
        return learning.improve(rev, args.reason)
    if cmd == "sync-guidance":
        out = memory.sync(home, rev, backup=True)
        if out["updated"]:
            rev.pop("verified", None)
        return out
    if cmd == "release":
        return operations.release(home, state)
    if cmd == "rollback":
        return operations.rollback(home, state, args)
    if cmd == "frame":
        out = memory.frame(state, args)
        if not out.get("unchanged"):
            rev.pop("verified", None)
        return out
    rev.pop("verified", None)
    if cmd in {"challenge", "reopen"}:
        return memory.reopen(rev, args)
    if cmd in ("feature-map", "rules"):
        return assurance.mapped(home, rev, cmd, load(args.file))
    if cmd == "modernize":
        return technology.modernize(home, state, args)
    if cmd == "queue":
        from .landing import queue

        return queue(home, state, args.commits, args.land)
    if cmd == "compete":
        return team.compete(home, rev, state["profiles"], args.task)
    if cmd == "synthesize":
        return team.synthesize(home, rev, state["profiles"], load(args.file))
    if cmd == "journeys":
        from . import journeys

        return journeys.generate(home, rev)
    if cmd == "review":
        return team.review(home, rev, state["profiles"])
    if cmd == "benchmark":
        rev["benchmark"] = technology.benchmark(load(args.file))
        return rev["benchmark"]
    if cmd == "vendor":
        return vendor.capture(home, rev, args)
    if cmd == "record":
        return core.record(rev, args, args.kind, args.summary)
    if cmd == "resolve":
        require(args.key != core.INTENT, "Use frame to revise the request and its commitments")
        require(args.key in rev["records"] and args.reason.strip(), "Provide a key and reason")
        core.invalidate(rev, args.key)
        rev["records"][args.key].update(status="retired", reason=args.reason)
        return {"retired": args.key}
    if cmd == "scout":
        return intelligence.scout(rev, args, load(args.file))
    if cmd == "assess":
        return intelligence.assess(rev, args)
    if cmd == "choose":
        required = load(args.file).get("review", {}).get("requires_current", [])
        if required:
            versions = technology.freshness(home, state["profiles"], state.get("offline", True))
            require(
                all(k in versions and not versions[k]["stale"] for k in required),
                "Current release evidence unavailable",
            )
        return intelligence.choose(rev, args)
    if cmd == "query":
        return intelligence.audit(home, rev, args)
    if cmd == "worker":
        require(
            git(home, "branch", "--show-current") == f"goal-{rev['revision']}",
            "Unexpected project branch",
        )
        argv = args.command[1:] if args.command[:1] == ["--"] else args.command
        code, out, err = operations.sandbox(home, home / "project", argv, write_access=True)
        require(code == 0, f"Worker failed ({code}): {(out + err)[-2000:]}")
        return {"output": out, "diagnostics": err}
    if cmd == "save":
        require(
            git(home, "branch", "--show-current") == f"goal-{rev['revision']}",
            "Unexpected project branch",
        )
        require(args.message.strip(), "Describe the change")
        git(home, "add", "-A")
        git(home, "commit", "-m", args.message)
        return {"commit": head(home)}
    if cmd == "verify":
        return operations.verify(home, state)
    raise ValueError("Unknown command")


def execute(args):
    from . import edition

    if args.cmd == "setup":
        return edition.install(args.root, args.host, args.cache, args.offline)
    if args.cmd == "capabilities":
        return edition.registry()
    if args.cmd == "provider-updates":
        return edition.updates()
    if args.cmd == "route":
        return edition.route(args.installation, args.capability)
    home = args.home.resolve()
    if args.cmd == "runner":
        from . import runner

        return runner.run(home, args)
    if args.cmd == "excavate":
        return intelligence.excavate(args.source)
    if args.cmd == "evaluate":
        return intelligence.evaluate(args.file)
    if args.cmd == "strategies":
        return json.loads(harness.asset("strategies.json"))
    path = home / "state.json"
    if args.cmd != "init":
        require(path.is_file(), "No control directory here. Initialize a new workspace first.")
    with core.locked(home):
        if args.cmd == "init":
            require(
                not any(x.name != "lock" for x in home.iterdir()),
                "Existing workspace. Use run, change or a new home.",
            )
            rev = core.new_revision(1, args.goal, core.needs(args))
            profiles = args.profile or ([] if args.adapter else ["python"])
            if args.adapter:
                extra = harness.parse_adapter(load(args.adapter))
                write(home / "adapter.json", extra)
                profiles.append("adapter")
            state = {
                "version": 2,
                "offline": args.offline,
                "profiles": profiles,
                "revisions": [rev],
            }
            operations.init_repo(home, state)
            write(path, state)
            if not args.offline:
                harness.install(home, state["profiles"])
                harness.preflight(home, state["profiles"])
            args.cmd = "run"
            return dispatch(home, state, args)
        state = load(path)
        memory.migrate(state)
        # Revoke an old verdict *before* running verification, even if a check fails.
        if args.cmd == "verify" and args.rev == latest(state)["revision"]:
            latest(state).pop("verified", None)
            write(path, state)
        readonly = {
            "mutate",
            "inventory",
            "freshness",
            "history",
            "recall",
            "recap",
            "run",
            "explore",
            "preflight",
            "health",
            "compare",
            "upstream",
        }
        if args.cmd not in readonly | {"sync-guidance", "rollback"}:
            require(
                not memory.drift(home, latest(state)),
                "Review changes to managed files and use sync-guidance before continuing",
            )
        out = dispatch(home, state, args)
        if args.cmd in {
            "change",
            "restore",
            "frame",
            "reopen",
            "challenge",
            "choose",
            "record",
            "resolve",
            "assess",
        }:
            memory.sync(home, latest(state), backup=args.cmd == "restore")
        if args.cmd not in readonly:
            latest(state)["events"].append({"action": args.cmd, "time": now()})
            write(path, state)
        return out


def main():
    args = parser().parse_args()
    try:
        result = execute(args)
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        urllib.error.URLError,
    ) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.cmd == "queue" and result["rejected"]:
        return 2
    if args.cmd == "mutate" and not result["passed"]:
        return 2
    if args.cmd == "compare" and not result["equivalent"]:
        return 2
    if args.cmd == "preflight" and result["state"] == "blocked":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
