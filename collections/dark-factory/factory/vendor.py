"""Deterministic selective vendoring from a local Git object database."""

import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

from .core import name, record, require


def source_git(path, *args):
    require((path / ".git").exists(), "Provide an authorized local Git checkout")
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_ALLOW_PROTOCOL": "",
    }
    return subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "--literal-pathspecs",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "core.fsmonitor=false",
            *args,
        ],
        cwd=path,
        env=env,
        stderr=subprocess.PIPE,
        timeout=30,
    )


def entries(source, commit, paths):
    require(re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit), "Require a full immutable commit id")
    require(source_git(source, "cat-file", "-t", commit).strip() == b"commit", "Expected a Git commit")
    require(
        isinstance(paths, list) and paths and len(set(paths)) == len(paths),
        "Provide distinct explicit files, including required notices",
    )
    for item in paths:
        path = Path(item)
        require(
            not path.is_absolute()
            and path.as_posix() == item
            and path.parts
            and not any(s.startswith(".") for s in path.parts)
            and path.suffix not in {".pem", ".key", ".pfx"}
            and "\\" not in item,
            "Unsafe vendor path",
        )
    data = source_git(source, "ls-tree", "-z", commit, "--", *paths)
    result = {}
    for line in data.split(b"\0"):
        if line:
            meta, filename = line.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            require(
                kind == "blob" and mode in {"100644", "100755"}, "Only regular files can be imported"
            )
            result[filename.decode()] = oid
    return result


def files(root):
    require(not root.is_symlink() and root.is_dir(), "Missing or linked vendor directory")
    result = {}
    for path in root.rglob("*"):
        require(
            not path.is_symlink() and (path.is_dir() or path.is_file()),
            "Linked or special file in vendor directory",
        )
        if path.is_file():
            result[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def receipt(key):
    return name("vendor." + name(key))


def capture(home, rev, args):
    key = receipt(args.key)
    choice = rev["records"].get(args.key)
    require(
        choice and choice["kind"] == "choice" and choice["status"] == "active",
        "Select an active reuse decision",
    )
    data = choice["payload"]
    require(
        data["mode"] == "code" and data.get("rights_checked") is True and data.get("permission"),
        "Require a documented right to import code",
    )
    commit = data.get("source_commit", "")
    paths = data.get("files", [])
    objects = entries(args.source, commit, paths)
    require(
        set(paths) == set(objects),
        "Incomplete snapshot. Check selected paths at the approved revision.",
    )
    folder = home / "project/vendor"
    require(not folder.is_symlink(), "Unsafe vendor root")
    folder.mkdir(exist_ok=True)
    target = folder / args.key
    old = rev["records"].get(key)
    require(not old or old["kind"] == "snapshot", "Receipt key already used")
    if target.exists() or target.is_symlink():
        require(
            old and files(target) == old["payload"]["hashes"],
            "Local edits or unmanaged destination. Preserve them first.",
        )
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        stage = Path(tmp) / "candidate"
        for filename, oid in objects.items():
            dest = stage / filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(source_git(args.source, "cat-file", "blob", oid))
        hashes = files(stage)
        payload = {
            "origin": data["origin"],
            "commit": commit,
            "objects": objects,
            "hashes": hashes,
            "choice": args.key,
        }
        record(
            rev,
            SimpleNamespace(key=key, needs=choice["needs"], after=[args.key]),
            "snapshot",
            data["origin"],
            payload,
        )
        previous = Path(tmp) / "previous"
        if target.exists():
            target.rename(previous)
        try:
            stage.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
    return {"record": key, "commit": commit, "files": sorted(objects)}


def inspect(home, rev, args):
    snapshot = rev["records"].get(receipt(args.key))
    require(snapshot and snapshot["kind"] == "snapshot", "Unknown vendor receipt")
    data = snapshot["payload"]
    commit = source_git(args.source, "rev-parse", "HEAD").decode().strip()
    current = entries(args.source, commit, list(data["objects"]))
    changes = [path for path, oid in data["objects"].items() if current.get(path) != oid]
    target = home / "project/vendor" / args.key
    require(not target.parent.is_symlink(), "Unsafe vendor root")
    return {
        "pinned": data["commit"],
        "head": commit,
        "upstream_changes": changes,
        "locally_changed": files(target) != data["hashes"],
        "scope": "selected paths only",
    }


def check(root, rev):
    """Refuse unnoticed edits, unapproved imports and retired snapshots still on disk."""
    folder = root / "vendor"
    approved = {}
    for entry in rev["records"].values():
        if entry["kind"] == "snapshot" and entry["status"] == "active":
            data = entry["payload"]
            approved[data["choice"]] = data["hashes"]
    require(not folder.is_symlink(), "Unsafe vendor root")
    present = {p.name for p in folder.iterdir()} if folder.exists() else set()
    require(present == set(approved), "Unmanaged or missing snapshot in vendor/")
    for key, hashes in approved.items():
        require(files(folder / key) == hashes, "Local edits changed the approved snapshot")
