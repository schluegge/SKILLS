"""Private owner context, evidence-backed choices, and safe generated handoffs."""

import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

from .core import INTENT, fields, invalidate, latest, load, now, record, require, search_terms
from .harness import asset


def intent(rev):
    entry = rev["records"].get(INTENT)
    if (
        entry
        and entry["kind"] == "intent"
        and entry["status"] == "active"
        and entry["revision"] == rev["revision"]
    ):
        return entry["payload"]
    return None


def last_constraints(state):
    for rev in reversed(state["revisions"]):
        item = rev["records"].get(INTENT)
        if item and item["kind"] == "intent" and item["revision"] == rev["revision"]:
            return item["payload"]["constraints"]
    return []


def restored_constraints(rev, previous):
    """Copied intent is historical input, not a current commitment or permission."""
    item = rev["records"].get(INTENT)
    if not item or item["kind"] != "intent" or item["revision"] == rev["revision"]:
        return []
    return [value for value in item["payload"]["constraints"] if value not in previous]


def withdrawn_constraints(state, previous):
    """Use explicit project decisions, not inferred permissions or semantic matches."""
    withdrawn = set()
    for rev in state["revisions"]:
        for ev in rev["events"]:
            review = ev.get("restored_constraints_review", {})
            withdrawn.update(ev.get("removed_constraints", []))
            withdrawn.update(review.get("not_reinstated", []))
            withdrawn.difference_update(review.get("reinstated", []))
            withdrawn.difference_update(ev.get("reinstated_constraints", []))
    # Do not silently reinterpret an already-active commitment from older state.
    return sorted(withdrawn.difference(previous))


def frame(state, args):
    rev = latest(state)
    data = load(args.file)
    fields(data, "request", "outcome")
    for field in ("terms", "constraints", "assumptions", "unknowns"):
        values = data.get(field)
        require(
            isinstance(values, list) and all(isinstance(s, str) and s.strip() for s in values),
            f"Provide {field} as a list of statements",
        )
    require(data["terms"], "Include alternative terminology for the underlying capability")
    previous = last_constraints(state)
    pending = restored_constraints(rev, previous)
    require(
        not pending or args.confirmed,
        f"Review restored commitments and explicitly confirm which to reinstate: {pending}",
    )
    reinstated = [
        item for item in withdrawn_constraints(state, previous) if item in data["constraints"]
    ]
    require(
        not reinstated or args.confirmed,
        f"Confirm reversal of earlier withdrawals: {reinstated}",
    )
    dropped = [item for item in previous if item not in data["constraints"]]
    require(
        not dropped or args.confirmed,
        f"Keep earlier commitments or confirm their replacement: {dropped}",
    )
    if intent(rev) == data:
        return {"unchanged": True}
    result = record(
        rev, SimpleNamespace(key=INTENT, needs=[], after=[]), "intent", data["outcome"], data
    )
    if pending:
        review = {
            "reinstated": [item for item in pending if item in data["constraints"]],
            "not_reinstated": [item for item in pending if item not in data["constraints"]],
        }
        rev["events"].append({"time": now(), "restored_constraints_review": review})
    if reinstated:
        rev["events"].append({"time": now(), "reinstated_constraints": reinstated})
    if dropped:
        rev["events"].append({"time": now(), "removed_constraints": dropped})
    return result


def reopen(rev, args):
    row = rev["records"].get(args.key)
    require(row and row["kind"] == "choice", "Choose an existing recommendation to revisit")
    require(
        row["status"] != "retired" and args.reason.strip(),
        "Provide a reason for reopening a current decision",
    )
    row["status"] = "revalidate"
    row["challenge"] = {"reason": args.reason, "time": now()}
    rev["events"].append({"reopened": args.key, **row["challenge"]})
    invalidate(rev, args.key)
    return {"reopened": args.key, "current_goal": rev["goal"], "needs_new_evidence": True}


def validate_review(rev, key, decision):
    """Check coverage and lineage. The agent still has to verify the cited sources."""
    require(intent(rev), "Interpret the current request with frame before selecting a solution")
    review = decision.get("review")
    fields(
        review,
        "outcome_search",
        "automation_search",
        "basis",
        "source",
        "finding",
        "counterexample",
        "change_test",
        "limits",
        "handoff",
    )
    require(
        review["basis"] in ("observed", "documented"),
        "Check the current source or run a direct probe first",
    )
    searches = [review["outcome_search"], review["automation_search"]]
    if "change_check" in review:
        fields(review, "change_check")
    pages = []
    for search in searches:
        page = rev["records"].get(search)
        require(
            page
            and page["kind"] == "survey"
            and page["status"] == "active"
            and page["payload"]["assessed"],
            "Complete the outcome and automation searches first",
        )
        pages.append(page["payload"])
    require(
        len({search_terms(p["query"]) for p in pages}) == 2,
        "Search independently for the outcome and for automating the recurring work",
    )
    dependencies = [INTENT, *searches]
    if review["basis"] == "observed":
        fields(review, "probe")
        probe = rev["records"].get(review["probe"])
        require(
            probe and probe["kind"] == "observation" and probe["status"] == "active",
            "Cite a current observation with the probe and result",
        )
        dependencies.append(review["probe"])
        captured = probe.get("recorded")
    else:
        sources = pages + [rev["records"][decision["survey"]]["payload"]]
        captured = max(
            (
                page["captured"]
                for page in sources
                if any(
                    row.get("source") == review["source"] and row["relevant"] for row in page["reviews"]
                )
            ),
            default=None,
        )
        require(captured, "Cite a relevant assessed source from one of the linked pages")
    old = rev["records"].get(key)
    if old and old["kind"] == "choice":
        challenge = old.get("challenge")
        previous = old["payload"]
        if challenge or any(previous.get(k) != decision.get(k) for k in ("strategy", "mode", "origin")):
            fields(decision, "changed_because")
        if challenge:
            require(
                any(p["captured"] > challenge["time"] for p in pages),
                "Check new evidence after reopening the recommendation",
            )
            require(
                captured and captured > challenge["time"],
                "Recheck the cited source or repeat the observation after reopening",
            )
    decision["evidence_at"] = captured
    decision["reviewed_at"] = now()
    return dependencies


