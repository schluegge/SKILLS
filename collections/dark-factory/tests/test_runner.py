import time

from support import ControllerCase

from factory import core


class Runner(ControllerCase):
    def setUp(self):
        super().setUp()
        self.policy = dict(
            revision=1,
            checks=[dict(name="report", command=["true"], stdout="", covers=["book", "alert"])],
            runner=dict(
                actions={"trial": ["python3", "-c", "import sys;print(sys.stdin.read())"]},
                calls=3,
                parallel=2,
                expires=time.time() + 180,
            ),
        )
        core.write(self.home / "policy.json", self.policy)

    def step(self, action, *args, bad=False):
        return self.call("runner", action, "--rev", "1", *args, bad=bad)

    def add(self, key, after=None, **kwargs):
        return self.step(
            "enqueue",
            self.data("input", dict(key=key, action="trial", after=after or [], input=key)),
            **kwargs,
        )

    def test_graph(self):
        self.add("first")
        self.add("first")
        self.add("second", ["first"])
        self.add("first", ["second"], bad=True)
        self.step("pause")
        self.assertEqual(self.step("tick")["used"], 0)
        self.step("resume")
        result = self.step("drain")
        self.assertEqual(result["used"], 2)
        self.assertEqual(result["jobs"]["second"]["status"], "done")
        self.assertEqual(self.step("tick")["used"], 2)
        self.assertFalse((self.project / "runner.json").exists())

    def test_crash_and_revoke(self):
        self.add("first")
        p = self.home / "runner.json"
        q = core.load(p)
        q["jobs"]["first"].update(status="running", lease=0)
        core.write(p, q)
        self.assertEqual(self.step("tick")["jobs"]["first"]["status"], "uncertain")
        self.step("retry", "--key", "first", bad=True)
        self.step("retry", "--key", "first", "--confirmed")
        self.policy["runner"]["calls"] = 1
        core.write(self.home / "policy.json", self.policy)
        self.assertEqual(self.step("tick")["jobs"]["first"]["status"], "stale")
        self.step(
            "enqueue", self.data("unsafe", dict(key="new", action="trial", command=["false"])), bad=True
        )

    def test_budget_and_cancel(self):
        self.policy["runner"]["calls"] = 1
        core.write(self.home / "policy.json", self.policy)
        for k in ("one", "two", "three"):
            self.add(k)
        self.step("cancel", "--key", "three")
        r = self.step("drain")
        self.assertEqual(
            (r["used"], r["jobs"]["two"]["status"], r["jobs"]["three"]["status"]),
            (1, "queued", "cancelled"),
        )

    def test_stale(self):
        self.add("first")
        state = core.load(self.home / "state.json")
        state["revisions"].append(core.new_revision(2, "Changed", {"new": "new"}))
        core.write(self.home / "state.json", state)
        self.step("tick", bad=True)
        self.assertEqual(self.call("runner", "status", "--rev", "2")["jobs"], {})

    def test_external_requires_grant_and_receipt(self):
        grant = self.policy["runner"]
        grant.update(budget_cents=5)
        action = dict(
            max_cents=5,
            allow_external=False,
            bridge=[
                "/usr/bin/python3",
                "-c",
                "import json,sys; p=json.load(sys.stdin);print(json.dumps(dict(**p,cents=4,output='proposal')))",
            ],
        )
        grant["actions"]["trial"] = action
        core.write(self.home / "policy.json", self.policy)
        self.add("blocked")
        self.step("tick", bad=True)
        action["allow_external"] = True
        core.write(self.home / "policy.json", self.policy)
        self.add("approved")
        self.add("expensive")
        result = self.step("drain")
        self.assertEqual([j["status"] for j in result["jobs"].values()], ["stale", "done", "queued"])
        self.assertEqual(result["spent_limit"], 5)

    def test_inflight_cancel_holds_capacity(self):
        self.policy["runner"]["parallel"] = 1
        core.write(self.home / "policy.json", self.policy)
        self.add("first")
        self.add("second")
        path = self.home / "runner.json"
        q = core.load(path)
        q["jobs"]["first"].update(status="running", lease=time.time() + 180, ticket="fake")
        core.write(path, q)
        self.step("cancel", "--key", "first")
        self.assertEqual(self.step("tick")["jobs"]["second"]["status"], "queued")
        from factory import runner

        runner.worker(self.home, 1, ("first", "fake", ["false"], self.base, None))
        r = self.step("tick")
        self.assertEqual(r["jobs"]["first"]["status"], "cancelled")
        self.assertEqual(r["jobs"]["second"]["status"], "done")

    def test_incomplete_receipt_holds_dependents(self):
        grant = self.policy["runner"]
        grant["budget_cents"] = 5
        grant["actions"]["trial"] = dict(
            max_cents=2,
            allow_external=True,
            bridge=[
                "/usr/bin/python3",
                "-c",
                "import json,sys; p=json.load(sys.stdin);print(json.dumps(dict(**p,cents=1)))",
            ],
        )
        core.write(self.home / "policy.json", self.policy)
        self.add("first")
        self.add("second", ["first"])
        r = self.step("drain")
        self.assertEqual(r["jobs"]["first"]["status"], "uncertain")
        self.assertEqual(r["jobs"]["second"]["status"], "queued")
