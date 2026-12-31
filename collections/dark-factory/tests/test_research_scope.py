import json

from support import ROOT, ControllerCase

from factory.core import git


class ResearchScope(ControllerCase):
    def setUp(self):
        super().setUp()
        self.call("frame", ROOT / "examples/frame.json", "--rev", 1)
        for key, page, review in (
            ("timing", "survey", "review"),
            ("subscriptions", "automation", "automation-review"),
        ):
            self.call("scout", key, ROOT / f"examples/{page}.json", "--needs", "alert", "--rev", 1)
            self.call("assess", key, ROOT / f"examples/{review}.json", "--rev", 1)

    def scout(self, *scope):
        self.call("scout", "extra", ROOT / "examples/survey.json", *scope, "--rev", 1)

    def choose(self, *args, bad=False, revision=1):
        before = (self.home / "state.json").read_bytes()
        result = self.call(
            "choose", "plan", ROOT / "examples/decision.json", *args, "--rev", revision, bad=bad
        )
        if bad:
            self.assertEqual((self.home / "state.json").read_bytes(), before)
        return result

    def test_disjoint_work_can_progress_but_cannot_release(self):
        self.scout("--needs", "book")
        self.choose("--needs", "alert")
        self.assertIn("extra", self.call("run")["open_surveys"])
        git(self.home, "add", "-A")
        git(self.home, "commit", "-m", "Save synthetic scenario")
        self.assertIn("complete research", self.call("verify", "--rev", 1, bad=True)["error"])
        self.assertIn("Unreviewed", self.choose(bad=True)["error"])
        self.assertIn(
            "Unreviewed", self.choose("--needs", "alert", "--needs", "book", bad=True)["error"]
        )

    def test_explicit_and_indirect_edges_override_disjoint_tags(self):
        self.scout("--needs", "book")
        self.call("record", "bridge", "task", "Needs extra page", "--after", "extra", "--rev", 1)
        self.call("record", "outer", "task", "Needs bridge", "--after", "bridge", "--rev", 1)
        for key in ("extra", "bridge", "outer"):
            self.assertIn(
                "Unreviewed", self.choose("--needs", "alert", "--after", key, bad=True)["error"]
            )
        self.call("assess", "extra", ROOT / "examples/review.json", "--rev", 1)
        self.choose("--needs", "alert", "--after", "outer")
        self.call("resolve", "extra", "Page withdrawn", "--rev", 1)
        self.choose("--needs", "alert", "--after", "outer", bad=True)
        self.choose("--needs", "alert", "--after", "extra", bad=True)
        self.choose("--needs", "alert")

    def test_change_does_not_make_an_expired_survey_current(self):
        self.scout("--needs", "book")
        self.call("assess", "extra", ROOT / "examples/review.json", "--rev", 1)
        self.call(
            "change",
            "Change one expectation",
            "--need",
            "book=Reserve offline",
            "--need",
            "alert=Remind",
            "--confirmed",
            "--rev",
            1,
        )
        self.call("frame", ROOT / "examples/frame.json", "--rev", 2)
        self.choose("--needs", "alert", revision=2)
        self.choose("--needs", "alert", "--after", "extra", revision=2, bad=True)
        self.assertIn("Unreviewed", self.choose("--needs", "book", revision=2, bad=True)["error"])
        self.choose("--needs", "alert", revision=1, bad=True)

    def test_implicit_ancestry_and_later_invalidation(self):
        self.scout("--needs", "book")
        self.call("record", "bridge", "task", "Needs extra page", "--after", "extra", "--rev", 1)
        self.call(
            "scout",
            "overlap",
            ROOT / "examples/survey.json",
            "--needs",
            "alert",
            "--after",
            "bridge",
            "--rev",
            1,
        )
        self.call("assess", "overlap", ROOT / "examples/review.json", "--rev", 1)
        for link in ((), ("--after", "overlap")):
            self.assertIn("Unreviewed", self.choose("--needs", "alert", *link, bad=True)["error"])
        self.call("assess", "extra", ROOT / "examples/review.json", "--rev", 1)
        self.choose("--needs", "alert")
        records = json.loads((self.home / "state.json").read_text())["revisions"][-1]["records"]
        self.assertEqual(
            set(records["plan"]["admission_surveys"]), {"timing", "subscriptions", "overlap"}
        )
        self.assertIn("overlap", records["plan"]["after"])
        self.assertNotIn("extra", records["plan"]["after"])
        context = json.loads((self.project / "specifications/context.json").read_bytes())
        self.assertNotIn("admission_surveys", context)
        self.assertNotIn("admission_surveys", json.dumps(context))
        self.call("assess", "extra", ROOT / "examples/review.json", "--rev", 1)
        self.assertTrue({"overlap", "bridge", "plan"}.issubset(self.call("run")["revalidate"]))
        # Reassessing the leaf does not automatically revalidate its former dependents.
        self.call("record", "bridge", "task", "Rechecked extra page", "--after", "extra", "--rev", 1)
        self.call("assess", "overlap", ROOT / "examples/review.json", "--rev", 1)
        self.choose("--needs", "alert")
        self.call("resolve", "extra", "Withdraw leaf", "--rev", 1)
        self.call("assess", "overlap", ROOT / "examples/review.json", "--rev", 1)
        self.assertIn("plan", self.call("run")["revalidate"])
        self.assertIn("Verify dependencies", self.choose("--needs", "alert", bad=True)["error"])

    def test_global_implicit_seed_and_cycles_are_conservative(self):
        self.scout("--needs", "book")
        self.call("scout", "glob", ROOT / "examples/survey.json", "--after", "extra", "--rev", 1)
        self.call("assess", "glob", ROOT / "examples/review.json", "--rev", 1)
        self.assertIn("Unreviewed", self.choose("--needs", "alert", bad=True)["error"])
        self.call("assess", "extra", ROOT / "examples/review.json", "--rev", 1)
        self.choose("--needs", "alert")
        self.call(
            "scout",
            "followup",
            ROOT / "examples/survey.json",
            "--needs",
            "alert",
            "--after",
            "plan",
            "--rev",
            1,
        )
        self.call("assess", "followup", ROOT / "examples/review.json", "--rev", 1)
        self.assertIn("Circular dependency", self.choose("--needs", "alert", bad=True)["error"])
