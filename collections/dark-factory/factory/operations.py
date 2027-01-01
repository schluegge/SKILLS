"""Host-side control, local promotion and recovery. No provider credentials in project."""

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import assurance, memory, technology, vendor
from .core import execute, fields, git, head, latest, load, now, require, summary, write
from .harness import adapter, asset, preflight, toolpath, tools


def init_repo(home, state):
    project = home / "project"
    project.mkdir(mode=0o700)
    for folder in (
        "specifications",
        "architecture",
        "research",
        "automation",
        ".github/workflows",
        "src",
        "tests",
    ):
        (project / folder).mkdir(parents=True)
    (project / ".gitignore").write_text(
        ".env*\n*.pem\n*.key\n*.pfx\nnode_modules/\n.venv/\n__pycache__/\n.pytest_cache/\n.ruff_cache/\ndist/\ntarget/\n"
    )
    memory.sync(home, latest(state))
    for file in ("check.py", "requirements.lock"):
        (project / "automation" / file).write_bytes(asset(file))
    ci = asset("ci.yml").decode()
    if "node" in state["profiles"]:
        for file in ("package.json", "package-lock.json"):
            (project / "automation" / file).write_bytes(asset(file))
        ci = ci.replace(
            "      - run: python -I",
            """      - uses: actions/setup-node@v4
        with:
          node-version: '24'
      - run: npm ci --prefix automation --ignore-scripts && echo "$PWD/automation/node_modules/.bin" >> "$GITHUB_PATH"
      - run: python -I""",
        )
        ci += "      - run: node --test\n"
    if "python" in state["profiles"]:
        ci += "      - run: basedpyright src && python -m pytest -q\n"
    (project / ".github/workflows/checks.yml").write_text(ci)
    git(home, "init", "-b", "goal-1")
    git(home, "config", "user.name", "Dark Factory")
    git(home, "config", "user.email", "factory@localhost")
    git(home, "config", "commit.gpgSign", "false")
    git(home, "config", "core.hooksPath", str(home / "hooks"))
    git(home, "add", "-A")
    git(home, "commit", "-m", "Initialize the project and acceptance brief")
    configure_hooks(home)
    write(home / "policy.json", {"revision": 1, "allow_release": False, "checks": []})


def configure_hooks(home):
    hooks = home / "hooks"
    hooks.mkdir(exist_ok=True)
    engine = hooks / "check.py"
    engine.write_bytes(asset("check.py"))
    for hook, mode in {
        "pre-commit": "staged",
        "post-commit": "log",
        "commit-msg": "message",
        "pre-push": "all",
    }.items():
        path = hooks / hook
        path.write_text(
            "#!/bin/sh\nexport PYTHONDONTWRITEBYTECODE=1\nexport PATH="
            + shlex.quote(toolpath(home))
            + "\nexec "
            + shlex.join([sys.executable, "-I", str(engine), mode])
            + ' "$@"\n'
        )
        path.chmod(0o700)


def clean(home, rev):
    require(
        git(home, "branch", "--show-current") == f"goal-{rev['revision']}", "Unexpected project branch"
    )
    require(not git(home, "status", "--porcelain"), "Save or reconcile pending changes")
    require(not memory.drift(home, rev), "Reconcile stale guidance before continuing")
    brief = load(home / "project/specifications/goal.json")
    require(
        brief == {k: rev[k] for k in ("goal", "revision", "needs")}, "Goal and working tree disagree"
    )


def sandbox(home, root, argv, stdin="", write_access=False):
    require(
        isinstance(argv, list) and argv and all(isinstance(s, str) for s in argv),
        "Commands must be arrays of strings",
    )
    require(shutil.which("bwrap"), "No isolated verifier on this host")
    cmd = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/usr",
        "/usr",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/home/runner",
    ]
    for folder in ("/bin", "/sbin", "/lib", "/lib64"):
        if Path(folder).is_symlink():
            cmd += ["--symlink", os.readlink(folder), folder]
        elif Path(folder).is_dir():
            cmd += ["--ro-bind", folder, folder]
    base = tools(home)
    allowed = [base, Path(sys.base_prefix).resolve()]
    if node := shutil.which("node"):
        allowed.append(Path(node).resolve().parent.parent)
    for folder in dict.fromkeys(allowed):
        if folder.is_dir() and not folder.is_relative_to("/usr"):
            require(folder != Path("/") and not home.is_relative_to(folder), "Unsafe runtime path")
            cmd += ["--ro-bind", str(folder), str(folder)]
    cmd += ["--bind" if write_access else "--ro-bind", str(root), "/work"]
    if (root / ".git").is_dir():
        cmd += ["--tmpfs", "/work/.git", "--remount-ro", "/work/.git"]
    cmd += [
        "--chdir",
        "/work",
        "--clearenv",
        "--setenv",
        "HOME",
        "/home/runner",
        "--setenv",
        "PYTHONDONTWRITEBYTECODE",
        "1",
        "--setenv",
        "PATH",
        toolpath(home),
        "--",
        *argv,
    ]
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        p = subprocess.run(
            cmd, input=stdin.encode(), stdout=output, stderr=errors, check=False, timeout=60
        )
        require(
            output.seek(0, 2) <= 1_000_000 and errors.seek(0, 2) <= 1_000_000,
            "Command exceeded output budget",
        )
        output.seek(0)
        errors.seek(0)
        return (
            p.returncode,
            output.read().decode(errors="surrogateescape"),
            errors.read().decode(errors="surrogateescape"),
        )


