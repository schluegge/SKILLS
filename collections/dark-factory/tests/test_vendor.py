import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from factory import core, vendor


class Vendor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / "project").mkdir()
        self.src = self.home / "source"
        self.src.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Example")
        self.git("config", "user.email", "example@localhost")
        (self.src / "NOTICE").write_text("Notice")
        (self.src / "api.txt").write_text("one")
        (self.src / "skip.txt").write_text("unselected")
        self.commit()
        self.rev = core.new_revision(1, "example", {"x": "x"})
        self.rev["records"]["lib"] = {
            "kind": "choice",
            "status": "active",
            "needs": ["x"],
            "after": [],
            "payload": {
                "mode": "code",
                "rights_checked": True,
                "permission": "own example",
                "origin": "sample",
                "source_commit": self.git("rev-parse", "HEAD"),
                "files": ["NOTICE", "api.txt"],
            },
        }
        self.args = SimpleNamespace(key="lib", source=self.src)
        self.target = self.home / "project" / "vendor" / "lib"

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.src, text=True).strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-m", "example")

    def test_select_drift_refresh(self):
        vendor.capture(self.home, self.rev, self.args)
        self.assertEqual((self.target / "api.txt").read_text(), "one")
        self.assertFalse((self.target / "skip.txt").exists())
        self.assertTrue((self.target / "NOTICE").exists())
        (self.src / "api.txt").write_text("two")
        self.commit()
        self.assertEqual(
            vendor.inspect(self.home, self.rev, self.args)["upstream_changes"], ["api.txt"]
        )
        self.rev["records"]["lib"]["payload"]["source_commit"] = self.git("rev-parse", "HEAD")
        vendor.capture(self.home, self.rev, self.args)
        self.assertEqual((self.target / "api.txt").read_text(), "two")
        vendor.check(self.home / "project", self.rev)
        (self.target / "api.txt").write_text("my edits")
        for fn in (
            lambda: vendor.capture(self.home, self.rev, self.args),
            lambda: vendor.check(self.home / "project", self.rev),
        ):
            with self.assertRaises(ValueError):
                fn()
        self.assertEqual((self.target / "api.txt").read_text(), "my edits")
        self.assertNotIn(str(self.src), json.dumps(self.rev))

    def test_blocked(self):
        data = self.rev["records"]["lib"]["payload"]
        for change in (
            {"mode": "learn"},
            {"rights_checked": False},
            {"source_commit": "HEAD"},
            {"files": ["../bad"]},
            {"files": [".env"]},
        ):
            with self.assertRaises(ValueError):
                self.rev["records"]["lib"]["payload"] = {**data, **change}
                vendor.capture(self.home, self.rev, self.args)
        self.assertFalse(self.target.exists())
