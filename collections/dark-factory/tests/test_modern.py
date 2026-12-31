import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from support import ROOT, ControllerCase

from factory import core, harness, memory, operations, technology


class Decisions(ControllerCase):
    def test_public_views_and_routes(self):
        data = json.loads((ROOT / "examples/frame.json").read_text())
        data.update(
            metrics={"alert": "One event"}, principles=["No duplicates"], research=["Replay once"]
        )
        self.call("frame", self.data("input", data), "--rev", 1)
        for key, text in [
            ("design-principles", "No duplicates"),
            ("project-goals", "One event"),
            ("empirical-research", "Replay once"),
        ]:
            page = (self.project / f"specifications/{key}.md").read_text()
            self.assertIn(text, page)
            self.assertNotIn(data["request"], page)
        rev = self.call("history")["revisions"][0]
        decision = json.loads((ROOT / "examples/decision.json").read_text())
        del decision["review"]["routes"]["redesign"]
        with self.assertRaisesRegex(ValueError, "redesign"):
            memory.validate_review(rev, "plan", decision)

    def test_hook_does_not_change_fresh_packages(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"DARK_TOOLS": tmp}):
            base = Path(tmp)
            (base / "bin").mkdir()
            (base / "bin/module.py").write_text("value = 1")
            hook = base / "bin/detect-secrets-hook"
            hook.write_text("#!/usr/bin/env python3\nimport module\nassert module.value == 1\n")
            hook.chmod(0o755)
            operations.configure_hooks(self.home)
            before = technology.fingerprint(self.home, [])
            subprocess.run([self.home / "hooks/pre-push"], check=True, cwd=self.project)
            self.assertFalse((base / "bin/__pycache__").exists())
            self.assertEqual(before, technology.fingerprint(self.home, []))

    def test_old_state(self):
        state = self.call("history")
        state["version"] = 1
        rev = state["revisions"][0]
        rev["verified"] = {"head": "old"}
        rev["records"]["choice"] = {
            "kind": "choice",
            "status": "active",
            "payload": {"reviewed_at": "past"},
            "after": [],
        }
        memory.migrate(state)
        self.assertNotIn("verified", rev)
        self.assertEqual(rev["records"]["choice"]["status"], "revalidate")
        self.assertEqual(state["version"], 2)

    def test_recover_candidate_and_reject_failed_benchmark(self):
        state = self.call("history")
        args = SimpleNamespace(operation="promote")
        before = harness.tools(self.home)
        target = self.home / "toolsets/test"
        target.mkdir(parents=True)
        core.write(
            self.home / "toolsets/staged.json",
            {"revision": 1, "baseline": "a", "candidate": "b", "path": str(target)},
        )
        rev = core.latest(state)
        data = {
            "baseline": "a",
            "candidate": "b",
            "benefit": "faster",
            "recovery": "restore",
            "cases": [{"id": "test", "before": True, "after": False, "evidence": "probe"}],
        }
        rev["benchmark"] = technology.benchmark(data)
        with (
            patch.object(technology, "fingerprint", side_effect=["a", "a", "b"]),
            patch.object(operations, "verify", side_effect=ValueError("broken")),
        ):
            with self.assertRaisesRegex(ValueError, "Benchmark"):
                technology.modernize(self.home, state, args)
            data["cases"][0]["after"] = True
            rev["benchmark"] = technology.benchmark(data)
            with self.assertRaisesRegex(ValueError, "broken"):
                technology.modernize(self.home, state, args)
        self.assertEqual(harness.tools(self.home), before)


