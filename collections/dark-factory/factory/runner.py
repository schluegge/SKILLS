"""Private, bounded work queue. Workers propose changes and cannot promote them."""

import json
import secrets
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import core, operations, team, technology
from .core import load, name, require, write


def scope(home, rev):
    policy, signature = operations.approval(home, rev)
    grant = policy["runner"]
    require(
        type(grant["calls"]) is int
        and grant["calls"] >= 0
        and type(grant["parallel"]) is int
        and 1 <= grant["parallel"] <= 8,
        "Set finite calls and 1–8 workers",
    )
    require(time.time() < grant["expires"] < float("inf"), "Expired worker grant")
    operations.clean(home, rev)
    return grant, technology.stamp([core.head(home), signature, rev["records"]])


def queue(home, revision) -> tuple[dict, dict]:
    path = home / "runner.json"
    rev = core.latest(load(home / "state.json"))
    require(rev["revision"] == revision, "Goal changed. Refresh before scheduling")
    if path.exists():
        data = load(path)
        if data["revision"] == revision:
            return rev, data
        path.rename(home / f"runner-{data['revision']}.json")
    return rev, dict(revision=revision, paused=False, used=0, spent_limit=0, jobs={})


def amend(home, rev, data, args):
    action = args.action
    jobs = data["jobs"]
    if action == "enqueue":
        require(args.file, "Supply one proposal")
        spec = load(args.file)
        require(
            set(spec) <= {"key", "action", "input", "after"} and len(json.dumps(spec)) <= 64000,
            "Unknown or oversized work request",
        )
        key = name(spec["key"])
        grant, identity = scope(home, rev)
        require(name(spec["action"]) in grant["actions"], "Action has no grant")
        if key in jobs:
            require(jobs[key]["spec"] == spec, "Conflicting duplicate event")
            return
        deps = spec.get("after", [])
        require(
            isinstance(deps, list) and all(d in jobs and jobs[d]["scope"] == identity for d in deps),
            "Dependencies must exist under the same grant and base",
        )
        jobs[key] = dict(spec=spec, scope=identity, status="queued", attempts=0)
    elif action in ("pause", "resume"):
        data["paused"] = action == "pause"
    elif action in ("cancel", "retry"):
        row = jobs[name(args.key)]
        if action == "cancel":
            require(row["status"] in ("queued", "running"), "Nothing to cancel")
            row["status"] = "cancelling" if row["status"] == "running" else "cancelled"
        else:
            require(
                row["status"] in ("failed", "uncertain") and row["attempts"] < 3,
                "Review this job before replanning",
            )
            require(
                row["status"] != "uncertain" or args.confirmed,
                "Reconcile uncertain effects before retry",
            )
            row.pop("receipt", None)
            row["status"] = "queued"


def claim(home, rev, data):
    if data["paused"] or not any(j["status"] == "queued" for j in data["jobs"].values()):
        return []
    grant, identity = scope(home, rev)
    jobs = data["jobs"]
    free = grant["parallel"] - sum(j["status"] in ("running", "cancelling") for j in jobs.values())
    batch = []
    for key, row in jobs.items():
        spec = row["spec"]
        if row["status"] != "queued":
            continue
        if row["scope"] != identity:
            row["status"] = "stale"
            continue
        if free <= 0 or data["used"] >= grant["calls"]:
            break
        if not all(jobs[d]["status"] == "done" for d in spec.get("after", [])):
            continue
        command = grant["actions"][spec["action"]]
        remote = isinstance(command, dict)
        if remote:
            cost = command["max_cents"]
            require(
                command.get("allow_external") is True
                and type(cost) is int
                and cost >= 0
                and type(grant["budget_cents"]) is int
                and Path(command["bridge"][0]).is_absolute(),
                "External work requires an explicit scoped grant",
            )
            if data["spent_limit"] + cost > grant["budget_cents"]:
                continue
            data["spent_limit"] += cost
        tree = Path(tempfile.mkdtemp(dir=home, prefix="work-"))
        operations.export(home, tree)
        ticket = secrets.token_hex(16)
        row.update(
            status="running", ticket=ticket, lease=time.time() + 180, attempts=row["attempts"] + 1
        )
        data["used"] += 1
        free -= 1
        batch.append((key, ticket, command, tree, spec.get("input")))
    return batch


def worker(home, revision, job):
    key, ticket, command, tree, payload = job
    remote = isinstance(command, dict)
    result = {"status": "uncertain" if remote else "failed"}
    try:
        # Recheck at dispatch, including cancellation while this batch was starting.
        with core.locked(home):
            rev, data = queue(home, revision)
            row = data["jobs"][key]
            if row["status"] == "cancelling" and row["ticket"] == ticket:
                row["status"] = "cancelled"
                write(home / "runner.json", data)
                return
            if row["status"] != "running" or row["ticket"] != ticket:
                return
            require(
                not data["paused"] and scope(home, rev)[1] == row["scope"], "Grant no longer active"
            )
        if remote:
            # Trusted local broker enforces the quoted cost bound. No workspace or process environment is forwarded.
            packet = dict(event=key, revision=revision, input=payload, max_cents=command["max_cents"])
            with tempfile.TemporaryDirectory(dir=home) as tmp, tempfile.TemporaryFile() as output:
                proc = subprocess.run(
                    command["bridge"],
                    input=json.dumps(packet).encode(),
                    timeout=60,
                    cwd=tmp,
                    env={"PATH": "/usr/bin:/bin"},
                    stdout=output,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                require(proc.returncode == 0 and output.tell() <= 1000000, "Unknown broker result")
                output.seek(0)
                answer = json.load(output)
                require(
                    answer["event"] == key
                    and answer["revision"] == revision
                    and answer.get("output") not in (None, "", [], {})
                    and type(answer["cents"]) is int
                    and 0 <= answer["cents"] <= command["max_cents"],
                    "Invalid broker receipt",
                )
                result = dict(status="done", receipt=answer)
        else:
            code, out, err = operations.sandbox(
                home, tree, command, json.dumps(payload), write_access=True
            )
            result = dict(
                status="done" if code == 0 else "failed",
                tree=str(tree),
                digest=team.check_tree(tree),
                stdout=out,
                stderr=err,
            )

    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        pass
    with core.locked(home):
        if core.latest(load(home / "state.json"))["revision"] != revision:
            return
        rev, data = queue(home, revision)
        row = data["jobs"][key]
        if row["ticket"] == ticket and row["status"] == "cancelling":
            row["status"] = "cancelled"
            write(home / "runner.json", data)
            return
        if row["ticket"] != ticket or row["status"] != "running":
            return
        try:
            require(scope(home, rev)[1] == row["scope"], "Changed authority")
        except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
            result = {"status": "stale"}
        if "tree" in result or "receipt" in result:
            filename = "receipt-" + ticket + ".json"
            write(home / filename, result)
            result = {"status": result["status"], "receipt": filename}
        row.update(result)
        write(home / "runner.json", data)


def run(home, args):
    while True:
        with core.locked(home):
            rev, data = queue(home, args.rev)
            for row in data["jobs"].values():
                if row["status"] in ("running", "cancelling") and row["lease"] < time.time():
                    row["status"] = "uncertain"
            amend(home, rev, data, args)
            batch = claim(home, rev, data) if args.action in ("tick", "drain") else []
            write(home / "runner.json", data)
        if not batch:
            return data
        with ThreadPoolExecutor(max_workers=len(batch)) as pool:
            list(pool.map(lambda job: worker(home, args.rev, job), batch))
        if args.action == "tick":
            with core.locked(home):
                return queue(home, args.rev)[1]
