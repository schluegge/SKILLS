"""Test deterministic merge objects without granting builders the integration ref."""

import copy
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from . import harness, memory, operations, technology
from .core import execute, git, head, latest, load, require, write


def merge(home, base, commits):
    candidate = base
    for commit in commits:
        if candidate == commit:
            continue
        tree = git(home, "merge-tree", "--write-tree", candidate, commit).splitlines()[0]
        # Fixed input dates make the same batch addressable by independent platform runners.
        dates = [int(git(home, "show", "-s", "--format=%ct", ref)) for ref in (candidate, commit)]
        date = f"@{max(dates) + 1} +0000"
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        candidate = subprocess.run(
            ["git", "commit-tree", tree, "-p", candidate, "-p", commit, "-m", "Verify candidate batch"],
            cwd=home / "project",
            env=env,
            capture_output=True,
            check=True,
            text=True,
            timeout=30,
        ).stdout.strip()
    return candidate


def target_gate(home, policy, proof):
    targets = policy.get("targets", ["linux"])
    require(isinstance(targets, list) and "linux" in targets, "Declare the controller's Linux checks")
    for target in targets:
        if target == "linux":
            continue
        path = home / "target-results.json"
        records = load(path) if path.is_file() else {}
        item = records.get(proof["head"], {}).get(target, {})
        require(
            item.get("passed") is True
            and all(item.get(k) == proof[k] for k in ("digest", "policy", "revision"))
            and item.get("source"),
            f"Missing independent {target} result for {proof['head']}",
        )


def check_candidate(home, state, commit):
    """Use a private clone with fresh hooks and the same toolchain and protected policy."""
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        isolated = Path(tmp)
        execute(
            ["git", "clone", "--quiet", "--no-checkout", "--local", str(home / "project"), "project"],
            isolated,
        )
        git(isolated, "update-ref", "refs/heads/candidate", commit)
        git(isolated, "symbolic-ref", "HEAD", f"refs/heads/goal-{latest(state)['revision']}")
        git(isolated, "update-ref", "HEAD", commit)
        git(isolated, "read-tree", commit)
        operations.export(isolated, isolated / "project")
        write(isolated / "toolsets/active.json", {"path": str(harness.tools(home))})
        for filename in ("adapter.json", "policy.json"):
            if (home / filename).is_file():
                (isolated / filename).write_bytes((home / filename).read_bytes())
        operations.configure_hooks(isolated)
        return operations.verify(isolated, copy.deepcopy(state))


def queue(home, state, commits, land=False):
    rev = latest(state)
    memory.check_choices(rev)
    operations.clean(home, rev)
    policy, signature = operations.approval(home, rev)
    require(
        not land or policy.get("allow_integration") is True, "Policy has not enabled local integration"
    )
    require(
        1 <= len(commits) <= 3 and len(set(commits)) == len(commits),
        "Queue one to three distinct changes",
    )
    for commit in commits:
        require(
            re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit)
            and git(home, "rev-parse", "--verify", commit + "^{commit}") == commit,
            "Use full commit IDs",
        )
    ref = f"refs/factory/integration/{rev['revision']}"
    old = git(home, "for-each-ref", "--format=%(objectname)", ref)
    original = head(home)
    base = old or original
    if old:
        git(home, "merge-base", "--is-ancestor", original, old)
    for commit in commits:
        git(home, "merge-base", "--is-ancestor", original, commit)
    environment = technology.fingerprint(home, state["profiles"])
    cache = rev.setdefault("queue_cache", {})
    report = {"passed": [], "rejected": [], "batches": [], "landed": False}

    def attempt(items):
        nonlocal base
        start = time.monotonic()
        entry = {"changes": items, "base": base}
        report["batches"].append(entry)
        try:
            candidate = merge(home, base, items)
            entry["head"] = candidate
            key = technology.stamp(
                [
                    candidate,
                    base,
                    signature,
                    environment,
                    rev["revision"],
                    rev["records"],
                    rev.get("team"),
                ]
            )
            entry["cached"] = key in cache
            if key not in cache:
                proof = check_candidate(home, state, candidate)
                require(
                    proof["head"] == candidate
                    and proof["policy"] == signature
                    and proof["environment"] == environment,
                    "Verification inputs changed",
                )
                cache[key] = proof
            entry["digest"] = cache[key]["digest"]
            target_gate(home, policy, cache[key])
        except (ValueError, subprocess.SubprocessError) as error:
            entry["failure"] = str(error)[:350]
            if len(items) == 1:
                report["rejected"].extend(items)
            else:
                mid = len(items) // 2
                attempt(items[:mid])
                attempt(items[mid:])
        else:
            report["passed"].extend(items)
            base = candidate
        finally:
            entry["seconds"] = time.monotonic() - start

    attempt(commits)
    report["candidate"] = base
    if land and report["passed"]:
        memory.check_choices(rev)
        require(
            head(home) == original
            and operations.approval(home, rev)[1] == signature
            and technology.fingerprint(home, state["profiles"]) == environment,
            "Inputs changed before integration",
        )
        git(home, "update-ref", ref, base, old or "0" * len(base))
        report.update(landed=True, ref=ref)
    return report
