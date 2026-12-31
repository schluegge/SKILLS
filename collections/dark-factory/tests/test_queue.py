from unittest.mock import patch

from support import ROOT, ControllerCase

from factory import core, landing, operations, technology


class Queue(ControllerCase):
    @patch.dict("os.environ", {"DARK_TOOLS": str(ROOT / ".tools")})
    def test_isolate_failed_change(self):
        state = self.call("history")
        policy = {
            "revision": 1,
            "allow_integration": True,
            "checks": [
                {
                    "name": "bad",
                    "command": ["test", "!", "-e", "bad"],
                    "stdout": "",
                    "covers": ["book", "alert"],
                }
            ],
        }
        core.write(self.home / "policy.json", policy)
        start = core.head(self.home)
        commits = []
        for key in ["one", "bad", "three"]:
            core.git(self.home, "switch", "-c", "work-" + key, start)
            (self.project / key).write_text(key)
            core.git(self.home, "add", key)
            tree = core.git(self.home, "write-tree")
            commit = core.git(self.home, "commit-tree", tree, "-p", start, "-m", key)
            core.git(self.home, "update-ref", "HEAD", commit)
            commits.append(commit)
        core.git(self.home, "switch", "goal-1")

        def verify(folder, state):
            operations.clean(folder, core.latest(state))
            operations.run_checks(folder, folder / "project", policy)
            return {
                "head": core.head(folder),
                "digest": "fixture",
                "policy": operations.approval(folder, core.latest(state))[1],
                "environment": technology.fingerprint(folder, state["profiles"]),
            }

        with patch.object(operations, "verify", verify):
            dry = landing.queue(self.home, state, commits)
            self.assertEqual(dry["rejected"], [commits[1]], dry["batches"])
            final = landing.queue(self.home, state, commits, True)
            self.assertTrue(any(x["cached"] for x in final["batches"]))
            self.assertEqual(final["passed"], [commits[0], commits[2]])
            self.assertEqual(core.head(self.home), start)
            self.assertEqual(core.git(self.home, "rev-parse", final["ref"]), dry["candidate"])
        self.assertNotIn(
            "bad", core.git(self.home, "ls-tree", "--name-only", final["ref"]).splitlines()
        )
        with self.assertRaises(ValueError):
            landing.queue(self.home, state, commits + [commits[0]])
        with self.assertRaisesRegex(ValueError, "macos"):
            landing.target_gate(self.home, {"targets": ["linux", "macos"]}, {"head": start})
