from support import ControllerCase

from factory import core


class Journeys(ControllerCase):
    def test_generated_and_enforced(self):
        p = dict(
            revision=1,
            checks=[dict(name="test", command=["true"], stdout="", covers=["book", "alert"])],
        )
        case = dict(
            id="keyboard",
            covers=["book", "alert"],
            kind="ui",
            command=["cat"],
            input={"focus": "send", "pixels": "same", "state": "sent", "after_change": "sent"},
        )
        case["expected"] = case["input"].copy()
        p["journeys"] = [case]
        core.write(self.home / "policy.json", p)
        self.call("journeys", "--rev", 1, bad=True)
        m = {
            k: dict(
                reach="start",
                expect="OK",
                edge="new",
                misleading="exit",
                recover="retry",
                dependencies="none",
                check="test",
            )
            for k in ["book", "alert"]
        }
        self.call("feature-map", self.data("map", m), "--rev", 1)
        self.assertEqual(self.call("journeys", "--rev", 1)["passed"], ["keyboard"])
        self.assertTrue((self.home / "verification/SKILL.md").exists())
        case["input"]["focus"] = "lost"
        core.write(self.home / "policy.json", p)
        self.assertIn("keyboard", self.call("journeys", "--rev", 1, bad=True)["error"])
        from factory import operations

        with self.assertRaises(ValueError):
            operations.run_checks(self.home, self.project, p)