def export(home, folder):
    """Export the exact indexed regular files without Git filters or ignored files."""
    listing = execute(["git", "ls-files", "-s", "-z"], home / "project")
    for item in listing.split(b"\0"):
        if not item:
            continue
        meta, filename = item.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        require(
            mode in ("100644", "100755") and stage == "0",
            "Materialize submodules or symlinks before release",
        )
        path = folder / filename.decode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(execute(["git", "cat-file", "blob", oid], home / "project"))
        path.chmod(0o755 if mode == "100755" else 0o644)


def digest(tree):
    files = {}
    for f in sorted(tree.rglob("*")):
        require(not f.is_symlink(), "Unexpected link in release")
        if f.is_file():
            files[str(f.relative_to(tree))] = [
                f.stat().st_mode,
                hashlib.sha256(f.read_bytes()).hexdigest(),
            ]
    require(files, "Empty release")
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def run_checks(home, folder, policy):
    passed = []
    for check in policy["checks"]:
        code, out, _err = sandbox(home, folder, check["command"], check.get("stdin", ""))
        require(
            code == check.get("exit", 0) and out == check["stdout"],
            f"Acceptance check failed: {check['name']}",
        )
        passed.append(check["name"])
    from . import journeys

    bad = journeys.failures(home, folder, policy)
    require(not bad, f"Failed journeys {bad}")
    return passed + [c["id"] for c in policy.get("journeys", [])]


def approval(home, rev):
    raw = (home / "policy.json").read_bytes()
    policy = json.loads(raw)
    require(policy.get("revision") == rev["revision"], "Refresh protected checks for this revision")
    checks = policy.get("checks")
    require(isinstance(checks, list) and checks, "Provide protected acceptance checks")
    tested = set()
    for check in checks:
        fields(check, "name")
        require(
            isinstance(check.get("command"), list)
            and isinstance(check.get("stdout"), str)
            and isinstance(check.get("covers"), list),
            "Provide command, exact stdout and covered requirements",
        )
        tested.update(check["covers"])
    require(tested == set(rev["needs"]), "Cover every current requirement")
    for record in rev["records"].values():
        if record["kind"] != "choice" or record["status"] != "active":
            continue
        required = record["payload"]["review"].get("change_check")
        if required:
            matches = [c for c in checks if c["name"] == required]
            require(
                len(matches) == 1
                and set(record["needs"]).issubset(matches[0]["covers"])
                and matches[0]["covers"],
                f"Include a protected check for later changes: {required}",
            )
    from . import journeys

    journeys.validate(rev, policy)
    assurance.validate(rev, policy, complete=True)
    return policy, hashlib.sha256(
        raw
        + b"\0"
        + json.dumps([adapter(home), rev.get("rules"), rev.get("feature-map")], sort_keys=True).encode()
    ).hexdigest()


def verify(home, state):
    rev = latest(state)
    clean(home, rev)
    status = summary(state)
    require(
        not status["revalidate"] and not status["open_surveys"],
        "Revalidate affected work and complete research first",
    )
    active = {row["kind"] for row in rev["records"].values() if row["status"] == "active"}
    require(
        {"risk", "intent", "choice", "task", "scenario"} <= active,
        "Need a framed request, assessed choice, risk, scenario and task",
    )
    require(
        any(
            r["status"] == "active" and r["kind"] == "choice" and r["payload"]["mode"] != "no-build"
            for r in rev["records"].values()
        ),
        "This decision calls for no software release",
    )
    memory.check_reviews(rev)
    policy, fingerprint = approval(home, rev)
    environment = technology.fingerprint(home, state["profiles"])
    original = head(home)
    readiness = preflight(home, state["profiles"], offline=True)
    require(not readiness["blocked"], f"Missing checks: {readiness['blocked']}")
    execute([str(home / "hooks/pre-push")], home / "project")
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        tree = Path(tmp)
        export(home, tree)
        vendor.check(tree, rev)
        checks = []
        if "python" in state["profiles"]:
            paths = [
                str(p.relative_to(tree))
                for p in tree.rglob("*.py")
                if p.parent != tree / "automation" and not p.is_relative_to(tree / "vendor")
            ]
            require(paths, "No Python project files")
            checks += [
                ["basedpyright", *paths],
                ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            ]
        if "node" in state["profiles"]:
            require(
                any(
                    p.name.endswith((".test.js", ".test.mjs", ".test.cjs", ".test.ts", ".spec.js"))
                    or "test" in p.parts
                    for p in tree.rglob("*")
                    if p.is_file()
                ),
                "Provide a Node test",
            )
            checks.append(["node", "--test", "--test-reporter=tap"])
            if (tree / "tsconfig.json").exists():
                checks.append(["tsc", "--noEmit"])
        if "adapter" in state["profiles"]:
            extra = adapter(home)
            if extra is None:
                raise ValueError("Restore the missing adapter")
            checks.extend(extra["checks"])
        for cmd in checks:
            code, out, err = sandbox(home, tree, cmd)
            require(code == 0, f"Project checks failed: {(out + err)[-1500:]}")
            if cmd[:2] == ["node", "--test"]:
                require("# tests 0" not in out, "Node did not execute any tests")
        passed = run_checks(home, tree, policy)
        signature = digest(tree)
        from .team import authorize

        authorize(home, rev, state["profiles"], policy, signature)
    clean(home, rev)
    require(head(home) == original, "Source changed during verification")
    result = {
        "revision": rev["revision"],
        "head": original,
        "environment": environment,
        "policy": fingerprint,
        "digest": signature,
        "passed": passed,
        "time": now(),
    }
    require(
        environment == technology.fingerprint(home, state["profiles"]),
        "Tools changed during verification",
    )
    rev["verified"] = result
    return result


