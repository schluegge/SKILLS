"""Publish deterministic local skill bundles. Every bundle carries the same self-contained controller."""

import io
import json
import posixpath
import re
import sys
import zipfile
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

ROOT = Path(__file__).resolve().parents[1]


def archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)
    return stream.getvalue()


def public_file(path):
    # The source tree is a trusted, stationary checkout. Never follow a link to read a resource.
    if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Missing, linked or nonregular package file: {path}")
    return path.read_bytes()


class ReferenceParser(MarkdownIt):
    # Parse, never render: report disallowed URL schemes instead of silently turning
    # their Markdown into text. The bundle policy below authorizes only public paths.
    def validateLink(self, url):
        return True


def local_links(doc, content, *, entry=False):
    text = content.decode()
    if entry:
        header, marker, text = text.replace("\r\n", "\n").partition("\n---\n")
        if not marker or not header.startswith("---\n"):
            raise ValueError(f"Missing skill front matter: {doc}")
    parser = ReferenceParser("commonmark")
    for node in SyntaxTreeNode(parser.parse(text)).walk():
        if node.type in {"html_inline", "html_block"}:
            raise ValueError("Raw HTML is unsupported in packaged Markdown")
        field = {"link": "href", "image": "src"}.get(node.type)
        if not field:
            continue
        ref = node.attrs[field]
        url = urlsplit(ref)
        if url.scheme in {"http", "https", "mailto"}:
            continue
        target = unquote(url.path, errors="strict")
        if (
            url.scheme
            or url.netloc
            or url.query
            or target.startswith("/")
            or PureWindowsPath(target).drive
            or "\\" in target
            or any(ord(char) < 32 or ord(char) == 127 for char in target)
        ):
            raise ValueError(f"Unsafe or unsupported local link: {ref}")
        if target:
            yield target


def add_references(contents, docs):
    # Only an explicitly linked, reviewed, skill-relative Markdown reference may
    # add a member. Other packaged documents must not introduce implicit resources.
    admitted = set(contents)
    for doc in docs:
        for target in local_links(doc, contents[doc], entry=True):
            member = posixpath.normpath(posixpath.join(posixpath.dirname(doc), target))
            if member in admitted:
                continue
            if re.fullmatch(r"references/[A-Za-z0-9][A-Za-z0-9._ -]*\.md", target):
                contents[member] = public_file(ROOT / member)
            else:
                raise ValueError(f"Not a published file in this bundle: {doc}: {target}")
    # Reference documents may link to already admitted files, but may not admit
    # new files transitively. This prevents accidental closure over private drafts.
    for doc, content in contents.items():
        if doc.endswith(".md"):
            for target in local_links(doc, content, entry=doc in docs):
                member = posixpath.normpath(posixpath.join(posixpath.dirname(doc), target))
                if member not in contents:
                    raise ValueError(f"Not a published file in this bundle: {doc}: {target}")


def package(destination):
    destination.mkdir(parents=True, exist_ok=True)
    source = {
        p.relative_to(ROOT).as_posix(): public_file(p)
        for p in (ROOT / "factory").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    app = archive(
        {**source, "__main__.py": b"from factory.__main__ import main\nraise SystemExit(main())\n"}
    )
    artifacts = {"dark.pyz": app}
    manifest = json.loads(public_file(ROOT / "bundles.json"))
    if not all(
        re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", v) for k, vs in manifest.items() for v in [k, *vs]
    ):
        raise ValueError("Invalid bundle or skill name")
    for selected in ["all", *(key for key in manifest if key != "shared")]:
        groups = {
            k: names for k, names in manifest.items() if selected == "all" or k in ("shared", selected)
        }
        contents = {
            "dark.pyz": app,
            "GUIDE.md": public_file(ROOT / "GUIDE.md"),
            "README.md": public_file(ROOT / "README.md"),
            "AGENTS.md": public_file(ROOT / "AGENTS.md"),
            "bundles.json": json.dumps(groups, indent=2).encode(),
        }
        docs = [f"skills/{name}/SKILL.md" for names in groups.values() for name in names]
        contents.update({doc: public_file(ROOT / doc) for doc in docs})
        for f in (ROOT / "examples").glob("*.json"):
            contents["examples/" + f.name] = public_file(f)
        add_references(contents, docs)
        artifacts[f"dark-factory-{selected}.zip"] = archive(contents)
    for name, payload in artifacts.items():
        (destination / name).write_bytes(payload)


if __name__ == "__main__":
    package(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
