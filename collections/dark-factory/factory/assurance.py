"""Private maps of checks and controlled fault injection in exported copies."""

import tempfile
from pathlib import Path

from .core import fields, load, require


def risk(rev, policy):
    levels = ["trivial", "routine", "significant", "high"]
    requested = [policy.get("risk", "routine")]
    requested.extend(
        row["payload"]["review"]["risk"]
        for row in rev["records"].values()
        if row["kind"] == "choice"
        and row["status"] == "active"
        and "routes" in row["payload"].get("review", {})
    )
    if set(policy.get("hazards", [])).intersection(
        {"architecture", "migration", "data", "authorization", "infrastructure", "disputed"}
    ):
        return "high"
    return max(requested, key=levels.index)


def validate(rev, policy, complete=False):
    checks = {c["name"]: c for c in policy["checks"]}
    require(len(checks) == len(policy["checks"]), "Use unique protected check names")
    if "feature-map" in rev:
        mapping = rev["feature-map"]
        require(set(mapping) == set(rev["needs"]), "Map every required user behavior")
        for key, row in mapping.items():
            fields(row, "reach", "expect", "edge", "misleading", "recover", "dependencies", "check")
            require(
                row["check"] in checks and key in checks[row["check"]]["covers"],
                "Feature check does not exercise this need",
            )
    elif complete:
        require(
            risk(rev, policy) not in ("high", "significant"),
            "Supply a feature map before independent review",
        )
    for item in rev.get("rules", []):
        fields(item, "instruction", "kind", "reason")
        require(
            item["kind"] in {"decision", "invariant", "check", "procedure", "explanation"},
            "Classify the instruction",
        )
        if item["kind"] in {"invariant", "check"}:
            fields(item, "check")
            require(item["check"] in checks, "Rule has no executable check")
    return checks


def mapped(home, rev, cmd, data):
    policy = load(home / "policy.json")
    require(policy["revision"] == rev["revision"], "Refresh protected checks")
    require(
        data and isinstance(data, dict if cmd == "feature-map" else list),
        "Provide a nonempty feature map or rules list",
    )
    validate({**rev, cmd: data}, policy)
    rev[cmd] = data
    return {"recorded": cmd, "count": len(data)}


def mutations(home, rev, changes):
    from . import operations

    policy, _ = operations.approval(home, rev)
    checks = validate(rev, policy)
    require(isinstance(changes, list) and changes, "Specify controlled mutations")
    results = {}
    operations.clean(home, rev)
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        tree = Path(tmp)
        operations.export(home, tree)
        operations.run_checks(home, tree, policy)
        for item in changes:
            fields(item, "id", "file", "before", "check")
            path = tree / item["file"]
            require(
                path.resolve().is_relative_to(tree) and path.is_file() and not path.is_symlink(),
                "Invalid fixture path",
            )
            require(
                item["id"] not in results and item["check"] in checks,
                "Use a new fault ID and a protected check",
            )
            original = path.read_bytes()
            old = original.decode()
            require(
                old.count(item["before"]) == 1 and item["after"] != item["before"],
                "Mutation must change one location",
            )
            check = checks[item["check"]]
            try:
                path.write_bytes(old.replace(item["before"], item["after"]).encode())
                code, out, _ = operations.sandbox(home, tree, check["command"], check.get("stdin", ""))
                results[item["id"]] = code != check.get("exit", 0) or out != check["stdout"]
            finally:
                path.write_bytes(original)
    return {"detected": results, "passed": all(results.values())}
