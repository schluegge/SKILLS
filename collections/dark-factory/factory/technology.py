"""Public registry observations, local inventory and reversible tool selection."""

import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

from . import harness
from .core import fields, latest, load, now, require, write

RUNTIME_SOURCES = {
    "runtime:git": "https://api.github.com/repos/git/git/tags",
    "runtime:python": "https://api.github.com/repos/python/cpython/tags",
    "runtime:bwrap": "https://api.github.com/repos/containers/bubblewrap/releases/latest",
    "runtime:node": "https://nodejs.org/dist/index.json",
    "runtime:npm": "https://registry.npmjs.org/npm/latest",
}


def stable_runtime(key, data):
    if key in {"runtime:python", "runtime:git", "runtime:node"}:
        field = "version" if key == "runtime:node" else "name"
        candidates = [row[field] for row in data]
    else:
        candidates = [data["tag_name" if key == "runtime:bwrap" else "version"]]
    versions = [v.removeprefix("v") for v in candidates if re.fullmatch(r"v?\d+\.\d+\.\d+", v)]
    require(versions, "No stable upstream version found")
    return max(versions, key=lambda version: tuple(map(int, version.split("."))))


def stamp(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def inventory(home, profiles, *, runtimes=True):
    base = harness.tools(home)
    probes = load(home / "readiness.json")["checks"] if (home / "readiness.json").exists() else {}
    rows = {}

    def add(key, pin, actual, probe):
        rows[key] = {
            "pinned": pin,
            "installed": actual,
            "functional": probes.get(probe, {}).get("ok"),
            "supported": "unassessed",
            "competitive": "unassessed",
            "necessary": "unassessed",
        }

    locks = base / "requirements.lock"
    installed = {}
    for f in base.glob("lib/python*/site-packages/*.dist-info"):
        dist, sep, ver = f.name[:-10].rpartition("-")
        if sep:
            installed[dist.lower().replace("_", "-")] = ver
    tests = {
        "ast-grep-cli": "ast-grep",
        "basedpyright": "python-types",
        "pytest": "python-test",
        "ruff": "python-lint",
        "detect-secrets": "secrets",  # pragma: allowlist secret
        "pip-audit": "python-audit",
    }
    for line in (
        locks.read_text() if locks.exists() else harness.asset("requirements.lock").decode()
    ).splitlines():
        if "==" in line:
            pkg, ver = line.split("==", 1)
            add("pypi:" + pkg, ver, installed.get(pkg), tests.get(pkg))
    if "node" in profiles:
        manifest = base / "node/package.json"
        packages = load(manifest) if manifest.exists() else json.loads(harness.asset("package.json"))
        for pkg, ver in packages["dependencies"].items():
            f = base / "node/node_modules" / pkg / "package.json"
            add(
                "npm:" + pkg,
                ver,
                load(f)["version"] if f.is_file() else None,
                {
                    "@biomejs/biome": "biome",
                    "typescript": "typescript",
                    "typescript-language-server": "node-lsp",
                }.get(pkg),
            )
    for command in (
        (["git", "python", "bwrap"] + (["node", "npm"] if "node" in profiles else []))
        if runtimes
        else []
    ):
        path = shutil.which(command, path=harness.toolpath(home))
        version = None
        if path:
            try:
                result = subprocess.run(
                    [path, "--version"], capture_output=True, timeout=4, text=True, check=True
                )
                match = re.search(r"\d+\.\d+\.\d+\S*", result.stdout)
                if match:
                    version = match.group()
            except (OSError, subprocess.SubprocessError):
                pass
        add(
            "runtime:" + command,
            None,
            version,
            {"bwrap": "sandbox", "python": "python-test"}.get(command, command),
        )
        rows["runtime:" + command]["path"] = path
    for spec in (harness.adapter(home) or {}).get("releases", []):
        fields(spec, "registry", "package")
        add(
            spec["registry"] + ":" + spec["package"],
            spec.get("pinned"),
            spec.get("installed"),
            spec.get("probe"),
        )
    return rows


def package_digest(base, profiles):
    """Cover package code and executables even when a local edit preserves version metadata."""
    roots = [base / "bin", *base.glob("lib/python*/site-packages")]
    if "node" in profiles:
        roots.append(base / "node/node_modules")
    entries = {}

    def visit(directory):
        with os.scandir(directory) as children:
            for child in children:
                path = Path(child.path)
                if child.is_dir(follow_symlinks=False):
                    visit(path)
                    continue
                # Python launchers and npm bins use file links. Never follow directory links.
                require(child.is_file(), f"Unsupported package entry: {path.name}")
                link = os.readlink(path) if child.is_symlink() else None
                with path.open("rb") as stream:
                    entries[str(path.relative_to(base))] = [
                        link,
                        os.fstat(stream.fileno()).st_mode,
                        hashlib.file_digest(stream, "sha256").hexdigest(),
                    ]

    for root in roots:
        require(not root.is_symlink(), "Unsupported package directory link")
        if root.is_dir():
            visit(root)
    return stamp(entries)


def fingerprint(home, profiles):
    base = harness.tools(home)
    runtime = {}
    commands = ["python", "git", "bwrap", "ruff", "basedpyright", "detect-secrets-hook", "pytest"]
    if "node" in profiles:
        commands += ["node", "biome", "tsc", "typescript-language-server"]
    for cmd in (harness.adapter(home) or {}).get("checks", []):
        commands.append(cmd[0])
    for cmd in commands:
        resolved = shutil.which(cmd, path=harness.toolpath(home))
        if resolved:
            path = Path(resolved).resolve()
            with path.open("rb") as file:
                runtime[cmd] = [str(path), hashlib.file_digest(file, "sha256").hexdigest()]
    for path in [
        base / "requirements.lock",
        base / "node/package.json",
        base / "pyvenv.cfg",
        base / "node/package-lock.json",
        home / "hooks/check.py",
        home / "hooks/pre-push",
        home / "adapter.json",
    ]:
        if path.is_file():
            key = str(path.relative_to(home)) if path.parent in (home / "hooks", home) else str(path)
            data = path.read_bytes()
            if path == home / "hooks/pre-push":
                data = data.replace(str(home / "hooks").encode(), b"<hooks>")
            runtime[key] = hashlib.sha256(data).hexdigest()
    versions = {
        k: (v["installed"], v["pinned"]) for k, v in inventory(home, profiles, runtimes=False).items()
    }
    return stamp([profiles, runtime, versions, package_digest(base, profiles)])


def lookup(key):
    family, pkg = key.split(":", 1)
    require(
        re.fullmatch(r"@?[A-Za-z0-9][\w.-]*(?:/[A-Za-z0-9][\w.-]*)?", pkg),
        "Invalid public registry name",
    )
    url = (
        RUNTIME_SOURCES.get(key)
        or {
            "pypi": f"https://pypi.org/pypi/{pkg}/json",
            "npm": f"https://registry.npmjs.org/{pkg}/latest",
            "github": f"https://api.github.com/repos/{pkg}/releases/latest",
        }[family]
    )
    with urllib.request.urlopen(url, timeout=8) as response:
        data = json.loads(response.read(12_000_000))
    version = (
        stable_runtime(key, data)
        if key in RUNTIME_SOURCES
        else data["info"]["version"]
        if family == "pypi"
        else data["version" if family == "npm" else "tag_name"]
    )
    return {"stable": version, "source": url, "checked": now(), "error": None}


def due(row, hours=24):
    try:
        age = (datetime.fromisoformat(now()) - datetime.fromisoformat(row["checked"])).total_seconds()
    except (ValueError, KeyError, TypeError):
        return True
    return not 0 <= age < hours * 3600


def freshness(home, profiles, offline=False, force=False):
    path = home / "registries.json"
    cache = load(path) if path.exists() else {}
    rows = inventory(home, profiles)

    # Only the distributed public dependencies and explicitly declared public adapters may leave the host.
    public = {
        "pypi:" + line.split("==")[0]
        for line in harness.asset("requirements.lock").decode().splitlines()
        if "==" in line
    }
    public.update(RUNTIME_SOURCES)
    public.update("npm:" + pkg for pkg in json.loads(harness.asset("package.json"))["dependencies"])
    public.update(
        s["registry"] + ":" + s["package"] for s in (harness.adapter(home) or {}).get("releases", [])
    )

    def refresh(key):
        if key not in public:
            return key, {"untracked": True}
        prior = cache.get(key, {})
        if offline or (not force and not due(prior) and not prior.get("error")):
            return key, prior
        try:
            return key, lookup(key)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return key, {**prior, "error": str(exc), "attempted": now()}

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        observed = dict(pool.map(refresh, rows))
    if not offline:
        write(path, {**cache, **observed})
    for key, row in rows.items():
        obs = observed[key]
        row.update(obs)
        row["stale"] = due(obs) or bool(obs.get("error"))
        row["current"] = (
            None if row["stale"] or not row["installed"] else row["installed"] == obs["stable"]
        )
        row["compatible"] = row["installed"] if row["functional"] else None
        row["latest_compatible"] = row["compatible"] if row["current"] else None
    assessment = home / "technology-assessments.json"
    if assessment.is_file():
        for key, item in load(assessment).items():
            if (
                key in rows
                and item.get("installed") == rows[key]["installed"]
                and item.get("stable") == rows[key].get("stable")
                and not due(item, 168)
            ):
                fields(item, "source", "supported", "competitive", "necessary")
                rows[key].update(
                    {
                        k: item[k]
                        for k in ("supported", "competitive", "necessary", "latest_compatible")
                        if k in item
                    }
                )
                rows[key]["assessment_source"] = item["source"]
    return rows


def benchmark(data):
    fields(data, "baseline", "candidate", "benefit", "recovery")
    require(
        data["baseline"] != data["candidate"] and data.get("cases"),
        "Provide different candidates and paired cases",
    )
    seen = set()
    failures = []
    for case in data["cases"]:
        fields(case, "id", "evidence")
        require(
            case["id"] not in seen and all(type(case.get(k)) is bool for k in ("before", "after")),
            "Use distinct paired cases",
        )
        seen.add(case["id"])
        if not case["after"]:
            failures.append(case["id"])
    return {"failures": failures, "eligible": not failures, "comparison": data, "recorded": now()}


def modernize(home, state, args):
    """Only trusted host-provided lock sets are accepted. Never run registry instructions."""
    from . import operations

    rev = latest(state)
    profiles = state["profiles"]
    folder = home / "toolsets"
    folder.mkdir(exist_ok=True)
    pointer = folder / "active.json"
    prior = harness.tools(home)
    current = fingerprint(home, profiles)
    staged = folder / "staged.json"
    if args.operation == "stage":
        require(args.locks and args.locks.is_dir(), "Provide a trusted directory of reviewed lockfiles")
        target = Path(tempfile.mkdtemp(dir=folder))
        harness.install(home, profiles, destination=target, locks=args.locks)
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp)
            write(probe / "toolsets/active.json", {"path": str(target)})
            if harness.adapter(home):
                write(probe / "adapter.json", harness.adapter(home))
            report = harness.preflight(probe, profiles, offline=True)
            require(not report["blocked"], f"Rejected toolchain: {report['blocked']}")
            candidate = fingerprint(probe, profiles)
        doc = {
            "path": str(target),
            "baseline": current,
            "candidate": candidate,
            "revision": rev["revision"],
        }
        write(staged, doc)
        return doc
    if args.operation == "promote":
        doc = load(staged)
        require(
            doc["revision"] == rev["revision"] and doc["baseline"] == current,
            "Restage against current environment",
        )
        match = rev.get("benchmark", {})
        comparison = match.get("comparison", {})
        require(
            match.get("eligible")
            and all(comparison.get(k) == doc[k] for k in ("baseline", "candidate")),
            "Benchmark the staged candidate first",
        )
        target = Path(doc["path"])
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp)
            write(probe / "toolsets/active.json", {"path": str(target)})
            if harness.adapter(home):
                write(probe / "adapter.json", harness.adapter(home))
            require(fingerprint(probe, profiles) == doc["candidate"], "Staged tools changed")
    else:
        require(pointer.exists(), "No previous environment")
        target = Path(load(pointer)["previous"])
    require(target.is_dir() and target != prior, "Unavailable or already active")
    saved = load(pointer) if pointer.exists() else None
    write(pointer, {"path": str(target), "previous": str(prior)})
    try:
        operations.configure_hooks(home)
        if args.operation == "promote":
            operations.verify(home, state)
    except BaseException:
        if saved:
            write(pointer, saved)
        else:
            pointer.unlink()
        operations.configure_hooks(home)
        raise
    if args.operation == "promote":
        staged.unlink()
    return {"active": str(target), "previous": str(prior), "verified": bool(rev.get("verified"))}