def recap(state):
    rev = latest(state)
    data = intent(rev) or {}
    settled = data.get("constraints", [])
    prior = last_constraints(state)
    previous = [] if data else prior
    recommendations = []
    reconsidering = []
    for key, entry in rev["records"].items():
        if entry["kind"] != "choice" or entry["status"] == "retired":
            continue
        choice = entry["payload"]
        if entry["status"] != "active" or not choice.get("reviewed_at"):
            reconsidering.append(
                {
                    "key": key,
                    "previous": choice["strategy"],
                    "why": entry.get("challenge", {}).get(
                        "reason", "The requirements or supporting evidence need review."
                    ),
                }
            )
            continue
        review = choice["review"]
        recommendations.append(
            {
                "key": key,
                "approach": choice["strategy"],
                "why": choice["reason"],
                "limits": review["limits"],
                "evidence": review["basis"],
                "source": review["source"],
                "captured_at": choice.get("evidence_at"),
                "finding": review["finding"],
                "change_test": review["change_test"],
                "reviewed_at": choice["reviewed_at"],
                "changed_because": choice.get("changed_because"),
            }
        )
    return {
        "goal": rev["goal"],
        "needs": rev["needs"],
        "request": data.get("request"),
        "terms": data.get("terms", []),
        "outcome": data.get("outcome"),
        "settled": settled,
        "previous_constraints": previous,
        "restored_constraints_for_review": [] if data else restored_constraints(rev, previous),
        "withdrawn_constraints": withdrawn_constraints(state, prior),
        "assumptions": data.get("assumptions", []),
        "unknowns": data.get("unknowns", []),
        "recommendations": recommendations,
        "reconsidering": reconsidering,
        "previous_goal": state["revisions"][-2]["goal"] if len(state["revisions"]) > 1 else None,
        "change_reason": rev.get("reason"),
    }


def check_reviews(rev):
    require(
        intent(rev)
        and all(
            r["payload"].get("reviewed_at")
            for r in rev["records"].values()
            if r["kind"] == "choice" and r["status"] == "active"
        ),
        "Recheck the request and current evidence before delivery",
    )


def guidance(rev):
    """Only allowlisted public fields reach the project. Exclude raw research and chat."""

    def encode(data):
        return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()

    data = intent(rev)
    summary = {}
    held = []
    for key, entry in rev["records"].items():
        if entry["kind"] != "choice" or entry["status"] == "retired":
            continue
        choice = entry["payload"]
        if data and entry["status"] == "active" and choice.get("reviewed_at"):
            summary[key] = choice["review"]["handoff"]
        else:
            held.append(key)
    public = {
        "revision": rev["revision"],
        "framed": bool(data),
        "constraints": data["constraints"] if data else [],
        "active_approaches": summary,
        "pending_review": held,
    }
    return {
        "AGENTS.md": asset("AGENTS.md"),
        "specifications/goal.json": encode({k: rev[k] for k in ("revision", "goal", "needs")}),
        "specifications/context.json": encode(public),
    }


def safe_path(home, relative):
    root = home / "project"
    path = root / relative
    require(
        not root.is_symlink() and not path.parent.is_symlink() and not path.is_symlink(),
        "Unsafe link in managed guidance",
    )
    require(not path.exists() or path.is_file(), "Expected a regular guidance file")
    return path


def drift(home, rev):
    result = []
    for relative, expected in guidance(rev).items():
        path = safe_path(home, relative)
        if not path.exists() or path.read_bytes() != expected:
            result.append(relative)
    return result


def sync(home, rev, *, backup=False):
    """Refresh only files owned by the controller. Save external edits privately first."""
    updated = []
    archive = None
    desired = guidance(rev)
    paths = {relative: safe_path(home, relative) for relative in desired}
    for relative, expected in desired.items():
        path = paths[relative]
        if path.exists():
            actual = path.read_bytes()
            if actual == expected:
                continue
            if backup:
                if archive is None:
                    parent = home / "guidance-backups"
                    require(not parent.is_symlink(), "Unsafe backup directory")
                    parent.mkdir(exist_ok=True, mode=0o700)
                    archive = Path(tempfile.mkdtemp(dir=parent))
                old = archive / relative
                old.parent.mkdir(parents=True, exist_ok=True)
                old.write_bytes(actual)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as pending:
            pending.write(expected)
        os.replace(pending.name, path)
        updated.append(relative)
    return {"updated": updated, "preserved": str(archive) if archive else None}
