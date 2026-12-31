import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ControllerCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / "instance"
        self.project = self.home / "project"
        self.call(
            "init",
            "Booking and alerts",
            "--need",
            "book=Reserve",
            "--need",
            "alert=Remind",
            "--offline",
        )

    def call(self, *args, bad=False):
        result = subprocess.run(
            [sys.executable, "-m", "factory", "--home", str(self.home), *map(str, args)],
            cwd=ROOT,
            capture_output=True,
            check=False,
            text=True,
            env={**os.environ, "DARK_TOOLS": str(ROOT / ".tools")},
        )
        self.assertEqual(result.returncode == 0, not bad, (args, result.stderr, result.stdout))
        return json.loads(result.stderr if bad else result.stdout)

    def data(self, name, obj):
        f = self.base / name
        f.write_text(json.dumps(obj))
        return f
