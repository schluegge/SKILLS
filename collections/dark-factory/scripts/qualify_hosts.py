"""Install into disposable host roots. Never invoke a paid model or read user history."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory import edition  # noqa: E402


def codex_discovery(binary, root):
    requests = [
        dict(id=1, method="initialize", params={"clientInfo": {"name": "dark", "version": "0.1"}}),
        dict(method="initialized"),
        dict(id=2, method="skills/list", params={"cwds": [str(root)], "forceReload": True}),
    ]
    with subprocess.Popen(
        [binary, "app-server"],
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as proc:
        try:
            import signal

            def stop(*_):
                raise TimeoutError("Host discovery timed out")

            previous = signal.signal(signal.SIGALRM, stop)
            signal.alarm(30)
            for request in requests:
                print(json.dumps(request), file=proc.stdin, flush=True)
                if "id" not in request:
                    continue
                for line in proc.stdout:
                    obj = json.loads(line)
                    if obj.get("id") == request["id"]:
                        break
                else:
                    raise ValueError("No host response")
            result = obj["result"]["data"][0]
            paths = [s["name"] for s in result["skills"] if str(root) in str(s["path"])]
            if paths != ["dark-factory"] or result["errors"]:
                raise ValueError("Expected one discoverable coordinator")
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            proc.terminate()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    for name in edition.HOSTS:
        parser.add_argument(
            "--" + name, default=shutil.which("cursor-agent" if name == "cursor" else name)
        )
    args = parser.parse_args()
    evidence = {}
    with tempfile.TemporaryDirectory() as tmp:
        for host in edition.HOSTS:
            root = Path(tmp) / host
            command = [
                sys.executable,
                str(ROOT / "dist/dark.pyz"),
                "setup",
                str(root),
                "--host",
                host,
                "--cache",
                str(args.cache),
                "--offline",
            ]

            def install(command=command):
                return json.loads(subprocess.check_output(command, timeout=60))

            report = install()
            dest = Path(report["path"])
            routes = [edition.route(dest, k) for k in edition.registry()["capabilities"]]
            documented = json.loads(
                subprocess.check_output(
                    [sys.executable, "dark.pyz", "route", ".", "debug"], cwd=dest, timeout=30
                )
            )
            if documented not in routes:
                raise ValueError("Host entry routing disagrees with the registry")
            if (
                report["status"] != "installed"
                or not install().get("unchanged")
                or any(r["owner"] == "dark-factory" for r in routes)
            ):
                raise ValueError("Missing or unstable provider")
            if list(dest.parent.rglob("SKILL.md")) != [dest / "SKILL.md"]:
                raise ValueError("Conflicting host entry")
            evidence[host] = dict(
                installation=report["digest"],
                routes=len(routes),
                version=None,
                discovery="unverified",
                live="unverified",
            )
            if binary := getattr(args, host):
                executable = str(Path(binary).resolve())
                evidence[host]["version"] = (
                    subprocess.check_output([executable, "--version"], cwd=root, timeout=30, text=True)
                    .strip()
                    .splitlines()[0]
                )
                if host == "codex":
                    codex_discovery(executable, root)
                    evidence[host]["discovery"] = "one entry"
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
