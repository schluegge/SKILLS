"""Portable checks shared by the local hooks and CI."""

import subprocess
import sys
import tempfile
from pathlib import Path


def run(*cmd, cwd=None, data=None):
    return subprocess.run(cmd, check=True, input=data, cwd=cwd, stdout=subprocess.PIPE).stdout


def check(mode):
    if mode == "message":
        if not Path(sys.argv[2]).read_text().strip():
            raise SystemExit("Empty commit message")
        return
    if mode == "log":
        target = Path(__file__).parent / "commits.log"
        with target.open("ab") as stream:
            stream.write(run("git", "rev-parse", "HEAD"))
        return
    files = run("git", "ls-files", "-s", "-z")
    with tempfile.TemporaryDirectory() as tmp:
        names = []
        for line in files.split(b"\0"):
            if not line:
                continue
            info, raw = line.split(b"\t", 1)
            kind, oid, stage = info.decode().split()
            path = Path(raw.decode())
            if kind not in {"100644", "100755"} or stage != "0":
                raise SystemExit(f"Resolve or materialize external links before publishing {path}")
            if path.name.startswith(".env") or path.suffix in {".pem", ".key", ".pfx"}:
                raise SystemExit(f"Sensitive path {path}")
            if path.name == "check.py" and path.parent == Path("automation"):
                if run("git", "cat-file", "blob", oid) != Path(__file__).read_bytes():
                    raise SystemExit("Unexpected change to the trusted project checker")
                continue
            out = Path(tmp) / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(run("git", "cat-file", "blob", oid))
            names.append("./" + str(path))
        cmds = []
        if names:
            cmds.append(["detect-secrets-hook", "--no-verify", *names])
        # Scan the exact imported bytes for secrets but never rewrite upstream style.
        names = [f for f in names if not f.startswith("./vendor/")]
        if any(f.endswith(".py") for f in names):
            cmds.extend(
                [
                    ["ruff", "format", "--isolated", "--exclude", "vendor", "--check", "."],
                    ["ruff", "check", "--isolated", "--exclude", "vendor", "--no-cache", "."],
                ]
            )
        js = [p for p in names if p.endswith((".ts", ".tsx", ".js", ".jsx"))]
        if js:
            cmds.append(["biome", "check", *js])
        for cmd in cmds:
            subprocess.run(cmd, cwd=tmp, check=True)


if __name__ == "__main__":
    check(sys.argv[1])
