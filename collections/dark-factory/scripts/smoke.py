"""Offline local release example with synthetic evidence. Requires installed Python + Node tools."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, default=ROOT / ".tools")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        home = base / "controller"
        project = home / "project"

        def run(*args, code=0):
            proc = subprocess.run(
                [sys.executable, str(ROOT / "dist/dark.pyz"), "--home", str(home), *map(str, args)],
                env={**os.environ, "DARK_TOOLS": str(options.tools.resolve())},
                capture_output=True,
                check=False,
                text=True,
                cwd=base,
            )
            if proc.returncode != code:
                raise RuntimeError(f"{args} returned {proc.returncode}: {proc.stderr} {proc.stdout}")
            return json.loads(proc.stdout if proc.stdout else proc.stderr)

        def change(*args, code=0):
            return run(*args, "--rev", 1, code=code)

        run(
            "init",
            "Reminders",
            "--need",
            "alert=Print one reminder per name",
            "--offline",
            "--profile",
            "python",
            "--profile",
            "node",
        )
        change("frame", ROOT / "examples/frame.json")
        change("scout", "timing", ROOT / "examples/survey.json")
        change("assess", "timing", ROOT / "examples/review.json")
        change("scout", "subscriptions", ROOT / "examples/automation.json")
        change("assess", "subscriptions", ROOT / "examples/automation-review.json")
        change("choose", "solution", ROOT / "examples/decision.json", "--needs", "alert")
        change(
            "record",
            "risk",
            "risk",
            "A later date may cause duplicate reminders",
            "--after",
            "solution",
        )
        change("record", "example", "scenario", "Keep only the latest date per name", "--after", "risk")
        change("record", "task", "task", "Native implementation", "--after", "solution")
        policy = json.loads((ROOT / "examples/policy.json").read_text())
        policy["allow_release"] = True
        protected = home / "policy.json"
        protected.write_text(json.dumps(policy))
        (project / "src/remind.py").write_text(
            'if __name__ == "__main__":\n    print("Reminder for", input().strip())\n'
        )
        (project / "tests/test_cli.py").write_text("""import subprocess
import sys


def test_cli() -> None:
    result = subprocess.run(
        [sys.executable, "src/remind.py"],
        input=" Grace \\n",
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout == "Reminder for Grace\\n"
""")
        (project / "tests/contract.test.js").write_text("""const { test } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
test("client", () => {
\tconst value = execFileSync("python", ["src/remind.py"], { input: "Lin" });
\tassert.equal(value.toString(), "Reminder for Lin\\n");
});
""")
        reference = base / "reference"
        reference.mkdir()
        (reference / "reference.js").write_text(
            'console.log("Reminder for", require("fs").readFileSync(0,"utf8").trim())'
        )
        cases = base / "cases.json"
        cases.write_text(json.dumps(["Ada", " Kai ", "Márta", "Jean-Pierre"]))
        print(
            change(
                "compare", reference, '["node","reference.js"]', '["python","src/remind.py"]', cases
            ),
            flush=True,
        )
        change("save", "Create reminder")
        failure = change("verify", code=1)
        if "Acceptance check failed: rescheduled event replaces original" not in failure["error"]:
            raise RuntimeError(f"Expected a failed update after passing initial checks: {failure}")
        change("release", code=1)
        print("Rejected the candidate that ignored later changes.", flush=True)
        (project / "src/remind.py").write_text(r"""import sys
from datetime import date

if __name__ == "__main__":
    reminders: dict[str, str] = {}
    for line in sys.stdin:
        name, _, when = line.strip().partition("\t")
        reminders[name] = f" on {date.fromisoformat(when)}" if when else ""
    for person, suffix in reminders.items():
        print(f"Reminder for {person}{suffix}")
""")
        change("save", "Replace the date when a reminder moves")
        print(change("verify"), flush=True)
        first = change("release")["live"]
        (project / "changes.md").write_text("New release\n")
        change("save", "Document release")
        change("release", code=1)
        change("verify")
        second = change("release")["live"]
        if first == second or run("health")["live"] != second:
            raise RuntimeError("Promotion failed")
        if change("rollback", "--confirmed")["live"] != first:
            raise RuntimeError("Recovery failed")
        run("change", "Another goal", "--rev", 1, "--confirmed")
        change("release", code=1)
        print("Verified local promotion, health, rollback and stale release rejection.")


if __name__ == "__main__":
    main()
