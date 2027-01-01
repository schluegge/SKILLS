import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from support import ROOT

from factory import edition
from factory.core import load


class Edition(unittest.TestCase):
    def test_registry(self):
        registry = edition.registry()
        for key, row in registry["capabilities"].items():
            self.assertTrue(row["check"])
            self.assertTrue((ROOT / "skills" / row["fallback"] / "SKILL.md").is_file(), key)
            for path in row["providers"]:
                self.assertIn(path.split("/")[0], registry["sources"])
        self.assertIn(
            "superpowers/skills/systematic-debugging", registry["capabilities"]["debug"]["providers"]
        )

    def test_offline_installs(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for host, prefix in edition.HOSTS.items():
                root = base / host
                report = edition.install(root, host, base / "cache", True)
                self.assertEqual(report["status"], "degraded")
                dest = root / prefix / "skills/dark-factory"
                self.assertEqual(
                    list((root / prefix / "skills").rglob("SKILL.md")), [dest / "SKILL.md"]
                )
                self.assertEqual(edition.route(dest, "debug")["owner"], "dark-factory")
                result = json.loads(
                    subprocess.check_output(
                        [sys.executable, "dark.pyz", "route", ".", "debug"], cwd=dest
                    )
                )
                self.assertEqual(result["owner"], "dark-factory")
                self.assertEqual(load(dest / "installation.json")["host"], host)
                self.assertTrue(edition.install(root, host, base / "cache", True)["unchanged"])
                (dest / "SKILL.md").write_text("private change")
                with self.assertRaisesRegex(ValueError, "modified"):
                    edition.install(root, host, base / "cache", True)
                self.assertEqual((dest / "SKILL.md").read_text(), "private change")

    def test_pinned_sources(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cache = root / "cache"
            cache.mkdir()
            for src in edition.registry()["sources"].values():
                (cache / (src["revision"] + ".zip")).write_bytes(b"corrupted")
            with self.assertRaisesRegex(ValueError, "integrity"):
                edition.install(root, "codex", cache, True)
            self.assertFalse((root / ".agents/skills/dark-factory").exists())

    def test_one_owner_and_drift(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def providers(dest, *args):
                for package in ("superpowers/skills/systematic-debugging", "pstack/skills/poteto-mode"):
                    folder = dest / "providers" / package
                    folder.mkdir(parents=True)
                    (folder / "SKILL.md").write_text("fixture")
                return {}

            with patch.object(edition, "fetch", providers):
                edition.install(root, "codex", root / "cache", True)
            dest = root / ".agents/skills/dark-factory"
            self.assertEqual(edition.route(dest, "debug")["owner"], "superpowers")
            Path(edition.route(dest, "debug")["workflow"]).write_text("changed")
            with self.assertRaisesRegex(ValueError, "modified"):
                edition.route(dest, "debug")
