import json
from pathlib import Path

from support import ControllerCase

from factory import core, learning


class Trials(ControllerCase):
    def test_blind_trials(self):
        runner = """import json,pathlib,sys
assert list(json.load(sys.stdin))==['prompt']
print(json.dumps(dict(answer=pathlib.Path('SKILL.md').read_text().splitlines()[-1], **dict.fromkeys(json.loads(sys.argv[1]),1))))"""
        judge = """import sys,json
packet=json.load(sys.stdin)
assert set(packet['answers'])=={'A','B'}
assert not __import__('pathlib').Path('SKILL.md').exists()
print(json.dumps({k:dict(passed=v.startswith('ok'),evidence='checked') for k,v in packet['answers'].items()}))"""
        policy = {
            "revision": 1,
            "evaluation": {
                "runner": ["python3", "-c", runner, json.dumps(learning.METRICS)],
                "judge": ["python3", "-c", judge],
                "cases": [
                    dict(id=i, prompt="task" + i, rubric="expected", holdout=i == "b")
                    for i in ("a", "b")
                ],
            },
        }
        core.write(self.home / "policy.json", policy)
        start = "---\nname: demo\n---\n"
        data = dict(
            skill="demo",
            failure="unnecessary build",
            reason="reuse",
            before=start + "wrong\n",
            after=start + "ok\n",
        )
        result = self.call("experiment", self.data("input", data), "--rev", 1)
        self.assertTrue(result["won"])
        self.assertTrue(Path(result["patch"]).is_file())
        data["before"] = start + "ok too\n"
        result = self.call("experiment", self.data("input", data), "--rev", 1)
        self.assertFalse(result["won"])
        self.assertNotIn("patch", result)
        self.assertEqual(len(self.call("improve", "unnecessary question", "--rev", 1)["pending"]), 1)