class Versions(unittest.TestCase):
    def test_registry_outage(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(
                technology,
                "inventory",
                side_effect=lambda *_: {"npm:typescript": {"installed": "1", "functional": True}},
            ),
        ):
            home = Path(tmp)
            with patch.object(
                technology, "lookup", return_value={"checked": core.now(), "stable": "2"}
            ):
                result = technology.freshness(home, [])["npm:typescript"]
                self.assertFalse(result["current"])
                self.assertEqual(result["compatible"], "1")
            with patch.object(technology, "lookup", side_effect=OSError("offline")) as probe:
                technology.freshness(home, [])
                probe.assert_not_called()
                result = technology.freshness(home, [], force=True)["npm:typescript"]
                self.assertEqual(result["stable"], "2")
                self.assertIsNone(result["current"])

    def test_private_package_never_leaves_home(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"DARK_TOOLS": tmp}):
            home = Path(tmp)
            (home / "requirements.lock").write_text("private-package==1")
            with patch.object(technology, "lookup", side_effect=OSError("offline")) as lookup:
                result = technology.freshness(home, [], force=True)
                self.assertEqual(
                    {call.args[0] for call in lookup.call_args_list},
                    {"runtime:git", "runtime:python", "runtime:bwrap"},
                )
            self.assertTrue(result["pypi:private-package"]["untracked"])
            self.assertIsNone(result["pypi:private-package"]["current"])

    def test_runtime_releases_exclude_previews(self):
        for key, field in [
            ("runtime:git", "name"),
            ("runtime:python", "name"),
            ("runtime:node", "version"),
        ]:
            tags = [{field: v} for v in ("v4.0.0-rc1", "v5.0.0a1", "v3.9.4", "v3.11.2")]
            self.assertEqual(technology.stable_runtime(key, tags), "3.11.2")
            with self.assertRaisesRegex(ValueError, "stable"):
                technology.stable_runtime(key, tags[:2])
        self.assertEqual(technology.stable_runtime("runtime:bwrap", {"tag_name": "v1.0.1"}), "1.0.1")
        self.assertEqual(technology.stable_runtime("runtime:npm", {"version": "11.0.0"}), "11.0.0")

    def test_installed_package_edits(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"DARK_TOOLS": tmp}):
            home = Path(tmp)
            for path in ["lib/python3.12/site-packages/tool/cli.py", "node/node_modules/tool/index.js"]:
                module = home / path
                module.parent.mkdir(parents=True)
                module.write_text("before")
                before = technology.fingerprint(home, ["python", "node"])
                module.write_text("edited")
                self.assertNotEqual(before, technology.fingerprint(home, ["python", "node"]))

    def test_linked_package_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            modules = base / "node/node_modules"
            modules.mkdir(parents=True)
            external = base / "external.js"
            external.write_text("before")
            (modules / "entry.js").symlink_to(external)
            before = technology.package_digest(base, ["node"])
            external.write_text("edited")
            self.assertNotEqual(before, technology.package_digest(base, ["node"]))
            (modules / "cycle").symlink_to(modules)
            with self.assertRaisesRegex(ValueError, "Unsupported package"):
                technology.package_digest(base, ["node"])

    def test_expired_reviews_and_evidence(self):
        timestamp = "2026-01-08T00:00:00+00:00"
        fresh = {
            "reviewed_at": timestamp,
            "evidence_at": timestamp,
            "review": {"routes": {"maintain": "test"}},
        }
        with patch.object(technology, "now", return_value=timestamp):
            self.assertTrue(memory.current(fresh))
            for field in ("reviewed_at", "evidence_at"):
                for bad in (None, "invalid", "2026-01-01T00:00:00+00:00", "2026-01-09T00:00:00+00:00"):
                    choice = {**fresh, field: bad}
                    self.assertFalse(memory.current(choice))
                    rev = {
                        "records": {"item": {"kind": "choice", "status": "active", "payload": choice}}
                    }
                    with self.assertRaisesRegex(ValueError, "current evidence"):
                        memory.check_choices(rev)

    def test_lock_drift(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"DARK_TOOLS": tmp}):
            home = Path(tmp)
            before = technology.fingerprint(home, [])
            (home / "requirements.lock").write_text("tool==1")
            self.assertNotEqual(before, technology.fingerprint(home, []))