def release(home, state):
    rev = latest(state)
    clean(home, rev)
    proof = rev.get("verified", {})
    memory.check_reviews(rev)
    policy, fingerprint = approval(home, rev)
    require(policy.get("allow_release") is True, "Policy has not enabled local release")
    require(
        proof.get("environment") == technology.fingerprint(home, state["profiles"])
        and proof.get("head") == head(home)
        and proof.get("policy") == fingerprint
        and proof.get("revision") == rev["revision"],
        "No current verification for this revision, commit and policy",
    )
    from .landing import target_gate

    target_gate(home, policy, proof)
    folder = Path(tempfile.mkdtemp(dir=home, prefix="release-"))
    export(home, folder)
    require(digest(folder) == proof["digest"], "Candidate changed")
    run_checks(home, folder, policy)
    clean(home, rev)
    require(
        proof["head"] == head(home)
        and approval(home, rev)[1] == fingerprint
        and proof["environment"] == technology.fingerprint(home, state["profiles"]),
        "Candidate or permissions changed",
    )
    state.setdefault("releases", {})[folder.name] = {"proof": proof, "policy": policy}
    return activate(home, state, folder.name)


def activate(home, state, key):
    info = state["releases"][key]
    folder = home / key
    require(digest(folder) == info["proof"]["digest"], "Release content changed")
    current = state.get("live")

    def switch(target):
        pending = home / ".pending"
        pending.unlink(missing_ok=True)
        pending.symlink_to(target, target_is_directory=True)
        pending.replace(home / "live")

    switch(key)
    try:
        run_checks(home, folder, info["policy"])
    except Exception:
        if current:
            switch(current)
        else:
            (home / "live").unlink()
        raise
    state.update(previous=current, live=key)
    return {"live": key, "previous": current, "target": "local", "revision": info["proof"]["revision"]}


def rollback(home, state, args):
    require(args.confirmed, "Confirm local rollback")
    previous = state.get("previous")
    require(previous, "No previous release")
    return activate(home, state, previous)


def compare(home, reference, original, candidate, cases):
    """Run paired black-box fixtures. No reference paths in the target sandbox."""
    root = reference.resolve(strict=True)
    require(
        root.is_dir() and not home.is_relative_to(root) and root != (home / "project"),
        "Expected a separate reference directory",
    )
    rows = load(cases)
    require(
        isinstance(rows, list) and rows, "Provide a nonempty array of input strings or input/exit cases"
    )
    failures = []
    for i, case in enumerate(rows):
        if isinstance(case, str):
            case = {"stdin": case}
        require(
            isinstance(case, dict) and isinstance(case.get("stdin"), str),
            "Each case needs string stdin",
        )
        a = sandbox(home, root, original, case["stdin"])
        b = sandbox(home, home / "project", candidate, case["stdin"])
        if (
            a[0] != case.get("exit", 0)
            or a[:2] != b[:2]
            or (case.get("compare_stderr") and a[2] != b[2])
        ):
            failures.append(
                {
                    "index": i,
                    "reference_exit": a[0],
                    "candidate_exit": b[0],
                    "same_stdout": a[1] == b[1],
                }
            )
    return {"equivalent": not failures, "cases": len(rows), "differences": failures}


def health(home, state):
    live = state.get("live")
    require(live, "No live local release")
    folder = home / live
    require(
        (home / "live").is_symlink() and (home / "live").resolve() == folder, "Unexpected live target"
    )
    entry = state["releases"][live]
    require(digest(folder) == entry["proof"]["digest"], "Deployed files differ from verification")
    checks = run_checks(home, folder, entry["policy"])
    return {
        "live": live,
        "revision": entry["proof"]["revision"],
        "current_goal": latest(state)["revision"],
        "passed": checks,
    }
