"""Run identical local controller contract tests through an explicit runner adapter."""

import argparse
import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_runner import Runner  # noqa: E402

CANDIDATES = {
    "local": "dark-runner.pyz",
    "noodle": "poteto/noodle",
    "agent-orchestrator": "OrchestratorInc/agent-orchestrator",
    "symphony": "openai/symphony",
    "temporal": "temporalio/temporal",
    "gh-aw": "github/gh-aw",
}


def qualify(command):
    class Contract(Runner):
        def call(self, *args, bad=False):
            if args[0] != "runner":
                return super().call(*args, bad=bad)
            result = subprocess.run(
                [*command, "--home", str(self.home), *map(str, args[1:])],
                cwd=self.base,
                timeout=90,
                capture_output=True,
                check=False,
                env={
                    "PATH": os.environ["PATH"],
                    "HOME": str(self.base),
                    "DARK_TOOLS": str(ROOT / ".tools"),
                },
            )
            self.assertEqual(result.returncode == 0, not bad)
            return json.loads(result.stderr if bad else result.stdout)

    start = time.monotonic()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Contract)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    return dict(
        status="local contract passed" if result.wasSuccessful() and not result.skipped else "failed",
        seconds=round(time.monotonic() - start, 2),
        cases=result.testsRun,
        failures=[case.id().split(".")[-1] for case, _ in result.failures + result.errors],
        live=False,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--adapters",
        type=Path,
        help="trusted local JSON mapping candidate IDs to absolute adapter argv",
    )
    args = parser.parse_args()
    adapters = json.loads(args.adapters.read_text()) if args.adapters else {}
    adapters["local"] = [sys.executable, str(ROOT / "dist/dark-runner.pyz")]
    report = {}
    for name, source in CANDIDATES.items():
        cmd = adapters.get(name)
        if cmd and (not isinstance(cmd, list) or not Path(cmd[0]).is_absolute()):
            raise ValueError("Provide trusted absolute adapter paths")
        report[name] = dict(
            source=source, **(qualify(cmd) if cmd else dict(status="adapter unavailable", live=False))
        )
    print(json.dumps(report, indent=2))
    return int(any(v["status"] == "failed" for v in report.values()))


if __name__ == "__main__":
    raise SystemExit(main())
