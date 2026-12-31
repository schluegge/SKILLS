"""Portable distribution checks on disposable collection copies only."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Resources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "collection"
        shutil.copytree(
            ROOT, self.root, ignore=shutil.ignore_patterns(".tools", ".node", "dist", ".smoke")
        )
        self.skill = self.root / "skills/discover-problem"
        self.ref = self.skill / "references/scenario.md"
        self.ref.parent.mkdir(exist_ok=True)
        self.ref.write_bytes(b"# Scenario\n")
        self.out = Path(tmp.name) / "output"

    def link(self, target):
        with (self.skill / "SKILL.md").open("a") as doc:
            doc.write(f"\nSee [scenario]({target}).\n")

    def build(self):
        return subprocess.run(
            [sys.executable, "scripts/package.py", str(self.out)],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_scoped_resources_round_trip(self):
        self.link("references/scenario.md#example")
        (self.ref.parent / "private-draft.md").write_text("unlinked fixture")
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        first = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.assertEqual(len(first), 9)
        for z in self.out.glob("*.zip"):
            with zipfile.ZipFile(z) as archive:
                nested = "skills/discover-problem/references/scenario.md"
                if z.stem in {"dark-factory-all", "dark-factory-discovery"}:
                    self.assertIn(nested, archive.namelist(), z.name)
                    self.assertEqual(archive.read(nested), self.ref.read_bytes())
                else:
                    self.assertNotIn(nested, archive.namelist())
                self.assertFalse(any("private-draft" in member for member in archive.namelist()))
        self.assertEqual(self.build().returncode, 0)
        self.assertEqual(first, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_skill_named_reference_validates_content_before_thematic_break(self):
        target = self.ref.parent / "SKILL.md"
        target.write_bytes(b"[broken](missing-before-rule.md)\n\n---\n\n# After rule\n")
        self.link("references/SKILL.md")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing-before-rule.md", result.stderr)
        self.assertFalse(list(self.out.glob("*")))

    def test_crlf_skill_metadata_is_not_markdown_but_body_is(self):
        entry = self.skill / "SKILL.md"
        entry.write_bytes(
            b'---\r\nname: discover-problem\r\ndescription: "[label](metadata-only.md)"\r\n'
            b"---\r\n\r\nRead [scenario](references/scenario.md).\r\n"
        )
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(self.out / "dark-factory-discovery.zip") as archive:
            self.assertEqual(
                archive.read("skills/discover-problem/references/scenario.md"), self.ref.read_bytes()
            )
        with entry.open("ab") as doc:
            doc.write(b"[broken](missing-body.md)\r\n")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing-body.md", result.stderr)

    def test_bad_resource_rejects_batch(self):
        self.link("references/missing.md")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(list(self.out.glob("*")))
        self.assertIn("references/missing.md", result.stderr)

    def test_private_target_not_a_resource(self):
        (self.skill / "draft.md").write_text("unpublished fixture")
        self.link("draft.md")
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(list(self.out.glob("*")))

    def test_linked_source_not_read(self):
        self.ref.unlink()
        self.ref.symlink_to(self.root / "GUIDE.md")
        self.link("references/scenario.md")
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(list(self.out.glob("*")))

    def test_hardlinked_reference_not_read(self):
        self.ref.unlink()
        os.link(self.root / "GUIDE.md", self.ref)
        self.link("references/scenario.md")
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(list(self.out.glob("*")))

    def test_cross_bundle_skill_does_not_slip_through_full_archive(self):
        self.link("../inspect-environment/SKILL.md")
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(list(self.out.glob("*")))

    def test_encoded_parent_and_absolute_resource_rejected(self):
        doc = self.skill / "SKILL.md"
        original = doc.read_text()
        for target in ["references/%2e%2e/SKILL-not-public.md", str(self.ref), "C:/sample.md"]:
            with self.subTest(target=target):
                doc.write_text(original)
                self.link(target)
                self.assertNotEqual(self.build().returncode, 0)
                self.assertFalse(list(self.out.glob("*")))

    def test_whitespace_and_reference_definition_links(self):
        for markup in [
            "[guide](  references/Monday%20guide.md)",
            "[guide][monday]\n\n[monday]: references/Monday%20guide.md",
        ]:
            with self.subTest(markup=markup):
                reference = self.ref.parent / "Monday guide.md"
                reference.write_bytes(b"# Monday guide\n")
                doc = self.skill / "SKILL.md"
                original = doc.read_text()
                doc.write_text(original + "\n" + markup + "\n")
                result = self.build()
                self.assertEqual(result.returncode, 0, result.stderr)
                with zipfile.ZipFile(self.out / "dark-factory-discovery.zip") as archive:
                    self.assertIn(
                        "skills/discover-problem/references/Monday guide.md", archive.namelist()
                    )
                doc.write_text(original)

    def test_whitespace_unsupported_target_rejects_batch(self):
        (self.skill / "draft.md").write_text("unpublished fixture")
        self.link("  draft.md")
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(list(self.out.glob("*")))

    def test_literal_code_is_not_a_reference(self):
        with (self.skill / "SKILL.md").open("a") as doc:
            doc.write("\n`[sample](not-published.md)`\n")
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_indirect_missing_resource_rejects_batch(self):
        self.ref.write_text("# Scenario\n[detail](missing.md)\n")
        self.link("references/scenario.md")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(list(self.out.glob("*")))

    def test_declared_reference_can_link_to_already_declared_file(self):
        sibling = self.ref.parent / "another.md"
        sibling.write_text("# another")
        self.ref.write_text("# Scenario\n[detail](another.md)")
        self.link("references/scenario.md")
        self.link("references/another.md")
        self.assertEqual(self.build().returncode, 0)
        with zipfile.ZipFile(self.out / "dark-factory-discovery.zip") as archive:
            for name in ("scenario.md", "another.md"):
                self.assertIn(f"skills/discover-problem/references/{name}", archive.namelist())

    def test_unsupported_markdown_features_reject_batch(self):
        doc = self.skill / "SKILL.md"
        original = doc.read_text()
        for markup in [
            '<a href="draft.md">draft</a>',
            "![image](assets/drawing.svg)",
            "[file](file:///missing.md)",
        ]:
            with self.subTest(markup=markup):
                doc.write_text(original + "\n" + markup + "\n")
                self.assertNotEqual(self.build().returncode, 0)
                self.assertFalse(list(self.out.glob("*")))

    def test_root_guide_cannot_add_implicit_resource(self):
        (self.root / "draft.md").write_text("unlinked fixture")
        with (self.root / "GUIDE.md").open("a") as doc:
            doc.write("\n[draft](draft.md)\n")
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(list(self.out.glob("*")))
