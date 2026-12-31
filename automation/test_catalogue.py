import json
import shutil
import tempfile
import unittest
from pathlib import Path

from catalogue import cases, generate, score
from manage import ROOT, privacy


class TestCatalogue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(ROOT / "evaluations", self.root / "evaluations")
        (self.root / "MAINTAINING.md").touch()
        self.data = {"collections": []}
        self.add("sample")
        generate(self.root, True)

    def add(self, key):
        row = {
            "id": key,
            "title": key,
            "purpose": "Exercise the catalogue",
            "version": "1.0.0",
            "entry": "demo",
            "dependencies": [],
            "changes": {"1.0.0": ["Initial release"]},
        }
        self.data["collections"].append(row)
        (self.root / "catalogue.json").write_text(json.dumps(self.data))
        folder = self.root / "collections" / key
        skill = folder / "skills/demo"
        skill.mkdir(parents=True)
        (folder / "README.md").write_text("# Example")
        self.doc = skill / "SKILL.md"
        self.doc.write_text("---\nname: demo\ndescription: Check a sample.\n---\nRun the test.\n")

    def test_independent_collection(self):
        self.add("another")
        generate(self.root, True)
        self.assertEqual(len(generate(self.root)), 2)
        self.assertEqual(self.data["collections"][0]["id"], "sample")

    def test_reject_cross_collection_link(self):
        self.add("another")
        self.doc.write_text(self.doc.read_text() + "[Dependency](../../../sample/README.md)")
        with self.assertRaisesRegex(ValueError, "external local"):
            generate(self.root, True)

    def test_reject_broken_skill(self):
        self.doc.write_text(self.doc.read_text().replace("name: demo", "name: wrong"))
        with self.assertRaisesRegex(ValueError, "name mismatch"):
            generate(self.root)

    def test_reject_stale_docs_and_repair(self):
        for name in ("README.md", "CHANGELOG.md"):
            (self.root / name).write_text("stale")
            with self.assertRaisesRegex(ValueError, "Stale"):
                generate(self.root)
            generate(self.root, True)
            generate(self.root)

    def test_reject_missing_skill(self):
        self.doc.unlink()
        with self.assertRaisesRegex(ValueError, "Invalid skill"):
            generate(self.root)

    def test_reject_behavior_regression(self):
        path = self.root / "results.json"
        data = {
            key: {
                stage: {"passed": True, "evidence": "synthetic test"}
                for stage in ("before", "after")
            }
            for key in cases(self.root)
        }
        path.write_text(json.dumps(data))
        score(self.root, path)
        data["stale"]["after"]["passed"] = False
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "regressions"):
            score(self.root, path)
        del data["stale"]
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "every evaluation"):
            score(self.root, path)

    def test_commonmark_source_links(self):
        target = self.doc.parent / "Monday guide.md"
        target.write_text("# guide")
        original = self.doc.read_text()
        for markup in [
            "[guide](  Monday%20guide.md)",
            "[guide][today]\n\n[today]: Monday%20guide.md",
            "`[sample](not-published.md)`",
        ]:
            with self.subTest(markup=markup):
                self.doc.write_text(original + "\n" + markup + "\n")
                generate(self.root)
        for markup in [
            "[missing](  missing.md)",
            "[missing][elsewhere]\n\n[elsewhere]: missing.md",
            "[file](file:///missing.md)",
        ]:
            with self.subTest(markup=markup):
                self.doc.write_text(original + "\n" + markup + "\n")
                with self.assertRaisesRegex(ValueError, "external local"):
                    generate(self.root)

    def test_private_identity(self):
        privacy("123+user@users.noreply.github.com", "author")
        with self.assertRaisesRegex(ValueError, "email"):
            privacy("owner" + "@" + "mail.invalid", "author")
