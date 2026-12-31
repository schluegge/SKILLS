import json

from support import ControllerCase


class Mutations(ControllerCase):
    def test_five_faults(self):
        source = """values = ["first", "second"]
limit = 2
if len(values) <= limit:
    print(",".join(values))
"""
        path = self.project / "behavior.py"
        path.write_text(source)
        self.call("save", "Record fixture", "--rev", 1)
        policy = {
            "revision": 1,
            "checks": [
                {
                    "name": "consumer",
                    "command": ["python3", "behavior.py"],
                    "covers": ["book", "alert"],
                    "stdout": "first,second\n",
                }
            ],
        }
        (self.home / "policy.json").write_text(json.dumps(policy))
        row = {
            "reach": "start",
            "expect": "two events",
            "edge": "at limit",
            "misleading": "exit 0",
            "recover": "retry",
            "dependencies": "queue",
            "check": "consumer",
        }
        self.call("feature-map", self.data("map", {"alert": row}), "--rev", 1, bad=True)
        self.call("feature-map", self.data("map", {"alert": row, "book": row}), "--rev", 1)
        rule = {
            "instruction": "Preserve order",
            "kind": "invariant",
            "reason": "consumer contract",
            "check": "consumer",
        }
        self.call("rules", self.data("rules", [rule]), "--rev", 1)
        faults = [
            ("boundary", "<=", "<"),
            ("capacity", "limit = 2", "limit = 1"),
            ("ordering", "join(values)", "join(reversed(values))"),
            ("encoding", '","', '";"'),
            ("duplicate", "second", "first"),
        ]
        changes = [
            {"id": key, "file": "behavior.py", "before": a, "after": b, "check": "consumer"}
            for key, a, b in faults
        ]
        result = self.call("mutate", self.data("faults", changes), "--rev", 1)
        self.assertEqual(result["detected"], {key: True for key, _, _ in faults})
        self.assertEqual(path.read_text(), source)
        changes[0]["file"] = "../policy.json"
        self.call("mutate", self.data("faults", changes), "--rev", 1, bad=True)
