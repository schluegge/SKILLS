"""Standalone verification of this collection from its own root."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from factory import edition, harness, technology

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / ".tools"
PROFILES = ["python", "node"]


def run(*cmd):
    subprocess.run(cmd, check=True, cwd=ROOT)


def main(action):
    os.environ["DARK_TOOLS"] = str(TOOLS)
    with tempfile.TemporaryDirectory() as tmp:
        if action == "setup":
            harness.install(Path(tmp), PROFILES)
        if action in ("setup", "audit"):
            result = harness.preflight(Path(tmp), PROFILES, offline=action == "setup")
            print(json.dumps({k: result[k] for k in ("state", "blocked", "limited")}))
            if result["blocked"]:
                raise SystemExit("Required tools unavailable. Check Bubblewrap and runtime versions.")
            if action == "audit":
                versions = technology.freshness(Path(tmp), PROFILES, force=True)
                groups = {
                    "Different from latest stable": [
                        k for k, v in versions.items() if v["current"] is False
                    ],
                    "Unavailable or stale": [
                        k for k, v in versions.items() if v["stale"] and not v.get("untracked")
                    ],
                    "No configured public lookup": [
                        k for k, v in versions.items() if v.get("untracked")
                    ],
                }
                report = ["### Dark Factory tool review"]
                for key, source in edition.updates().items():
                    report.append(f"- {key} — {source['action']} {source.get('observed', '')[:12]}")
                report.extend(
                    f"- {label} ({len(keys)}) — {', '.join(keys) or 'none'}"
                    for label, keys in groups.items()
                )
                report.append(
                    "Review successors and opportunities to remove dependencies in the next agent session."
                )
                print("\n".join(report))
                if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
                    with open(summary, "a") as out:
                        print("\n".join(report), file=out)
                run(
                    TOOLS / "bin/pip-audit",
                    "--disable-pip",
                    "--no-deps",
                    "-r",
                    TOOLS / "requirements.lock",
                )
                run("npm", "audit", "--prefix", TOOLS / "node")
                if set(result["limited"]).intersection(harness.PROVIDERS):
                    raise SystemExit("Review unavailable research providers.")
        elif action == "check":
            run(TOOLS / "bin/basedpyright", "--level", "error")
            run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v")
            run(sys.executable, "scripts/probe_typescript.py", TOOLS / "node")
            run(sys.executable, "scripts/package.py")
            run(sys.executable, "scripts/smoke.py")
        elif action == "package":
            run(sys.executable, "scripts/package.py", sys.argv[2])
        else:
            raise SystemExit("Expected setup, check, package or audit")


if __name__ == "__main__":
    main(sys.argv[1])
