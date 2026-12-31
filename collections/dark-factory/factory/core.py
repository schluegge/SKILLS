import contextlib
import fcntl
import json
import os
import re
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

INTENT = "factory-intent"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def name(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}", value),
        f"Invalid key {value!r}",
    )
    return value


def fields(obj, *required):
    require(isinstance(obj, dict), "Expected a JSON object")
    for field in required:
        require(isinstance(obj.get(field), str) and obj[field].strip(), f"Provide {field}")


def load(path):
    return json.loads(Path(path).read_text())


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)


def now():
    return datetime.now(UTC).isoformat()


def process(argv, cwd, **kwargs):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        argv, cwd=cwd, env=env, capture_output=True, check=False, timeout=120, **kwargs
    )


def execute(argv, cwd, **kwargs):
    p = process(argv, cwd, **kwargs)
    require(
        p.returncode == 0,
        (p.stderr or p.stdout).decode(errors="replace")[-2000:] or f"{argv[0]} failed",
    )
    return p.stdout


def git(home, *args):
    return execute(["git", *args], home / "project").decode().strip()


def head(home):
    return git(home, "rev-parse", "HEAD")


@contextlib.contextmanager
def locked(home):
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (home / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def needs(args):
    result = {}
    for pair in args.need:
        key, sep, desc = pair.partition("=")
        require(
            sep and desc.strip() and key not in result, "Use distinct --need key=description values"
        )
        result[name(key)] = desc.strip()
    require(args.goal.strip(), "Give a concrete outcome")
    return result or {"outcome": args.goal.strip()}


def latest(state):
    return state["revisions"][-1]


def new_revision(number, goal, criteria):
    return {
        "revision": number,
        "goal": goal,
        "needs": criteria,
        "created": now(),
        "records": {},
        "events": [],
    }


def impact(old, criteria):
    same = {k for k, v in old["needs"].items() if criteria.get(k) == v}
    status = {}
    for key, item in old["records"].items():
        scope = set(item["needs"])
        if item["status"] == "retired" or (scope and not scope.intersection(criteria)):
            status[key] = "retire"
        elif not scope or scope - same or item["status"] != "active":
            status[key] = "revalidate"
        else:
            status[key] = "preserve"
    changed = True
    while changed:
        changed = False
        for key, item in old["records"].items():
            if status[key] == "preserve" and any(status[k] != "preserve" for k in item["after"]):
                status[key] = "revalidate"
                changed = True
    return {
        action: [k for k, v in status.items() if v == action]
        for action in ("preserve", "revalidate", "retire")
    }


def checkpoint(home, revision):
    # A private savepoint can include unfinished code. No release or validation is implied.
    git(home, "add", "-A")
    tree = git(home, "write-tree")
    oid = git(home, "commit-tree", tree, "-p", head(home), "-m", f"Goal {revision} checkpoint")
    git(home, "update-ref", "--no-deref", f"refs/factory/checkpoints/{revision}", oid, "")
    return oid


def pivot(home, state, args):
    old = latest(state)
    source = old
    if args.cmd == "restore":
        require(0 < args.number < old["revision"], "Choose a previous revision")
        source = state["revisions"][args.number - 1]
        criteria, title = source["needs"], source["goal"]
    else:
        criteria, title = needs(args), args.goal
    plan = impact(old, criteria)
    if args.cmd == "explore":
        return {
            **plan,
            "goal": title,
            "needs": criteria,
            "current": old["goal"],
            "changes_saved": False,
        }
    require(args.confirmed, "Confirm the change of direction first")
    require(
        git(home, "branch", "--show-current") == f"goal-{old['revision']}",
        "Unexpected branch, reconcile before pivot",
    )
    spec = home / "project/specifications"
    require(
        not spec.is_symlink() and (not spec.exists() or spec.is_dir()),
        "Restore a normal specifications directory before changing goals",
    )
    version = old["revision"] + 1
    dest = f"refs/heads/goal-{version}"
    save = f"refs/factory/checkpoints/{old['revision']}"
    # An existing checkpoint may be evidence of an interrupted attempt. Do not stage
    # owner files until the ordinary namespace checks pass. This does not reserve refs.
    # for-each-ref omits dangling symbolic refs. symbolic-ref distinguishes a
    # non-symbolic name (1) from a resolved or damaged alias without following it.
    exact = (dest, save, "refs/factory/checkpoints", "refs/factory")
    for ref in exact:
        check = process(["git", "symbolic-ref", "--quiet", "--no-recurse", ref], home / "project")
        require(check.returncode != 0, f"Pivot destination already occupied: {ref}")
        require(check.returncode == 1, f"Cannot inspect reference {ref}")
    for ref in git(home, "for-each-ref", "--format=%(refname)", dest, "refs/factory").splitlines():
        # Component boundaries matter: goal-20 and earlier checkpoints are unrelated.
        if ref in exact or ref.startswith((dest + "/", save + "/")):
            raise ValueError(f"Pivot destination already occupied: {ref}")
    snapshot = checkpoint(home, old["revision"])
    target = source.get("checkpoint", snapshot)
    # First move to the identical saved tree so Git can switch away from dirty work safely.
    git(home, "switch", "-c", f"goal-{version}", snapshot)
    if target != snapshot:
        try:
            git(home, "switch", "--detach", "--no-overwrite-ignore", target)
            git(home, "switch", "-C", f"goal-{version}", target)
        except Exception:
            git(home, "switch", "--detach", snapshot)
            git(home, "branch", "-D", f"goal-{version}")
            git(home, "switch", "-C", f"goal-{old['revision']}", snapshot)
            # The rollback succeeded; the original goal branch now retains the capture.
            # Remove only this call's unpublished savepoint so a refused restore can retry.
            require(
                git(home, "branch", "--show-current") == f"goal-{old['revision']}"
                and head(home) == snapshot,
                "Rollback is not at the captured goal; preserve the checkpoint",
            )
            check = process(["git", "symbolic-ref", "--quiet", "--no-recurse", save], home / "project")
            require(check.returncode == 1, "Checkpoint is no longer an ordinary ref; preserve it")
            git(home, "update-ref", "--no-deref", "-d", save, snapshot)
            raise
    old["checkpoint"] = snapshot
    rev = new_revision(version, title, criteria)
    rev["from"] = source["revision"]
    rev["reason"] = getattr(args, "reason", None) or (
        f"Restored goal {source['revision']}" if args.cmd == "restore" else None
    )
    rev["records"] = json.loads(json.dumps(source["records"]))
    for key, item in rev["records"].items():
        if target != snapshot:
            if item["status"] != "retired":
                item["status"] = "revalidate"
        elif key in plan["retire"]:
            item["status"] = "retired"
        elif key in plan["revalidate"]:
            item["status"] = "revalidate"
    state["revisions"].append(rev)
    if target != snapshot:
        return {**summary(state), "restored": args.number, "checkpoint": snapshot}
    return {**plan, **summary(state), "checkpoint": snapshot}


def record(rev, args, kind, value, payload=None):
    key = name(args.key)
    require(key != INTENT or kind == "intent", "This key belongs to the request. Use frame.")
    scope = list(dict.fromkeys(args.needs))
    deps = list(dict.fromkeys(args.after))
    records = rev["records"]
    if kind == "outcome":
        deps = list(
            dict.fromkeys(
                deps
                + [
                    k
                    for k, r in records.items()
                    if r["kind"] in {"intent", "choice"}
                    and r["status"] == "active"
                    and (not scope or not r["needs"] or set(scope).intersection(r["needs"]))
                ]
            )
        )
    require(set(scope) <= set(rev["needs"]), "Unknown requirement key")
    admission_surveys = []
    if kind == "choice":
        selected = set(scope)
        admission_surveys = [
            k
            for k, item in records.items()
            if item["kind"] == "survey"
            and item["status"] != "retired"
            and (not selected or not item["needs"] or not selected.isdisjoint(item["needs"]))
        ]
        require(
            all(
                records[k]["status"] == "active" and records[k]["payload"]["assessed"]
                for k in admission_surveys
            ),
            "Unreviewed search hits",
        )
        # Persist the admission-time survey seeds as actual prerequisites, not semantic proof of fit.
        deps = list(dict.fromkeys(deps + admission_surveys))
    require(
        all(x in records and records[x]["status"] == "active" for x in deps),
        "Verify dependencies first",
    )
    require(value.strip(), "Empty record")
    pending, visited = list(deps), set()
    while pending:
        dep = pending.pop()
        require(dep != key, "Circular dependency")
        if dep not in visited:
            visited.add(dep)
            pending.extend(records[dep]["after"])
    if kind == "choice":
        require(all(records[k]["status"] == "active" for k in visited), "Verify dependencies first")
        require(
            all(records[k]["kind"] != "survey" or records[k]["payload"]["assessed"] for k in visited),
            "Unreviewed search hits",
        )
    if key in records:
        require(records[key]["kind"] == kind, "Use a separate key for a different record kind")
        if kind == "survey":
            raise ValueError("Record new searches under a new key. Retain the original evidence.")
        rev["events"].append({"previous": records[key], "key": key, "time": now()})
        invalidate(rev, key)
    records[key] = {
        "kind": kind,
        "summary": value,
        "needs": scope,
        "after": deps,
        "status": "active",
        "payload": payload,
        "revision": rev["revision"],
        "recorded": now(),
    }
    if kind == "choice":
        records[key]["admission_surveys"] = admission_surveys
    return {"key": key, "status": "active"}


def invalidate(rev, key):
    queue = [key]
    while queue:
        dep = queue.pop()
        for other, entry in rev["records"].items():
            if dep in entry["after"] and entry["status"] == "active":
                entry["status"] = "revalidate"
                queue.append(other)


def search_terms(query):
    """Treat MCP pagination, language filters and whitespace as one search."""
    try:
        args = json.loads(query)
    except ValueError:
        args = None
    if isinstance(args, dict):
        query = args.get("query") or args.get("section") or args.get("libraryName") or query
    return " ".join(str(query).casefold().split())


def summary(state):
    rev = latest(state)
    records = rev["records"]
    holds = [k for k, x in records.items() if x["status"] == "revalidate"]
    open_surveys = [
        k
        for k, x in records.items()
        if x["kind"] == "survey" and x["status"] != "retired" and not x["payload"].get("assessed")
    ]
    kinds = {r["kind"] for r in records.values() if r["status"] == "active"}
    modes = {
        r["payload"]["mode"]
        for r in records.values()
        if r["kind"] == "choice" and r["status"] == "active"
    }
    searches = {
        search_terms(r["payload"]["query"])
        for r in records.values()
        if r["kind"] == "survey" and r["status"] == "active"
    }
    challenges = [
        r["challenge"] for r in records.values() if r["status"] == "revalidate" and "challenge" in r
    ]
    if "intent" not in kinds:
        step = "interpret-request"
    elif open_surveys:
        step = "assess-reuse"
    elif challenges:
        latest_challenge = max(c["time"] for c in challenges)
        refreshed = any(
            r["kind"] == "survey"
            and r["status"] == "active"
            and r["payload"]["captured"] > latest_challenge
            for r in records.values()
        )
        step = "choose-reuse-strategy" if refreshed else "scout-automation"
    elif holds:
        step = "assess-impact"
    elif not searches:
        step = "scout-solutions"
    elif len(searches) < 2:
        step = "scout-automation"
    elif "choice" not in kinds or any(
        r["kind"] == "choice" and r["status"] == "active" and not r["payload"].get("reviewed_at")
        for r in records.values()
    ):
        step = "choose-reuse-strategy"
    elif "outcome" in kinds:
        step = "complete"
    elif modes == {"no-build"}:
        step = "learn-from-outcomes"
    elif "risk" not in kinds:
        step = "pre-mortem"
    elif "scenario" not in kinds:
        step = "design-scenarios"
    elif "task" not in kinds:
        step = "design-architecture"
    elif state.get("live") and state["releases"][state["live"]]["proof"] == rev.get("verified"):
        step = "learn-from-outcomes"
    elif not rev.get("verified"):
        step = "verify-independently"
    else:
        step = "release-or-revert"
    return {
        "goal": rev["goal"],
        "revision": rev["revision"],
        "needs": rev["needs"],
        "revalidate": holds,
        "open_surveys": open_surveys,
        "next": step,
        "deployed": state.get("live"),
    }
