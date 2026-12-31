"""Private inventory and provenance-aware research."""

import ast
import hashlib
import json
import os
import re
import stat
import subprocess
from collections import Counter
from pathlib import Path

from .core import fields, invalidate, load, name, now, record, require, write
from .memory import validate_review


def excavate(path):
    root = Path(path).resolve(strict=True)
    require(root.is_dir(), "Expected a source directory")
    ignored = {
        ".git",
        ".hg",
        "node_modules",
        ".venv",
        "venv",
        "dist",
        "target",
        "__pycache__",
        ".factory",
        ".ssh",
        ".aws",
        ".gnupg",
    }
    files = {}
    languages = Counter()
    for folder, dirs, items in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in ignored and not (Path(folder) / d).is_symlink())
        for item in sorted(items):
            path = Path(folder) / item
            if item.startswith(".env") or path.suffix in {".pem", ".key", ".pfx"} or path.is_symlink():
                continue
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                continue
            languages[path.suffix or "no extension"] += 1
            entry: dict[str, object] = {"bytes": info.st_size}
            files[str(path.relative_to(root))] = entry
            if info.st_size <= 1_000_000:
                data = path.read_bytes()
                entry["sha256"] = hashlib.sha256(data).hexdigest()
                if path.suffix == ".py":
                    try:
                        tree = ast.parse(data)
                        entry["symbols"] = [
                            f"{n.name}@{n.lineno}"
                            for n in tree.body
                            if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                        ]
                    except (ValueError, SyntaxError, RecursionError):
                        entry["parse"] = "incomplete"
    history = []
    if (root / ".git").is_dir() and not (root / ".git").is_symlink():
        result = subprocess.run(
            [
                "git",
                "--no-pager",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.hooksPath=/dev/null",
                "log",
                "--no-show-signature",
                "--no-notes",
                "-30",
                "--format=%H %as",
            ],
            cwd=root,
            env={
                "PATH": os.environ["PATH"],
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_NO_LAZY_FETCH": "1",
            },
            capture_output=True,
            check=False,
            timeout=10,
        )
        if result.returncode == 0:
            history = result.stdout.decode(errors="replace").splitlines()
    return {
        "files": files,
        "types": dict(languages),
        "recent_commits": history,
        "scope": "Inventory only. Symlinks, common secrets, caches and nonregular files omitted. Content digest up to 1 MB.",
    }


def scout(rev, args, doc):
    fields(doc, "provider", "query")
    hits = doc.get("hits")
    require(isinstance(hits, list), "Provide a hits array, including duplicates")
    for hit in hits:
        fields(hit, "repo")
    data = {
        "provider": doc["provider"],
        "query": doc["query"],
        "hits": hits,
        "coverage": doc.get("coverage", "supplied page only"),
        "captured": now(),
        "assessed": False,
    }
    result = record(rev, args, "survey", doc["query"], data)
    return {**result, "hits": len(hits), "coverage": data["coverage"]}


def assess(rev, args):
    entry = rev["records"].get(args.key)
    require(
        entry and entry["kind"] == "survey" and entry["status"] != "retired", "No such current survey"
    )
    data = entry["payload"]
    rows = load(args.file)
    require(
        isinstance(rows, list) and len(rows) == len(data["hits"]), "Account for every search result"
    )
    indexed = {}
    for row in rows:
        fields(row, "reason")
        index = row.get("index")
        require(
            type(index) is int and 0 <= index < len(rows) and index not in indexed,
            "Use every hit index exactly once",
        )
        require(
            data["hits"][index]["repo"] != "unparsed",
            "Unrecognized result. Inspect the raw page and reimport it with scout before retiring this record.",
        )
        require(type(row.get("relevant")) is bool, "Provide boolean relevance")
        if row["relevant"]:
            fields(row, "source", "symbol", "tests", "issues", "finding", "license")
            require(
                "readme" not in row["source"].lower().split("/")[-1], "Inspect implementation source"
            )
        else:
            require(
                row.get("basis") in [None, "scope", "duplicate", "unrelated"],
                "License cannot exclude research",
            )
            reason = row["reason"].lower()
            require(
                not any(
                    term in reason
                    for term in ("license", "licence", "copyright", "copyleft", "gpl", "proprietary")
                ),
                "Give a technical relevance reason independent of rights",
            )
        indexed[index] = row
    require(
        all(x in rev["needs"] for x in entry["needs"]),
        "Rescope this survey before reusing its evidence",
    )
    if data["assessed"]:
        rev["events"].append({"key": args.key, "time": now(), "previous_assessment": data["reviews"]})
        invalidate(rev, args.key)
    data.update(assessed=True, reviews=[indexed[i] for i in range(len(rows))])
    entry.update(status="active", revision=rev["revision"])
    return {"accounted": len(indexed), "relevant": sum(x["relevant"] for x in rows)}


