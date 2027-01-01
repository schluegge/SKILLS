"""Make the same portable installation from an archive or a checkout."""

import io
import json
import zipfile
from pathlib import Path


def archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)
    return stream.getvalue()


def collect(selected="all"):
    root = Path(__file__).resolve().parents[1]
    if root.is_file():
        with zipfile.ZipFile(root) as z:
            return {
                "dark.pyz": root.read_bytes(),
                **{k[8:]: z.read(k) for k in z.namelist() if k.startswith("library/")},
            }
    groups = json.loads((root / "bundles.json").read_text())
    groups = {k: v for k, v in groups.items() if selected == "all" or k in ("shared", selected)}
    paths = [root / n for n in ("GUIDE.md", "AGENTS.md", "README.md")]
    paths.extend((root / "examples").glob("*.json"))
    for names in groups.values():
        for name in names:
            paths.extend(p for p in (root / "skills" / name).rglob("*") if p.is_file())
    docs = {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}
    docs["bundles.json"] = json.dumps(groups, indent=2).encode()
    src = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in (root / "factory").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    app = archive(
        {
            **src,
            **{"library/" + k: v for k, v in docs.items()},
            "__main__.py": b"from factory.__main__ import main\nraise SystemExit(main())\n",
        }
    )
    return {**docs, "dark.pyz": app}


def runner_archive(app):
    with zipfile.ZipFile(io.BytesIO(app)) as z:
        sources = {path: z.read(path) for path in z.namelist() if path.startswith("factory/")}
    sources["__main__.py"] = b"""import argparse,sys
from factory.__main__ import main
p=argparse.ArgumentParser(add_help=False)
p.add_argument('--home')
args,rest=p.parse_known_args()
sys.argv[1:]=(['--home',args.home] if args.home else [])+['runner']+rest
raise SystemExit(main())
"""
    return archive(sources)
