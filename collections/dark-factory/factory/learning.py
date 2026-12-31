"""Private paired trials and review-only proposals for a single skill."""

import difflib
import json
import math
import secrets
import tempfile
from pathlib import Path

from . import operations
from .core import fields, load, name, now, require, write
from .technology import stamp

METRICS = (
    "cost",
    "seconds",
    "tokens",
    "interruptions",
    "missed_options",
    "unnecessary_code",
    "dependencies",
    "upkeep",
    "recovery_failures",
)


def invoke(home, command, payload, skill=None):
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        folder = Path(tmp)
        if skill is not None:
            (folder / "SKILL.md").write_text(skill)
        code, out, _ = operations.sandbox(home, folder, command, json.dumps(payload))
        require(code == 0, "Evaluation adapter failed")
        result = json.loads(out)
        require(isinstance(result, dict), "Expected a JSON response")
        return result


def compare(home, policy, data):
    fields(data, "skill", "before", "after", "failure", "reason")
    key = name(data["skill"])
    for version in ("before", "after"):
        require(data[version].startswith(f"---\nname: {key}\n"), "Keep the original skill identity")
    require(data["before"] != data["after"], "Empty improvement")
    config = policy.get("evaluation", {})
    cases = config.get("cases", [])
    require(
        config.get("runner") and config.get("judge") and config["runner"] != config["judge"],
        "Configure independent evaluation adapters",
    )
    require(
        cases
        and {c["holdout"] for c in cases} == {True, False}
        and len({c["id"] for c in cases}) == len(cases),
        "Supply distinct replay and holdout cases",
    )
    metric = config.get("metric", "interruptions")
    require(metric in METRICS, "Unknown efficiency metric")
    trials = []
    for case in cases:
        fields(case, "id", "prompt", "rubric")
        order = ["before", "after"]
        secrets.SystemRandom().shuffle(order)
        for _ in range(2):
            answers = {}
            for label, variant in zip(("A", "B"), order, strict=True):
                out = invoke(home, config["runner"], {"prompt": case["prompt"]}, data[variant])
                fields(out, "answer")
                require(
                    all(
                        type(out.get(k)) in (int, float) and math.isfinite(out[k]) and out[k] >= 0
                        for k in METRICS
                    ),
                    "Missing or invalid trial metrics",
                )
                answers[label] = out
            verdict = invoke(
                home,
                config["judge"],
                {
                    "prompt": case["prompt"],
                    "rubric": case["rubric"],
                    "answers": {k: v["answer"] for k, v in answers.items()},
                },
            )
            row = {"case": case["id"], "holdout": case["holdout"]}
            for label, variant in zip(("A", "B"), order, strict=True):
                fields(verdict[label], "evidence")
                require(
                    type(verdict[label].get("passed")) is bool,
                    "Judge must return pass and evidence per label",
                )
                row[variant] = {
                    "passed": verdict[label]["passed"],
                    "evidence": verdict[label]["evidence"],
                    **{m: answers[label][m] for m in METRICS},
                }
            trials.append(row)
            order.reverse()
    passed = all(t["after"]["passed"] for t in trials)
    totals = {v: {m: sum(t[v][m] for t in trials) for m in METRICS} for v in ("before", "after")}
    wins = any(not t["before"]["passed"] for t in trials)
    cheaper = (
        all(t["after"][metric] <= t["before"][metric] for t in trials)
        and totals["after"][metric] < totals["before"][metric]
    )
    safe = all(
        totals["after"][k] <= totals["before"][k]
        for k in ("recovery_failures", "missed_options", "cost")
    )
    return {
        "won": passed and safe and (wins or cheaper),
        "metric": metric,
        "trials": trials,
        "totals": totals,
    }


def experiment(home, rev, data):
    policy = load(home / "policy.json")
    require(policy["revision"] == rev["revision"], "Refresh evaluation policy")
    result = compare(home, policy, data)
    result["time"] = now()
    key = stamp([result, data])
    folder = home / "experiments" / key
    write(folder / "evidence.json", result)
    event = {
        "experiment": key,
        "won": result["won"],
        "failure": data["failure"],
        "skill": data["skill"],
        "time": result["time"],
    }
    if result["won"]:
        relative = "skills/" + data["skill"] + "/SKILL.md"
        patch = "".join(
            difflib.unified_diff(
                data["before"].splitlines(True),
                data["after"].splitlines(True),
                fromfile="a/" + relative,
                tofile="b/" + relative,
            )
        )
        (folder / "proposal.patch").write_text(patch)
        event.update(
            status="pending independent review",
            patch=str(folder / "proposal.patch"),
            reason=data["reason"],
        )
    rev["events"].append(event)
    return event


def improve(rev, reason):
    if reason:
        require(reason.strip(), "Describe the observed problem")
        rev["events"].append({"friction": reason, "time": now()})
    return {
        "friction": [e for e in rev["events"] if "friction" in e],
        "pending": [e for e in rev["events"] if "patch" in e],
    }
