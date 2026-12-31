"""Public workbench exercise; missing native tools are not a C qualification."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent / "c17-ctest"


class C17Reference(unittest.TestCase):
    def exercise(self, root):
        return subprocess.run(
            ["sh", "automation/check-c17.sh"],
            cwd=root,
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )

    def test_native_program_and_missing_required_case(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "project with spaces"
            shutil.copytree(FIXTURE, root)
            good = self.exercise(root)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            self.assertIn("Ran elapsed.invalid, elapsed.minute, elapsed.remainder", good.stdout)

            roster = root / "CMakeLists.txt"
            roster.write_text(
                roster.read_text().replace("ITEMS minute remainder invalid", "ITEMS minute invalid")
            )
            missing = self.exercise(root)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("Required CTest roster missing", missing.stderr)

    def test_correct_text_but_wrong_process_status(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "project"
            shutil.copytree(FIXTURE, root)
            source = root / "src/main.c"
            source.write_text(source.read_text().replace("return 0;", "return 3;"))
            wrong = self.exercise(root)
            self.assertNotEqual(wrong.returncode, 0)
            self.assertIn("Actual executable failed", wrong.stdout + wrong.stderr)


if __name__ == "__main__":
    missing = [
        x
        for x in ("sh", "cc", "cmake", "ctest", "make", "mktemp", "python3")
        if not shutil.which(x)
    ]
    if missing:
        raise SystemExit("UNEXERCISED: missing native tool(s): " + ", ".join(missing))
    unittest.main()
