"""A pre-existing destination branch must stop a pivot before it captures work."""

from support import ControllerCase

from factory.core import git


class PivotCollision(ControllerCase):
    def check_collision(self, branch, revision, argv, setup=None):
        if setup:
            setup()
        elif branch is None:
            git(self.home, "update-ref", f"refs/factory/checkpoints/{revision}", "HEAD")
        else:
            git(self.home, "branch", branch)
        staged = self.project / "owner note.txt"
        staged.write_text("staged only\n")
        git(self.home, "add", "--", staged.name)
        staged.write_text("different unstaged edit\n")
        pending = self.project / "untracked ø.txt"
        pending.write_text("not staged\n")

        def observe():
            return (
                (self.home / "state.json").read_bytes(),
                git(self.home, "for-each-ref", "--format=%(refname) %(objectname)"),
                git(self.home, "ls-files", "--stage"),
                git(self.home, "branch", "--show-current"),
                staged.read_bytes(),
                pending.read_bytes(),
            )

        before = observe()
        error = self.call(*argv, "--confirmed", "--rev", revision, bad=True)
        self.assertEqual(observe(), before)
        self.assertIn("already occupied", error["error"])

    def test_change_refuses_existing_destination_without_side_effects(self):
        self.check_collision("goal-2", 1, ("change", "Use a different format"))

    def test_restore_refuses_nested_destination_without_side_effects(self):
        self.call("change", "Use a different format", "--confirmed", "--rev", 1)
        self.check_collision("goal-3/work", 2, ("restore", 1))

    def test_orphaned_checkpoint_is_not_replaced_by_retry(self):
        # A previous change can publish this ref and then stop before creating goal-2.
        self.check_collision(None, 1, ("change", "Another goal"))

    def test_packed_checkpoint_ancestor_is_not_rewritten(self):
        def setup():
            git(self.home, "update-ref", "refs/factory/checkpoints", "HEAD")
            git(self.home, "pack-refs", "--all")

        self.check_collision(None, 1, ("change", "Another goal"), setup)

    def test_dangling_checkpoint_ref_is_not_followed(self):
        ref = "refs/factory/checkpoints/1"
        target = "refs/heads/no-such-owner-branch"
        self.check_collision(
            None, 1, ("change", "Another goal"), lambda: git(self.home, "symbolic-ref", ref, target)
        )
        self.assertEqual(git(self.home, "symbolic-ref", ref), target)
        self.assertFalse(git(self.home, "branch", "--list", "no-such-owner-branch"))

    def test_dangling_destination_branch_is_not_activated(self):
        ref = "refs/heads/goal-2"
        target = "refs/heads/no-such-owner-branch"
        self.check_collision(
            None, 1, ("change", "Another goal"), lambda: git(self.home, "symbolic-ref", ref, target)
        )
        self.assertEqual(git(self.home, "symbolic-ref", ref), target)
        self.assertFalse(git(self.home, "branch", "--list", "no-such-owner-branch"))

    def test_similar_prefix_is_not_a_collision(self):
        git(self.home, "branch", "goal-20")
        self.call("change", "Use a different format", "--confirmed", "--rev", 1)
        self.assertEqual(self.call("run")["revision"], 2)

    def test_refused_restore_can_retry_after_ignored_owner_file_is_moved(self):
        guard = self.project / "guard"
        guard.write_text("first goal file\n")
        self.call("change", "Another goal", "--confirmed", "--rev", 1)
        first = git(self.home, "rev-parse", "refs/factory/checkpoints/1")
        git(self.home, "rm", "--cached", "--", guard.name)
        with (self.project / ".gitignore").open("a") as stream:
            stream.write("\nguard\n")
        guard.write_text("ignored owner file\n")
        prior = (self.home / "state.json").read_bytes()
        self.assertIn(
            "would be overwritten",
            self.call("restore", 1, "--confirmed", "--rev", 2, bad=True)["error"],
        )
        self.assertEqual((self.home / "state.json").read_bytes(), prior)
        self.assertEqual(guard.read_text(), "ignored owner file\n")
        self.assertEqual(git(self.home, "branch", "--show-current"), "goal-2")
        self.assertEqual(git(self.home, "rev-parse", "refs/factory/checkpoints/1"), first)
        rolled_back = git(self.home, "rev-parse", "HEAD")
        self.assertFalse(git(self.home, "ls-tree", "HEAD", "--", guard.name))
        orphan = git(self.home, "for-each-ref", "--format=%(refname)", "refs/factory/checkpoints/2")
        self.assertFalse(git(self.home, "branch", "--list", "goal-3"))
        retained = guard.with_name("guard-saved")
        guard.rename(retained)
        result = self.call("restore", 1, "--confirmed", "--rev", 2)
        self.assertFalse(orphan)
        self.assertEqual(result["restored"], 1)
        self.assertEqual(result["revision"], 3)
        self.assertEqual(guard.read_text(), "first goal file\n")
        # The next confirmed switch captures the moved owner file in goal 2.
        self.assertEqual(
            git(self.home, "show", "refs/factory/checkpoints/2:guard-saved"), "ignored owner file"
        )
        self.assertEqual(git(self.home, "rev-parse", "refs/factory/checkpoints/2^"), rolled_back)
