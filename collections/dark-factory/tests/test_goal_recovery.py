"""A durable revision and its checked-out branch must agree before work resumes."""

from support import ROOT, ControllerCase

from factory.core import git


class GoalRecovery(ControllerCase):
    def snapshot(self):
        files = [
            self.home / "state.json",
            self.home / "policy.json",
            self.project / "AGENTS.md",
            self.project / "specifications/goal.json",
            self.project / "specifications/context.json",
        ]
        return [(p.read_bytes(), p.stat().st_ino, p.stat().st_mtime_ns) for p in files]

    def test_branch_mismatch_holds_even_matching_guidance(self):
        # An interrupted pivot followed by an old guidance rewrite can leave these identities apart.
        # Use a real local Git branch at the same commit, not a mocked branch result.
        git(self.home, "switch", "-c", "goal-2")
        before = self.snapshot()
        report = self.call("run")
        self.assertEqual(report["next"], "recover-project-branch")
        self.assertEqual(report["recovery"], {"expected_branch": "goal-1", "actual_branch": "goal-2"})
        self.assertEqual(report["guidance_drift"], [])
        self.assertEqual(self.call("history")["revisions"][-1]["revision"], 1)
        self.assertEqual(self.call("recap")["goal"], "Booking and alerts")
        # The live-health reader is not a goal mutation; without a release it still returns its own error.
        self.assertIn("No live local release", self.call("health", bad=True)["error"])
        operations = [
            ("record", "late", "task", "Stale result", "--rev", 1),
            ("sync-guidance", "--rev", 1),
            ("frame", ROOT / "examples/frame.json", "--rev", 1),
            ("change", "Only alerts", "--rev", 1, "--confirmed"),
            ("restore", 1, "--rev", 1, "--confirmed"),
            ("explore", "Only alerts"),
            ("preflight", "--offline"),
            ("reopen", "plan", "Fresh evidence", "--rev", 1),
            ("resolve", "plan", "Withdrawn", "--rev", 1),
            ("scout", "timing", ROOT / "examples/survey.json", "--rev", 1),
            ("assess", "timing", ROOT / "examples/review.json", "--rev", 1),
            ("choose", "plan", ROOT / "examples/decision.json", "--rev", 1),
            ("vendor", "plan", self.base, "--rev", 1),
            ("upstream", "plan", self.base, "--rev", 1),
            ("worker", "--rev", 1, "--", "true"),
            ("save", "Stale result", "--rev", 1),
            ("verify", "--rev", 1),
            ("release", "--rev", 1),
            ("rollback", "--rev", 1, "--confirmed"),
        ]
        for args in operations:
            with self.subTest(operation=args[0]):
                self.assertIn("Project branch recovery required", self.call(*args, bad=True)["error"])
                self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.home / "readiness.json").exists())
        git(self.home, "switch", "goal-1")
        self.assertEqual(self.call("run")["next"], "interpret-request")
        self.assertNotIn("recovery", self.call("run"))
        self.assertEqual(self.call("sync-guidance", "--rev", 1)["updated"], [])
        self.call("record", "current", "task", "Current result", "--rev", 1)

    def test_detached_head_holds_until_branch_returns(self):
        git(self.home, "switch", "--detach")
        before = self.snapshot()
        report = self.call("run")
        self.assertEqual(report["next"], "recover-project-branch")
        self.assertEqual(report["recovery"], {"expected_branch": "goal-1", "actual_branch": None})
        self.assertIn(
            "Project branch recovery required",
            self.call("record", "late", "task", "Detached result", "--rev", 1, bad=True)["error"],
        )
        self.assertEqual(self.snapshot(), before)
        git(self.home, "switch", "goal-1")
        self.assertNotIn("recovery", self.call("run"))

    def test_enclosing_repo_is_not_the_project(self):
        # Git discovers an ancestor repository when the actual project's Git metadata is absent.
        git(self.home, "-C", str(self.base), "init", "-b", "goal-1")
        metadata = self.project / ".git"
        retained = self.base / "retained-project-git"
        metadata.rename(retained)
        before = self.snapshot()
        self.assertEqual(git(self.home, "branch", "--show-current"), "goal-1")
        self.assertEqual(git(self.home, "rev-parse", "--show-toplevel"), str(self.base))
        report = self.call("run")
        self.assertEqual(report["next"], "recover-project-branch")
        self.assertEqual(report["recovery"]["reason"], "unexpected-project-root")
        self.assertIn(
            "Project branch recovery required",
            self.call("record", "late", "task", "Unrelated repository", "--rev", 1, bad=True)["error"],
        )
        self.assertEqual(self.snapshot(), before)
        retained.rename(metadata)
        self.assertNotIn("recovery", self.call("run"))

    def test_missing_git_metadata_reports_recovery(self):
        metadata = self.project / ".git"
        retained = self.base / "retained-project-git"
        metadata.rename(retained)
        before = self.snapshot()
        report = self.call("run")
        self.assertEqual(report["next"], "recover-project-branch")
        self.assertEqual(report["recovery"]["reason"], "unavailable-project-git")
        self.assertIn(
            "Project branch recovery required",
            self.call("record", "late", "task", "Missing repository", "--rev", 1, bad=True)["error"],
        )
        self.assertEqual(self.snapshot(), before)
        retained.rename(metadata)
        self.assertNotIn("recovery", self.call("run"))

    def test_valid_linked_worktree_is_not_an_enclosing_repository(self):
        # The root check is about the actual checkout, not whether .git is a directory.
        original = self.base / "original-project"
        self.project.rename(original)
        from subprocess import run

        run(["git", "-C", str(original), "switch", "--detach"], check=True, capture_output=True)
        run(
            ["git", "-C", str(original), "worktree", "add", str(self.project), "goal-1"],
            check=True,
            capture_output=True,
        )
        self.assertTrue((self.project / ".git").is_file())
        self.assertEqual(git(self.home, "rev-parse", "--show-toplevel"), str(self.project))
        self.assertNotIn("recovery", self.call("run"))
