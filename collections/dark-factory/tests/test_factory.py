import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Factory(unittest.TestCase):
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

    def test_pivot_and_restore(self):
        self.call("record", "mailer", "task", "Send alerts", "--needs", "alert", "--rev", 1)
        self.call("record", "form", "task", "Book", "--needs", "book", "--rev", 1)
        self.call("record", "ui", "decision", "Both", "--needs", "alert", "--after", "form", "--rev", 1)
        code = self.project / "old.py"
        code.write_text("answer = 42\n")
        args = ["Only reminders", "--need", "alert=Remind"]
        before = (self.home / "state.json").read_bytes()
        plan = self.call("explore", *args)
        self.assertIn("mailer", plan["preserve"])
        self.assertIn("ui", plan["revalidate"])
        self.assertIn("form", plan["retire"])
        self.call("change", *args, "--rev", 1, bad=True)
        self.assertEqual(before, (self.home / "state.json").read_bytes())
        self.call("change", *args, "--confirmed", "--rev", 1)
        self.call("record", "old", "task", "old worker", "--rev", 1, bad=True)
        self.call("record", "new", "task", "new task", "--rev", 2)
        code.write_text("other = 3\n")
        self.call("restore", "1", "--rev", "2", "--confirmed")
        self.assertEqual(code.read_text(), "answer = 42\n")
        self.assertEqual(self.call("run")["revision"], 3)
        self.assertIn("new", self.call("history")["revisions"][1]["records"])

    def test_legacy_is_inert(self):
        old = self.base / "old"
        old.mkdir()
        (old / "user.py").write_text("print('hello')")
        (old / ".env").write_text("DONT READ")
        (old / "secret").symlink_to(old / ".env")
        (old / "setup.py").write_text("raise Exception()")
        snap = {p.name: p.stat().st_mtime_ns for p in old.iterdir()}
        report = self.call("excavate", old)
        self.assertIn("user.py", report["files"])
        self.assertNotIn(".env", report["files"])
        self.assertNotIn("secret", report["files"])
        self.assertEqual(snap, {p.name: p.stat().st_mtime_ns for p in old.iterdir()})
        self.assertFalse((self.project / "user.py").exists())

    def add_research(self):
        hits = self.data(
            "hits.json",
            {
                "provider": "test",
                "query": "queue",
                "hits": [
                    {"repo": "x/a", "license": "restricted"},
                    {"repo": "x/b", "license": "unknown"},
                ],
            },
        )
        self.assertEqual(self.call("scout", "survey", hits, "--rev", 1)["hits"], 2)
        report = self.data(
            "assess.json",
            [
                {
                    "index": 0,
                    "relevant": True,
                    "reason": "queue",
                    "license": "restricted",
                    "source": "lib/q.go#L8",
                    "symbol": "Pop",
                    "tests": "tests/test.go#L2",
                    "issues": "#8",
                    "finding": "bounded retries",
                }
            ],
        )
        self.call("assess", "survey", report, "--rev", 1, bad=True)
        rows = json.loads(report.read_text())
        rows.append({"index": 1, "relevant": False, "reason": "unrelated editor plugin"})
        report.write_text(json.dumps(rows))
        self.call("assess", "survey", report, "--rev", 1)
        strategy = {
            "survey": "survey",
            "index": 0,
            "strategy": "new-layer",
            "mode": "code",
            "reason": "reuse",
            "cost": "small",
            "exit": "remove",
            "updates": "check new tags",
            "origin": "x/a@41",
            "alternative": "wrap",
            "evidence": "docs/pattern",
        }
        self.call("choose", "plan", self.data("choice", strategy), "--rev", 1, bad=True)
        strategy["mode"] = "learn"
        self.call("choose", "plan", self.data("choice", strategy), "--rev", 1)

    def test_research(self):
        self.add_research()
        self.assertEqual(self.call("run")["open_surveys"], [])
        choice = json.loads((self.base / "choice").read_text())
        choice["mode"] = "no-build"
        self.call("choose", "plan", self.data("choice", choice), "--rev", 1)
        self.assertEqual(self.call("run")["next"], "learn-from-outcomes")
        self.call("record", "done", "outcome", "Turned on an existing setting", "--rev", 1)
        self.assertEqual(self.call("run")["next"], "complete")

    def test_scope_and_dependency_invalidation(self):
        for key, dependencies in [("a", []), ("b", ["--after", "a"]), ("c", ["--after", "b"])]:
            self.call("record", key, "task", key, "--rev", 1, *dependencies)
        self.call("record", "a", "task", "circular", "--rev", 1, "--after", "c", bad=True)
        self.call("record", "a", "task", "changed upstream", "--rev", 1)
        self.assertEqual(self.call("run")["revalidate"], ["b", "c"])

    def test_nonempty_home(self):
        path = self.base / "already-there"
        path.mkdir()
        (path / "policy.json").write_text("private")
        self.home = path
        self.call("init", "oops", "--offline", bad=True)
        self.assertEqual((path / "policy.json").read_text(), "private")
        self.assertFalse((path / "project").exists())

    def test_license_is_not_a_filter(self):
        page = self.data(
            "page",
            {"provider": "synthetic", "query": "q", "hits": [{"repo": "b", "license": "restrictive"}]},
        )
        self.call("scout", "s", page, "--rev", 1)
        bad = self.data("reasons", [{"index": 0, "relevant": False, "reason": "license"}])
        self.call("assess", "s", bad, "--rev", 1, bad=True)
        self.assertEqual(self.call("run")["open_surveys"], ["s"])

    def test_release(self):
        path = self.project / "app.py"
        path.write_text('print("OK")\n')
        self.call("save", "First", "--rev", 1)
        self.call("record", "risk", "risk", "Broken output", "--rev", 1)
        self.add_research()
        for kind in ("brief", "task", "scenario"):
            self.call("record", kind, kind, "show OK", "--rev", 1)
        (self.project / "test_app.py").write_text(
            'def test_default() -> None:\n    from pathlib import Path\n\n    assert Path("app.py").is_file()\n'
        )
        self.call("save", "Test", "--rev", 1)
        policy = {
            "revision": 1,
            "allow_release": True,
            "checks": [
                {
                    "name": "consumer",
                    "command": ["python3", "app.py"],
                    "stdout": "OK\n",
                    "covers": ["book", "alert"],
                }
            ],
        }
        (self.home / "policy.json").write_text(json.dumps(policy))
        self.call("release", "--rev", 1, bad=True)
        self.call("verify", "--rev", 1)
        self.call("release", "--rev", 1)
        self.assertTrue((self.home / "live" / "app.py").exists())
        self.assertEqual(self.call("health")["passed"], ["consumer"])
        self.assertEqual(self.call("run")["next"], "learn-from-outcomes")
        self.assertNotIn("stdout", json.dumps(self.call("history")))
        (self.home / "policy.json").write_text(json.dumps({**policy, "changed": True}))
        self.call("release", "--rev", 1, bad=True)
        (self.home / "policy.json").write_text(json.dumps(policy))
        path.write_text('print("bad")\n')
        self.call("release", "--rev", 1, bad=True)
        self.call("save", "Broken", "--rev", 1)
        self.assertIn("Acceptance check failed", self.call("verify", "--rev", 1, bad=True)["error"])
        self.assertIn("OK", (self.home / "live" / "app.py").read_text())
        self.call("change", "New", "--confirmed", "--rev", 1)
        self.call("release", "--rev", 1, bad=True)


if __name__ == "__main__":
    unittest.main()
