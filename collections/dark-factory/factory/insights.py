"""Private project observations. Imported text never becomes a decision."""

import re

from .core import fields, load, name, require
from .technology import stamp


def ingest(home, rev, kind, data):
    policy = load(home / "policy.json")
    grant = policy.get("imports", {})
    fields(data, "project", "id", "text", "source")
    require(
        data.keys() <= {"project", "revision", "id", "text", "source", "redacted", "supersedes"}
        and data.get("redacted") is True,
        "Import only a redacted excerpt",
    )
    require(
        policy["revision"] == rev["revision"] == data["revision"]
        and grant.get("project") == data["project"]
        and isinstance(grant.get("sources"), list)
        and data["source"] in grant["sources"],
        "Unauthorized or stale source",
    )
    text = data["text"]
    require(
        len(text) <= 2000
        and not re.search(
            r"(?i)(?:bearer\s+|://\S+:\S+@|\S+@\S+\.|(?:password|token|secret)\s*[:=])", text
        ),
        "Remove sensitive details",
    )
    source = name(data["source"]) + "/"
    event = source + name(data["id"])
    observations = rev.setdefault("observations", {})
    if event in observations:
        require(observations[event]["hash"] == stamp([kind, data]), "Event identity conflict")
        return {"duplicate": True}
    previous = data.get("supersedes", [])
    require(
        isinstance(previous, list) and (not previous or kind == "reflect"),
        "Reports cannot retire observations",
    )
    for item in previous:
        old = observations[source + name(item)]
        require(
            old["kind"] == "reflect" and old["project"] == data["project"] and not old.get("retired"),
            "Review conflicting corrections",
        )
        old["retired"] = event
    observations[event] = dict(project=data["project"], text=text, kind=kind, hash=stamp([kind, data]))
    return {
        "recorded": event,
        "next": "reproduce" if kind == "triage" else "compare against owner decisions",
    }


def recall(home, rev):
    policy = load(home / "policy.json")
    grant = policy.get("imports", {})
    if policy.get("revision") != rev["revision"] or not isinstance(grant.get("sources"), list):
        grant = {}
    groups = {}
    retired = []
    for event, item in rev.get("observations", {}).items():
        if item["project"] != grant.get("project") or event.split("/")[0] not in grant.get(
            "sources", []
        ):
            continue
        if item.get("retired"):
            retired.append(event)
            continue
        kind = item["kind"]
        key = (kind, " ".join(item["text"].casefold().split()))
        group = groups.setdefault(
            key,
            dict(text=item["text"], sources=[], next="reproduce" if kind == "triage" else "reconcile"),
        )
        group["sources"].append(event)
    return dict(
        corrections=[g for (k, _), g in groups.items() if k == "reflect"],
        reports=[g for (k, _), g in groups.items() if k == "triage"],
        superseded=retired,
    )
