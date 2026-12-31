"""Exercise history with real disposable Git commits and the actual privacy gate."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import manage

# Construct fixtures without putting disallowed literal addresses in public history.
USER = "operator@example.org"
SERVICE = "@".join(("noreply", "github.com"))
PRIVATE = "@".join(("private", "mail.invalid"))
OTHER = "@".join(("person", "github.com"))


class TestHistory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-b", "dev")
        (self.root / "README.md").write_text("# Synthetic repository\n")
        self.git("add", "README.md")
        self.tree = self.git("write-tree")
        self.base = self.commit()
        self.head = self.commit(self.base)
        self.merge = self.commit(self.base, self.head, committer=SERVICE)

    def git(self, *args, env=None):
        return subprocess.check_output(
            ["git", *args], cwd=self.root, env=env, stderr=subprocess.PIPE, text=True
        ).strip()

    def commit(
        self,
        *parents,
        author=USER,
        committer=USER,
        name="GitHub",
        author_name="Fixture author",
        message="Synthetic fixture",
    ):
        args = ["commit-tree", self.tree, "-m", message]
        for parent in parents:
            args += ["-p", parent]
        env = {
            **os.environ,
            "GIT_AUTHOR_NAME": author_name,
            "GIT_AUTHOR_EMAIL": author,
            "GIT_COMMITTER_NAME": name,
            "GIT_COMMITTER_EMAIL": committer,
        }
        return self.git(*args, env=env)

    def commit_contents(self, content):
        (self.root / "README.md").write_text(content)
        self.git("add", "README.md")
        self.tree = self.git("write-tree")

    def check(self, sha):
        self.git("update-ref", "HEAD", sha)
        with patch.object(manage, "ROOT", self.root):
            manage.history()

    def rejected(self, sha):
        with self.assertRaisesRegex(ValueError, "Review email"):
            self.check(sha)

    def test_exact_merge_checks_history_and_preserves_scanner(self):
        scan = manage.scan

        def observe(root):
            self.assertTrue((root / self.merge / "README.md").is_file())
            for commit in (self.merge, self.base, self.head):
                content = (root / commit / ".message.txt").read_text()
                expected = self.git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", commit)
                self.assertEqual(content, expected)
            self.assertIn(SERVICE, (root / self.merge / ".message.txt").read_text())
            scan(root)

        with patch.object(manage, "scan", side_effect=observe) as observer:
            self.check(self.merge)
            observer.assert_called_once()

    def test_safe_ordinary_commit_still_checks(self):
        self.check(self.head)

    def test_service_commits_remain_safe_in_later_push_history(self):
        # GitHub.com also creates ordinary web commits and permanent PR merges.
        web = self.commit(self.base, committer=SERVICE)
        merge = self.commit(self.base, web, committer=SERVICE)
        later = self.commit(merge)
        self.check(web)
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "push"}):
            self.check(later)

    def test_other_metadata_never_ignored(self):
        for options in [
            {"author": PRIVATE},
            {"author": SERVICE},
            {"author_name": PRIVATE},
            {"author_name": SERVICE},
            {"committer": OTHER},
            {"committer": PRIVATE},
            {"name": PRIVATE},
            {"name": SERVICE},
            {"name": f"GitHub {PRIVATE}"},
            {"name": "Unexpected service name"},
            {"message": f"Contact {PRIVATE}"},
            {"message": f"Copy of {SERVICE}"},
        ]:
            with self.subTest(field=next(iter(options))):
                merge = self.commit(self.base, self.head, **({"committer": SERVICE} | options))
                self.rejected(merge)

    def test_prior_privacy_and_merged_content_still_checked(self):
        head = self.commit(self.base, author=PRIVATE)
        merge = self.commit(self.base, head, committer=SERVICE)
        self.rejected(merge)
        self.commit_contents(f"# Synthetic contact\n{PRIVATE}\n")
        merge = self.commit(self.base, self.head, committer=SERVICE)
        self.rejected(merge)

    def test_removed_historical_content_still_checked(self):
        tree = self.tree
        self.commit_contents(f"# Synthetic contact\n{PRIVATE}\n")
        old = self.commit(self.base)
        self.tree = tree
        head = self.commit(old)
        merge = self.commit(self.base, head, committer=SERVICE)
        self.rejected(merge)

    def test_service_address_is_not_general_content_exception(self):
        self.commit_contents(f"# Reference\n{SERVICE}\n")
        merge = self.commit(self.base, self.head, committer=SERVICE)
        self.rejected(merge)
        self.commit_contents("# Synthetic repository\n")
        (self.root / SERVICE).write_text("Fixture")
        self.git("add", SERVICE)
        self.tree = self.git("write-tree")
        merge = self.commit(self.base, self.head, committer=SERVICE)
        self.rejected(merge)
