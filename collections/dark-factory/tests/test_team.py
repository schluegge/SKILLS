from support import ControllerCase

from factory import core, team


class Competition(ControllerCase):
    def test_blind_review_and_limit(self):
        rev = core.latest(self.call("history"))
        rev["feature-map"] = {
            k: dict(
                reach="start",
                expect="OK",
                edge="new",
                misleading="exit",
                recover="retry",
                dependencies="none",
                check="result",
            )
            for k in rev["needs"]
        }
        build = """import pathlib,sys
assert not pathlib.Path('../policy.json').exists()
assert not pathlib.Path('.git').exists()
assert sys.stdin.read()=='task'
pathlib.Path('answer').write_text(sys.argv[1])"""
        review = """import json,pathlib,sys
data=json.load(sys.stdin)
assert set(data)=={'task','candidates'}
assert set(data['candidates'])=={'A','B'}
assert not pathlib.Path('../policy.json').exists()
assert all(not pathlib.Path(c,'.git').exists() for c in data['candidates'])
print(json.dumps({'preferred':'A','reason':'synthetic preference'}))"""

        def agent(label, script, *args):
            return dict(model="fixture", context=label, command=["python3", "-c", script, *args])

        policy = dict(
            revision=1,
            risk="high",
            checks=[
                dict(name="result", command=["cat", "answer"], stdout="OK", covers=list(rev["needs"]))
            ],
            agents=dict(
                builders=[agent("one", build, "OK"), agent("two", build, "bad")],
                reviewers=[agent("three", review), agent("four", review)],
            ),
        )
        core.write(self.home / "policy.json", policy)
        with self.assertRaises(ValueError):
            team.authorize(self.home, rev, [], policy, "none")
        for _ in range(2):
            self.assertTrue(team.compete(self.home, rev, [], "task")["shared_models"])
            result = team.review(self.home, rev, [])
            self.assertEqual(result["failures"], [[], ["result"]])
            team.authorize(self.home, rev, [], policy, result["winner"]["digest"])
            with self.assertRaises(ValueError):
                team.authorize(self.home, rev, [], policy, "changed")
        with self.assertRaisesRegex(ValueError, "exhausted"):
            team.compete(self.home, rev, [], "task")
        self.assertFalse((self.project / "answer").exists())

    def test_synthesis_requires_fresh_review(self):
        rev = core.latest(self.call("history"))
        rev["feature-map"] = {
            k: dict(
                reach="start",
                expect="both",
                edge="new",
                misleading="exit",
                recover="retry",
                dependencies="none",
                check="both",
            )
            for k in rev["needs"]
        }

        def agent(label, script):
            return dict(model="fixture", context=label, command=["python3", "-c", script])

        reviewers = [
            agent(
                label,
                """import json,sys
print(json.dumps(dict(preferred=json.load(sys.stdin)['candidates'][0],reason='fixture')))""",
            )
            for label in ("a", "b")
        ]
        builders = [
            agent(
                label,
                f"open('{label}','w').write('{label}');import shutil;shutil.rmtree('automation');open('automation','w').write('file')",
            )
            for label in ("book", "alert")
        ]
        policy = dict(
            revision=1,
            risk="high",
            checks=[
                dict(
                    name="both",
                    command=["cat", "book", "alert"],
                    stdout="bookalert",
                    covers=list(rev["needs"]),
                )
            ],
            agents=dict(builders=builders, reviewers=reviewers),
        )
        core.write(self.home / "policy.json", policy)
        team.compete(self.home, rev, [], "task")
        self.assertFalse(team.review(self.home, rev, [])["passed"])
        with self.assertRaises(ValueError):
            team.synthesize(self.home, rev, [], {"../bad": 0, "alert": 1})
        with self.assertRaises(ValueError):
            team.synthesize(self.home, rev, [], {"automation": 0, "alert": 1})
        team.synthesize(self.home, rev, [], {"book": 0, "alert": 1})
        self.assertNotIn("verdict", rev["team"])
        self.assertTrue(team.review(self.home, rev, [])["passed"])
        with self.assertRaises(ValueError):
            team.synthesize(self.home, rev, [], {"book": 0, "alert": 1})
