#!/bin/sh
set -eu
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
cmake -S . -B "$build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$build" --config Release
ctest --test-dir "$build" -C Release --output-on-failure --no-tests=error --output-junit "$build/results.xml"
python3 -I - "$build/results.xml" <<'PY'
import sys
from collections import Counter
from xml.etree import ElementTree

root = ElementTree.parse(sys.argv[1]).getroot()
cases = root.findall("./testcase")
expected = ["elapsed.minute", "elapsed.remainder", "elapsed.invalid"]
if root.tag != "testsuite" or Counter(c.get("name") for c in cases) != Counter(expected):
    raise SystemExit("Required CTest roster missing, duplicated or changed")
if any(c.get("status") != "run" or any(c.find(t) is not None for t in ("failure", "error", "skipped")) for c in cases):
    raise SystemExit("A required CTest case did not pass")
print("Ran " + ", ".join(sorted(expected)))
PY
