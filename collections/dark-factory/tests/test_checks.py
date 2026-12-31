import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from factory import operations
from factory.core import write
from factory.intelligence import candidates, evaluate


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "project"
        self.project.mkdir()
        (self.home / "policy.json").write_text("private")

    def test_duplicates_and_unparsed(self):
        text = "Repository: sample/one\nLicense: unknown"
        raw = {
            "tool": "searchGitHub",
            "result": {"content": [{"text": t} for t in (text, text, "new format")]},
        }
        self.assertEqual([x["repo"] for x in candidates(raw)], ["sample/one", "sample/one", "unparsed"])

    def test_awesome_items(self):
        raw = {
            "tool": "get_awesome_items",
            "result": {
                "content": [{"text": "**URL**: https://example.com/a\n**URL**: https://example.com/b"}]
            },
        }
        self.assertEqual(len(candidates(raw)), 2)

    def test_scope_and_cost(self):
        base = {
            "case": "new",
            "passed": True,
            "profile": "concise",
            "cost": 9,
            "tokens": 80,
            "seconds": 5,
            "regressions": 0,
            "retries": 0,
        }
        path = self.home / "measurements.json"
        write(path, [base, {**base, "profile": "compressed", "cost": 1, "passed": False}])
        self.assertEqual(evaluate(path)["lowest_cost_without_regression"], "concise")
        write(path, [base, {**base, "profile": "ste", "case": "other"}])
        with self.assertRaises(ValueError):
            evaluate(path)

    def test_duplicate_benchmark_verdict_is_not_a_measurement(self):
        path = self.home / "metrics.json"
        metrics = '"case":"sample","tokens":1,"seconds":1,"retries":0,"regressions":0'
        reference = '{"profile":"concise","cost":2,"passed":true,' + metrics + "}"
        for verdicts in ('"passed":false,"passed":true', '"passed":true,"passed":false'):
            with self.subTest(verdicts=verdicts):
                candidate = '{"profile":"candidate","cost":1,' + verdicts + "," + metrics + "}"
                path.write_text(f"[{reference},{candidate}]")
                with self.assertRaisesRegex(ValueError, "Duplicate benchmark field"):
                    evaluate(path)

    def test_isolation(self):
        (self.project / ".git").mkdir()
        (self.project / ".git/config").write_text("private")
        with patch.dict(os.environ, {"SECRET_KEY_FOR_TESTS": "private"}):
            code, out, err = operations.sandbox(
                self.home,
                self.project,
                [
                    "python3",
                    "-c",
                    "import os; from pathlib import Path; print(Path('../policy.json').exists(), Path('.git/config').exists(), 'SECRET_KEY_FOR_TESTS' in os.environ); Path('built').touch()",
                ],
                write_access=True,
            )
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "False False False\n")
        self.assertTrue((self.project / "built").exists())

    def test_equivalence(self):
        cases = self.home / "cases.json"
        write(cases, ["unicode ß", "line\r\n", ""])
        cmd = ["python3", "-c", "import sys; print(sys.stdin.read())"]
        (self.home / "ref").mkdir()
        result = operations.compare(self.home, self.home / "ref", cmd, cmd, cases)
        self.assertTrue(result["equivalent"])
        self.assertEqual(result["cases"], 3)
        self.assertFalse(
            operations.compare(
                self.home, self.home / "ref", cmd, ["python3", "-c", "print(42)"], cases
            )["equivalent"]
        )

    def test_policy_requires_coverage(self):
        write(
            self.home / "policy.json",
            {
                "revision": 1,
                "checks": [
                    {"name": "incomplete", "covers": ["one"], "command": ["true"], "stdout": ""}
                ],
            },
        )
        with self.assertRaisesRegex(ValueError, "Cover"):
            operations.approval(self.home, {"revision": 1, "needs": {"one": "", "two": ""}})
