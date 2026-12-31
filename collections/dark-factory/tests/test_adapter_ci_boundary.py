"""Adapter trust is local. Generated CI must not silently report coverage."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = "      - name: Adapter coverage requires a reviewed CI binding"
MARKER = "/synthetic-private/controller-only/blue-mug"


class AdapterWorkflowTest(unittest.TestCase):
    def generate(self, root, profile=(), custom=False):
        home = root / "instance"
        args = [
            sys.executable,
            "-m",
            "factory",
            "--home",
            str(home),
            "init",
            "Small project",
            "--offline",
        ]
        if custom:
            data = json.loads((ROOT / "examples/c-adapter.json").read_text())
            data["checks"].append(["printf", MARKER])
            recipe = root / "host-only.json"
            recipe.write_text(json.dumps(data))
            args.extend(["--adapter", str(recipe)])
        for p in profile:
            args.extend(["--profile", p])
        subprocess.run(args, cwd=ROOT, check=True, capture_output=True)
        project = home / "project"
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=project).split(b"\0")
        for raw in filter(None, tracked):
            self.assertNotIn(MARKER.encode(), (project / raw.decode()).read_bytes())
        return (project / ".github/workflows/checks.yml").read_text()

    def test_adapter_only_and_mixed_require_binding(self):
        for profile in ((), ("python",), ("node",)):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as t:
                workflow = self.generate(Path(t), profile, custom=True)
                self.assertEqual(workflow.count(LABEL), 1)
                self.assertTrue(workflow.endswith("          exit 1\n"))
                self.assertNotIn("continue-on-error", workflow)
                self.assertNotIn("sh -ec", workflow)
                self.assertNotIn("tests/check.c", workflow)

    def test_standard_profiles_do_not_acquire_hold(self):
        for profile in (("python",), ("node",)):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as t:
                workflow = self.generate(Path(t), profile)
                self.assertNotIn(LABEL, workflow)
                self.assertIn("automation/check.py all", workflow)
