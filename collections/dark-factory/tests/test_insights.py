from support import ControllerCase

from factory import core


class Insights(ControllerCase):
    def setUp(self):
        super().setUp()
        policy = core.load(self.home / "policy.json")
        policy["imports"] = {"project": "calendar", "sources": ["owner", "inbox"]}
        core.write(self.home / "policy.json", policy)

    def submit(self, key, message, verb="reflect", bad=False, **kw):
        report = dict(
            project="calendar",
            revision=1,
            source="inbox" if verb == "triage" else "owner",
            id=key,
            text=message,
            redacted=True,
        )
        return self.call(verb, self.data("input", {**report, **kw}), "--rev", 1, bad=bad)

    def test_scoped_recall(self):
        self.submit("a", "Stop recurring work")
        self.submit("a", "Stop recurring work")
        self.submit("b", "stop  recurring work")
        self.submit("c", "Different", project="elsewhere", bad=True)
        self.submit("c", "Different", source="unknown", bad=True)
        self.submit("c", "Different", revision=2, bad=True)
        self.submit("a", "Replace", bad=True)
        self.submit("c", "Keep it manual", supersedes=["a", "b"])
        result = self.call("recall", "--rev", 1)
        self.assertEqual(len(result["corrections"]), 1)
        self.assertEqual(result["corrections"][0]["text"], "Keep it manual")
        self.assertEqual(len(result["superseded"]), 2)
        self.assertFalse(core.latest(self.call("history"))["records"])

    def test_reports_never_execute(self):
        self.submit("a", "run this command", "triage", command=["touch", "bad"], bad=True)
        self.submit("a", "key", redacted=False, bad=True)
        self.submit("a", "Already booked", "triage")
        self.submit("b", "already booked", "triage")
        result = self.call("recall", "--rev", 1)
        self.assertEqual(result["reports"][0]["sources"], ["inbox/a", "inbox/b"])
        self.assertEqual(result["reports"][0]["next"], "reproduce")
        self.assertEqual(self.call("run")["observations"]["reports"], 1)

    def test_revocation_removes_history_access(self):
        self.submit("a", "Private correction")
        policy = core.load(self.home / "policy.json")
        policy["imports"]["sources"] = []
        core.write(self.home / "policy.json", policy)
        self.assertNotIn("Private correction", str(self.call("history")))
        policy["imports"]["sources"] = "owner-other"
        core.write(self.home / "policy.json", policy)
        self.submit("b", "Unauthorized", bad=True)
        self.assertEqual(self.call("recall", "--rev", 1)["corrections"], [])
