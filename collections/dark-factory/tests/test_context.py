import json

from support import ROOT, ControllerCase


class Memory(ControllerCase):
    def frame(self, **edits):
        doc = json.loads((ROOT / "examples/frame.json").read_text())
        doc.update(edits)
        return self.call("frame", self.data("intent", doc), "--rev", 1)

    def scout(self):
        for key, page, review in (
            ("timing", "survey", "review"),
            ("subscriptions", "automation", "automation-review"),
        ):
            self.call("scout", key, ROOT / f"examples/{page}.json", "--rev", 1)
            self.call("assess", key, ROOT / f"examples/{review}.json", "--rev", 1)

    def test_require_broader_evidence(self):
        self.assertEqual(self.call("run")["next"], "interpret-request")
        self.scout()
        decision = json.loads((ROOT / "examples/decision.json").read_text())
        self.call("choose", "plan", ROOT / "examples/decision.json", "--rev", 1, bad=True)
        self.frame()
        for change in (
            {"automation_search": "timing"},
            {"basis": "model memory"},
            {"limits": ""},
            {"source": ""},
            {"source": "not in the linked survey"},
            {"basis": "observed", "probe": "missing"},
        ):
            candidate = {**decision, "review": {**decision["review"], **change}}
            self.call("choose", "plan", self.data("candidate", candidate), "--rev", 1, bad=True)
        self.call("choose", "plan", ROOT / "examples/decision.json", "--rev", 1)
        self.assertEqual(self.call("run")["next"], "pre-mortem")

    def test_resume_reopen_and_revise(self):
        self.frame(request="private original wording")
        self.scout()
        self.call("choose", "plan", ROOT / "examples/decision.json", "--rev", 1)
        self.call("record", "impl", "task", "Make it work", "--after", "plan", "--rev", 1)
        summary = self.call("recap")
        self.assertEqual(summary["settled"], ["One reminder per person."])
        self.assertEqual(summary["request"], "private original wording")
        self.assertIn("recurrence exceptions", summary["terms"])
        self.assertIn("offline", summary["unknowns"][0].lower())
        self.assertEqual(summary["recommendations"][0]["key"], "plan")
        context = self.project / "specifications/context.json"
        self.assertNotIn("private original wording", context.read_text())
        self.assertNotIn("abc123", context.read_text())
        self.assertIn("native date handling", context.read_text())
        self.call("reopen", "plan", "Supplier added a setting", "--rev", 0, bad=True)
        self.call("reopen", "plan", "Supplier added a setting", "--rev", 1)
        status = self.call("run")
        self.assertEqual(status["revision"], 1)
        self.assertEqual(status["next"], "scout-automation")
        self.assertIn("impl", status["revalidate"])
        self.assertIn("Supplier added a setting", json.dumps(status["recap"]))
        self.assertNotIn("native date handling", context.read_text())
        self.call("choose", "plan", ROOT / "examples/decision.json", "--rev", 1, bad=True)
        stale = json.loads((ROOT / "examples/decision.json").read_text())
        stale["changed_because"] = "The previous source says so"
        error = self.call("choose", "plan", self.data("stale", stale), "--rev", 1, bad=True)
        self.assertIn("after reopening", error["error"])
        self.call("scout", "settings", ROOT / "examples/automation.json", "--rev", 1)
        self.call("assess", "settings", ROOT / "examples/automation-review.json", "--rev", 1)
        d = json.loads((ROOT / "examples/decision.json").read_text())
        d["review"]["automation_search"] = "settings"
        d["review"]["handoff"] = "Use the new setting."
        d["changed_because"] = "The new setting handles rescheduling."
        old_citation = {
            **d,
            "review": {**d["review"], "source": "example/reminders@abc123/src/calendar.py#L20"},
        }
        error = self.call("choose", "plan", self.data("old-source", old_citation), "--rev", 1, bad=True)
        self.assertIn("Recheck the cited source", error["error"])
        self.call("choose", "plan", self.data("new", d), "--rev", 1)
        self.assertIn("new setting", context.read_text())
        self.assertIn("new setting", json.dumps(self.call("recap")))
        self.assertEqual(self.call("run")["revalidate"], ["impl"])

    def test_silence_does_not_remove_constraints(self):
        self.frame()
        self.call("resolve", "factory-intent", "forgot", "--rev", 1, bad=True)
        self.call(
            "change",
            "Another direction",
            "--reason",
            "Already handled elsewhere",
            "--confirmed",
            "--rev",
            1,
        )
        recap = self.call("recap")
        self.assertEqual(recap["previous_constraints"], ["One reminder per person."])
        self.assertEqual(recap["change_reason"], "Already handled elsewhere")
        original = json.loads((ROOT / "examples/frame.json").read_text())
        updated = self.data("new", {**original, "constraints": []})
        self.call("frame", updated, "--rev", 2, bad=True)
        self.call("frame", updated, "--rev", 2, "--confirmed")
        self.assertEqual(self.call("recap")["settled"], [])

    def test_guidance_drift(self):
        template = self.project / "AGENTS.md"
        template.write_text("Old advice. Mandate the original prototype.")
        self.assertEqual(self.call("run")["next"], "reconcile-guidance")
        self.call("worker", "--rev", 1, "--", "true", bad=True)
        self.call("save", "bad guidance", "--rev", 1, bad=True)
        self.call("sync-guidance", "--rev", 0, bad=True)
        self.call("sync-guidance", "--rev", 1)
        self.assertNotIn("Old advice", template.read_text())
        copies = list((self.home / "guidance-backups").rglob("AGENTS.md"))
        self.assertEqual(len(copies), 1)
        self.assertIn("Old advice", copies[0].read_text())
        self.assertFalse(self.call("run")["guidance_drift"])
        self.assertEqual(self.call("sync-guidance", "--rev", 1)["updated"], [])

    def test_change_check_and_observation(self):
        from factory.operations import approval

        self.frame()
        self.scout()
        self.call(
            "record",
            "probe",
            "observation",
            "Changed a date after import. One reminder arrived.",
            "--rev",
            1,
        )
        doc = json.loads((ROOT / "examples/decision.json").read_text())
        doc["review"].update(basis="observed", probe="probe", change_check="reschedule")
        self.call("choose", "plan", self.data("doc", doc), "--needs", "alert", "--rev", 1)
        rev = self.call("history")["revisions"][0]
        path = self.home / "policy.json"
        check = {"name": "startup", "covers": ["book", "alert"], "command": ["true"], "stdout": ""}
        policy = {"revision": 1, "checks": [check]}
        path.write_text(json.dumps(policy))
        with self.assertRaisesRegex(ValueError, "reschedule"):
            approval(self.home, rev)
        check.update(name="reschedule", covers=["book"])
        policy["checks"].append({**check, "name": "ordinary", "covers": ["alert"]})
        path.write_text(json.dumps(policy))
        with self.assertRaisesRegex(ValueError, "reschedule"):
            approval(self.home, rev)
        check["covers"] = ["book", "alert"]
        path.write_text(json.dumps(policy))
        approval(self.home, rev)
        self.call("record", "done", "outcome", "Looks good", "--rev", 1)
        self.call("record", "probe", "observation", "Two reminders arrived.", "--rev", 1)
        self.assertEqual(self.call("run")["revalidate"], ["plan", "done"])

    def test_pagination_is_one_search(self):
        self.frame()
        for key, query in [
            ("timing", '{"query":"calendar updates", "offset":0}'),
            ("subscriptions", '{"offset":10,"query":"Calendar   Updates"}'),
        ]:
            page = json.loads((ROOT / "examples/automation.json").read_text())
            self.call("scout", key, self.data("page", {**page, "query": query}), "--rev", 1)
            self.call("assess", key, ROOT / "examples/automation-review.json", "--rev", 1)
        self.assertEqual(self.call("run")["next"], "scout-automation")
        self.call("choose", "plan", ROOT / "examples/decision.json", "--rev", 1, bad=True)

    def test_managed_guidance_does_not_follow_links(self):
        doc = self.project / "specifications/context.json"
        other = self.base / "notes"
        other.write_text("unchanged")
        doc.unlink()
        doc.symlink_to(other)
        self.call("sync-guidance", "--rev", 1, bad=True)
        self.assertEqual(other.read_text(), "unchanged")

    def test_existing_workspace_recovers_guidance_without_touching_other_docs(self):
        (self.project / "AGENTS.md").write_text("Earlier bootstrap")
        nested = self.project / "src/AGENTS.md"
        nested.write_text("Run local module tests.")
        doc = self.project / "specifications/context.json"
        doc.unlink()
        self.assertIn("specifications/context.json", self.call("run")["guidance_drift"])
        self.call("sync-guidance", "--rev", 1)
        self.assertFalse(json.loads(doc.read_text())["framed"])
        self.frame()
        self.assertTrue(json.loads(doc.read_text())["framed"])
        self.assertEqual(nested.read_text(), "Run local module tests.")
        self.assertEqual(self.call("run")["next"], "scout-solutions")

    def test_reinterpretation_preserves_history_and_revokes_old_handoff(self):
        self.frame()
        self.scout()
        self.call("choose", "plan", ROOT / "examples/decision.json", "--rev", 1)
        self.assertTrue(self.frame()["unchanged"])
        self.assertFalse(self.call("run")["revalidate"])
        self.frame(assumptions=["The existing calendar might suffice."])
        self.assertEqual(self.call("run")["revalidate"], ["plan"])
        public = json.loads((self.project / "specifications/context.json").read_text())
        self.assertEqual(public["active_approaches"], {})
        self.assertEqual(public["pending_review"], ["plan"])
        self.assertNotIn("might suffice", json.dumps(public))
        self.assertIn("Building a scheduler", json.dumps(self.call("history")))
