"""Integration controls for the Node-specific test command written by init."""

import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT


class NodeGate(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node required for reporter event controls")
    def test_reporter_event_contract(self):
        subprocess.run(
            ["node", "--test", "tests/node_reporter_contract.mjs"],
            cwd=ROOT,
            check=True,
            timeout=30,
        )

    @unittest.skipUnless(shutil.which("node"), "Node required to execute the generated CI command")
    def test_registered_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "instance"
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "factory",
                    "--home",
                    str(home),
                    "init",
                    "Gate",
                    "--profile",
                    "node",
                    "--offline",
                ],
                cwd=ROOT,
                capture_output=True,
                check=True,
                timeout=30,
            )
            project = home / "project"
            ci = (project / ".github/workflows/checks.yml").read_text()
            (command,) = [
                line.split("- run: ", 1)[1] for line in ci.splitlines() if "- run: node --test" in line
            ]
            case = project / "tests" / "example.test.mjs"
            fixtures = [
                (None, [], False),
                ("", [], False),
                ("suite('empty', () => {})", [], False),
                ("test('good', () => assert.equal(2 + 2, 4))", [], True),
                ("test('bad', () => assert.fail())", [], False),
                ("test.skip('skipped', () => assert.fail())", [], False),
                ("test.todo('later')", [], False),
                ("test('ignored', () => assert.fail())", ["--test-name-pattern=never_match"], False),
                ("test('good', () => {}); test.skip('other', () => {})", [], True),
                ("test('good', () => {}); test('bad', () => assert.fail())", [], False),
            ]
            for body, options, expected in fixtures:
                with self.subTest(body=body, options=options):
                    if body is not None:
                        case.write_text(
                            "import { test, suite } from 'node:test';\n"
                            "import assert from 'node:assert/strict';\n" + body
                        )
                    run = subprocess.run(
                        [*shlex.split(command), *options],
                        cwd=project,
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=15,
                    )
                    self.assertEqual(run.returncode == 0, expected, (run.stdout, run.stderr))
