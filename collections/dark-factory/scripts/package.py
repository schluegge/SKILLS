"""Build the edition and its seven compatibility profiles reproducibly."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory.distribution import archive, collect, runner_archive  # noqa: E402


def package(destination):
    destination.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "bundles.json").read_text())
    for selected in ["all", *(key for key in manifest if key != "shared")]:
        files = collect(selected)
        if selected == "all":
            (destination / "dark.pyz").write_bytes(files["dark.pyz"])
            worker = runner_archive(files["dark.pyz"])
            (destination / "dark-runner.pyz").write_bytes(worker)
            (destination / "dark-runner.zip").write_bytes(
                archive({"dark-runner.pyz": worker, "GUIDE.md": files["GUIDE.md"]})
            )
        (destination / f"dark-factory-{selected}.zip").write_bytes(archive(files))


if __name__ == "__main__":
    package(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
