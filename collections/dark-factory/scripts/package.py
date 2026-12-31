"""Publish deterministic local skill bundles. Every bundle carries the same self-contained controller."""

import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)
    return stream.getvalue()


def package(destination):
    destination.mkdir(parents=True, exist_ok=True)
    source = {
        p.relative_to(ROOT).as_posix(): p.read_bytes()
        for p in (ROOT / "factory").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    app = archive(
        {**source, "__main__.py": b"from factory.__main__ import main\nraise SystemExit(main())\n"}
    )
    (destination / "dark.pyz").write_bytes(app)
    manifest = json.loads((ROOT / "bundles.json").read_text())
    for selected in ["all", *(key for key in manifest if key != "shared")]:
        groups = {
            k: names for k, names in manifest.items() if selected == "all" or k in ("shared", selected)
        }
        contents = {
            "dark.pyz": app,
            "GUIDE.md": (ROOT / "GUIDE.md").read_bytes(),
            "README.md": (ROOT / "README.md").read_bytes(),
            "AGENTS.md": (ROOT / "AGENTS.md").read_bytes(),
            "bundles.json": json.dumps(groups, indent=2).encode(),
        }
        for name in [name for names in groups.values() for name in names]:
            path = f"skills/{name}/SKILL.md"
            contents[path] = (ROOT / path).read_bytes()
        for f in (ROOT / "examples").glob("*.json"):
            contents["examples/" + f.name] = f.read_bytes()
        (destination / f"dark-factory-{selected}.zip").write_bytes(archive(contents))


if __name__ == "__main__":
    package(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