def choose(rev, args):
    decision = load(args.file)
    fields(
        decision,
        "survey",
        "strategy",
        "mode",
        "reason",
        "exit",
        "cost",
        "updates",
        "alternative",
        "origin",
        "evidence",
    )
    mode = decision["mode"]
    require(mode in ("code", "learn", "independent", "service", "no-build"), "Unknown mode")
    entry = rev["records"].get(decision["survey"])
    require(
        entry
        and entry["kind"] == "survey"
        and entry["status"] == "active"
        and entry["payload"]["assessed"],
        "Expected current assessed survey",
    )
    survey = entry["payload"]
    if mode in ("learn", "code", "service") or decision.get("index") is not None:
        i = decision.get("index")
        require(
            type(i) is int and 0 <= i < len(survey["hits"]) and survey["reviews"][i]["relevant"],
            "Expected relevant candidate index",
        )
    if mode in ("code", "service"):
        fields(decision, "permission", "obligations")
        require(
            decision.get("rights_checked") is True, "Resolve reuse rights and record evidence first"
        )
    args.after.extend(validate_review(rev, args.key, decision))
    args.after.append(decision["survey"])
    return record(rev, args, "choice", decision["strategy"], decision)


def evaluate(path):
    def unique_fields(pairs):
        values = dict(pairs)
        require(len(values) == len(pairs), "Duplicate benchmark field")
        return values

    rows = json.loads(Path(path).read_text(), object_pairs_hook=unique_fields)
    require(isinstance(rows, list) and rows, "Expected paired style benchmark results")
    runs = {}
    for r in rows:
        fields(r, "profile", "case")
        group = runs.setdefault(r["profile"], {})
        require(
            r["case"] not in group and type(r.get("passed")) is bool,
            "Duplicate case or missing verdict",
        )
        require(
            all(
                type(r.get(k)) in (int, float) and 0 <= r[k] < float("inf")
                for k in ("cost", "tokens", "seconds", "retries", "regressions")
            ),
            "Need nonnegative full-run metrics",
        )
        group[r["case"]] = r
    base = runs.get("concise")
    if not base or len(runs) < 2 or any(r.keys() != base.keys() for r in runs.values()):
        raise ValueError("Pair identical cases against concise")
    scores = {}
    for profile, group in runs.items():
        scores[profile] = {
            k: sum(r[k] for r in group.values())
            for k in ("passed", "cost", "tokens", "seconds", "retries", "regressions")
        }
        scores[profile]["eligible"] = all(
            (not base[c]["passed"] or r["passed"]) and r["regressions"] <= base[c]["regressions"]
            for c, r in group.items()
        )
    best = min(
        (k for k in scores if scores[k]["eligible"]), key=lambda k: (scores[k]["cost"], k != "concise")
    )
    return {
        "scores": scores,
        "lowest_cost_without_regression": best,
        "pairs": len(base),
        "automatic_style_change": False,
    }


def candidates(bundle):
    """Preserve provider order, duplicate hits, and links to unparsed source content."""
    tool = bundle["tool"]
    if tool == "query-docs":
        return None
    hits = []
    for page, block in enumerate(bundle["result"]["content"]):
        text = block.get("text", "")
        if tool == "searchGitHub":
            # Never drop a block from a changed provider format.
            if text.startswith("No results found"):
                continue
            tags = dict(re.findall(r"^(Repository|Path|URL|License): (.+)$", text, re.M))
            hits.append(
                {
                    "repo": tags.get("Repository", "unparsed"),
                    "path": tags.get("Path"),
                    "url": tags.get("URL"),
                    "license": tags.get("License", "unknown"),
                    "page": page,
                }
            )
        else:
            regex = {
                "find_awesome_section": r"\*\*Repository\*\*: `([^`]+)`",
                "get_awesome_items": r"\*\*URL\*\*: (\S+)",
                "resolve-library-id": r"Context7-compatible library ID: (\S+)",
            }[tool]
            entries = re.findall(regex, text)
            if not entries and not text.startswith(
                ("No items found", "No results found", "No libraries found")
            ):
                entries = ["unparsed"]
            hits.extend({"repo": item, "page": page} for item in entries)
    return hits


def audit(home, rev, args):
    """Persist raw provider responses outside the builder's repository."""
    from .providers import call_tool

    output = home / "queries" / (name(args.key) + ".json")
    require(not output.exists() and args.key not in rev["records"], "Use a new query key")
    bundle = call_tool(args.provider, args.tool, json.loads(args.arguments))
    write(output, bundle)
    hits = candidates(bundle)
    if hits is None:
        return {"saved": str(output), "result": bundle["result"]}
    report = scout(
        rev,
        args,
        {
            "provider": args.provider,
            "query": args.arguments,
            "hits": hits,
            "coverage": f"{args.tool} returned page, raw evidence in queries/{args.key}.json",
        },
    )
    return {**report, "saved": str(output), "candidates": hits}
