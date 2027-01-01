import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Skills(unittest.TestCase):
    def test_contract(self):
        manifest = json.loads((ROOT / "bundles.json").read_text())
        self.assertEqual(
            set(manifest),
            {
                "shared",
                "harness",
                "discovery",
                "archaeology",
                "intelligence",
                "engineering",
                "assurance",
                "operations",
            },
        )
        names = [n for group in manifest.values() for n in group]
        baseline = json.loads((ROOT / "tests/fixtures/v2-bundles.json").read_text())
        self.assertEqual(sum(map(len, baseline.values())), 84)
        for group, original in baseline.items():
            self.assertTrue(set(original) <= set(manifest[group]))
        self.assertTrue(
            set(
                "operate-runner synthesize-candidates generate-verifier audit-memory triage-feedback qualify-provider".split()
            )
            <= set(names)
        )
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), {x.parent.name for x in (ROOT / "skills").glob("*/SKILL.md")})
        for name in names:
            content = (ROOT / "skills" / name / "SKILL.md").read_text()
            self.assertTrue(content.startswith("---\nname: " + name + "\ndescription: Use when "), name)
            self.assertIn("GUIDE.md", content)
            self.assertIn("## Result", content)
            self.assertGreater(len(content.split()), 75, name)
        from factory.edition import registry

        for row in registry()["capabilities"].values():
            self.assertIn(row["fallback"], names)
            for provider in row["providers"]:
                self.assertIn(provider.split("/")[0], registry()["sources"])

    def test_portable(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            subprocess.run(
                [sys.executable, "scripts/package.py", str(base)],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            self.assertEqual(len(list(base.glob("dark-factory-*.zip"))), 8)
            with zipfile.ZipFile(base / "dark-runner.zip") as z:
                self.assertEqual(z.read("dark-runner.pyz"), (base / "dark-runner.pyz").read_bytes())
            subprocess.run(
                [sys.executable, str(base / "dark-runner.pyz"), "--help"],
                check=True,
                capture_output=True,
            )
            for bundle in base.glob("dark-factory-*.zip"):
                target = base / bundle.stem
                with zipfile.ZipFile(bundle) as z:
                    z.extractall(target)
                data = json.loads((target / "bundles.json").read_text())
                self.assertEqual(
                    {p.parent.name for p in target.glob("skills/*/SKILL.md")},
                    {n for g in data.values() for n in g},
                )
                self.assertTrue((target / "GUIDE.md").is_file())
                for shared in (
                    "init-factory",
                    "run-factory",
                    "preflight",
                    "reconcile-guidance",
                    "challenge-incumbents",
                    "maintain-decisions",
                ):
                    self.assertTrue((target / "skills" / shared / "SKILL.md").is_file())
                result = subprocess.run(
                    [sys.executable, "dark.pyz", "strategies"],
                    cwd=target,
                    check=True,
                    capture_output=True,
                )
                self.assertIn("vendoring", result.stdout.decode())
                subprocess.run(
                    [sys.executable, "dark.pyz", "init", "Local", "--offline"],
                    cwd=target,
                    check=True,
                    capture_output=True,
                )
