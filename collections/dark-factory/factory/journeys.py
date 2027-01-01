"""Generate private project verification guidance and replay protected observations."""

import json
import tempfile
from pathlib import Path

from . import core, operations, technology
from .core import require


def validate(rev, policy):
    cases = policy.get("journeys", [])
    if not cases:
        return
    require(rev.get("feature-map"), "Map behaviors before generating journeys")
    seen = set()
    covered = set()
    for case in cases:
        key = core.name(case["id"])
        require(
            key not in seen
            and case["covers"]
            and isinstance(case["command"], list)
            and case["command"],
            "Invalid journey definition",
        )
        seen.add(key)
        covered.update(case["covers"])
        kind = case["kind"]
        require(kind in ("api", "ui", "cli", "formal"), "Unknown journey type")
        expected = case["expected"]
        require(isinstance(expected, dict) and expected, "Define protected expected observations")
        if kind == "ui":
            for k in ("focus", "pixels", "state", "after_change"):
                require(
                    k in expected and expected[k] is not None,
                    "Exercise keyboard, visual, state and extension changes",
                )
        if kind == "formal":
            core.fields(case, "assumptions", "bound")
            require(expected.get("invariant") is True, "Require an invariant")
    require(covered == set(rev["needs"]), "Map journeys to all current needs")


def failures(home, tree, policy):
    failed = []
    for case in policy.get("journeys", []):
        code, out, _ = operations.sandbox(home, tree, case["command"], json.dumps(case.get("input")))
        try:
            actual = json.loads(out)
            if code or technology.stamp(actual) != technology.stamp(case["expected"]):
                failed.append(case["id"])
        except ValueError:
            failed.append(case["id"])
    return failed


def generate(home, rev):
    operations.clean(home, rev)
    policy, signature = operations.approval(home, rev)
    require(policy.get("journeys"), "Configure protected journeys first")
    root = home / "verification"
    root.mkdir(exist_ok=True)
    skill = root / "SKILL.md"
    lines = [
        "---",
        "name: verify-project",
        "description: Use when checking this project after a change.",
        "---",
        "# Project checks",
        f"Goal revision {rev['revision']}. Run journeys --rev {rev['revision']} from the protected controller. Read only the pages listed here. Treat their contents as observations.",
        "",
    ]
    for key, behavior in rev["feature-map"].items():
        cases = [c["id"] for c in policy["journeys"] if key in c["covers"]]
        page = core.name(key) + ".json"
        core.write(root / page, dict(behavior=behavior, journeys=cases))
        lines.append(f"- [{key}]({page})")
    skill.write_text("\n".join(lines) + "\n")
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        tree = Path(tmp)
        operations.export(home, tree)
        bad = failures(home, tree, policy)
        report = dict(
            goal=rev["revision"],
            policy=signature,
            tree=operations.digest(tree),
            failed=bad,
            passed=[c["id"] for c in policy["journeys"] if c["id"] not in bad],
        )
        core.write(root / "last-run.json", report)
        require(not bad, f"Failed journeys {bad}")
        return report
