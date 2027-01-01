"""One private host coordinates isolated, identity-free candidate reviews."""

import json
import secrets
import shutil
import stat
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import assurance, journeys, operations, technology
from .core import fields, head, now, require


def plan(home, rev, profiles):
    policy, signature = operations.approval(home, rev)
    risk = assurance.risk(rev, policy)
    count = 2 if risk == "high" else 1
    agents = policy.get("agents", {})
    roles = ["builders", "reviewers"]
    require(
        all(len(agents.get(role, [])) == count for role in roles),
        f"Need {count} isolated builders and reviewers",
    )
    group = [agent for role in roles for agent in agents[role]]
    for agent in group:
        fields(agent, "model", "context")
        require(
            isinstance(agent.get("command"), list) and agent["command"],
            "Configure a local agent adapter",
        )
    require(len({a["context"] for a in group}) == len(group), "Use separate agent contexts")
    tasks = [
        (k, v)
        for k, v in rev["records"].items()
        if v["kind"] in {"task", "choice", "scenario", "risk", "intent"} and v["status"] == "active"
    ]
    identity = technology.stamp(
        [rev["revision"], signature, technology.fingerprint(home, profiles), tasks]
    )
    return policy, agents, identity


def check_tree(tree):
    for path in tree.rglob("*"):
        mode = path.lstat().st_mode
        require(
            (stat.S_ISDIR(mode) or stat.S_ISREG(mode)) and path.name != ".git",
            "Unexpected candidate file type or Git metadata",
        )
    return operations.digest(tree)


def compete(home, rev, profiles, task):
    operations.clean(home, rev)
    require(task.strip(), "Describe the project-safe task")
    policy, agents, key = plan(home, rev, profiles)
    previous = rev.get("team", {})
    attempt = previous["round"] + 1 if previous.get("identity") == key else 1
    require(attempt <= 2, "Two rounds exhausted. Diagnose or revise the task.")
    folder = Path(tempfile.mkdtemp(dir=home, prefix="competition-"))
    models = {a["model"] for role in ("builders", "reviewers") for a in agents[role]}

    def build(builder):
        tree = folder / secrets.token_hex(12)
        tree.mkdir()
        operations.export(home, tree)
        code, _, _ = operations.sandbox(home, tree, builder["command"], task, write_access=True)
        require(code == 0, "Builder failed or unavailable. No candidate accepted.")
        check_tree(tree)
        # Match the exporter's normalization of executable bits and creation masks.
        for item in tree.rglob("*"):
            if item.is_file():
                item.chmod(0o755 if item.stat().st_mode & 0o100 else 0o644)
        return {"tree": str(tree), "digest": check_tree(tree)}

    with ThreadPoolExecutor(max_workers=len(agents["builders"])) as pool:
        rows = list(pool.map(build, agents["builders"]))
    rev["team"] = {
        "identity": key,
        "base": head(home),
        "round": attempt,
        "input": task,
        "candidates": rows,
        "at": now(),
    }
    return {
        "round": attempt,
        "candidates": len(rows),
        "distinct_models": len(models),
        "shared_models": len(models) < 2 * len(rows),
        "next": "review",
    }


def review(home, rev, profiles):
    policy, agents, key = plan(home, rev, profiles)
    team = rev.get("team", {})
    require(
        team.get("identity") == key and team["base"] == head(home) and "verdict" not in team,
        "Start a fresh independent round",
    )
    rows = team["candidates"]
    votes = [0] * len(rows)
    for row in rows:
        path = Path(row["tree"])
        require(check_tree(path) == row["digest"], "Candidate changed")
        row["failed"] = []
        for check in policy["checks"]:
            code, out, _ = operations.sandbox(home, path, check["command"], check.get("stdin", ""))
            if code != check.get("exit", 0) or out != check["stdout"]:
                row["failed"].append(check["name"])
        row["failed"].extend(journeys.failures(home, path, policy))

    def inspect(reviewer):
        indexes = list(range(len(rows)))
        secrets.SystemRandom().shuffle(indexes)
        labels = {chr(65 + i): idx for i, idx in enumerate(indexes)}
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            root = Path(tmp)
            for label, idx in labels.items():
                shutil.copytree(rows[idx]["tree"], root / label)
            packet = {"task": team["input"], "candidates": list(labels)}
            code, out, _ = operations.sandbox(home, root, reviewer["command"], json.dumps(packet))
            require(code == 0, "Independent reviewer unavailable")
            answer = json.loads(out)
            fields(answer, "preferred", "reason")
            require(answer["preferred"] in labels, "Reviewer chose an unknown candidate")
            winner = labels[answer["preferred"]]
            return {"candidate": winner, "reason": answer["reason"]}

    with ThreadPoolExecutor(max_workers=len(agents["reviewers"])) as pool:
        feedback = list(pool.map(inspect, agents["reviewers"]))
    for reply in feedback:
        votes[reply["candidate"]] += 1
    passed = [i for i, row in enumerate(rows) if not row["failed"]]
    report = {"passed": False, "failures": [row["failed"] for row in rows], "feedback": feedback}
    if passed:
        best = max(passed, key=lambda i: (votes[i], rows[i]["digest"]))
        report.update(passed=True, winner=rows[best])
    team["verdict"] = report
    return report


def authorize(home, rev, profiles, policy, signature):
    if assurance.risk(rev, policy) in ("high", "significant"):
        _, _, identity = plan(home, rev, profiles)
        team = rev.get("team", {})
        winner = team.get("verdict", {}).get("winner", {})
        require(
            team.get("identity") == identity and winner.get("digest") == signature,
            "Verify the exact independently reviewed winner before delivery",
        )


def synthesize(home, rev, profiles, selection):
    operations.clean(home, rev)
    _, _, key = plan(home, rev, profiles)
    team = rev.get("team", {})
    require(
        team.get("identity") == key and team["base"] == head(home) and "verdict" in team,
        "Review both candidates on this base first",
    )
    rows = team["candidates"]
    require(
        len(rows) == 2
        and isinstance(selection, dict)
        and all(type(i) is int for i in selection.values())
        and set(selection.values()) == {0, 1},
        "Choose files from both original candidates once",
    )
    for row in rows:
        require(check_tree(Path(row["tree"])) == row["digest"], "Candidate changed")
    tree = Path(tempfile.mkdtemp(dir=home, prefix="synthesis-"))
    operations.export(home, tree)
    for filename, i in selection.items():
        relative = Path(filename)
        require(
            not relative.is_absolute() and ".." not in relative.parts and str(relative) == filename,
            "Invalid selection",
        )
        source = Path(rows[i]["tree"]) / relative
        require(source.is_file(), "Select existing regular files")
        target = tree / relative
        require(not target.is_dir(), "Cannot replace a directory with a selected file")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    rows.append({"tree": str(tree), "digest": check_tree(tree)})
    team["selection"] = selection
    del team["verdict"]
    return {"candidates": len(rows), "next": "review"}
