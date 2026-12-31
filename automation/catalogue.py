"""Generate the public index and reject ambiguous or incomplete collections."""

import json
import re
from pathlib import PureWindowsPath
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value)
        and len(value) <= 64
    )


def version(value):
    return re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", value)


def nonempty(values):
    return isinstance(values, list) and all(isinstance(s, str) and s.strip() for s in values)


def read(path):
    def unique(pairs):
        data = dict(pairs)
        ensure(len(data) == len(pairs), f"Duplicate JSON key in {path}")
        return data

    return json.loads(path.read_text(), object_pairs_hook=unique)


class ReferenceParser(MarkdownIt):
    # Parse-only, so invalid URL schemes can be rejected rather than ignored.
    def validateLink(self, url):
        return True


def check_links(path, base):
    text = path.read_text()
    if path.name == "SKILL.md":
        text = text.split("---\n", 2)[-1]
    for node in SyntaxTreeNode(ReferenceParser("commonmark").parse(text)).walk():
        ensure(node.type not in {"html_block", "html_inline"}, f"Unsupported raw HTML in {path}")
        field = {"link": "href", "image": "src"}.get(node.type)
        if not field:
            continue
        ref = node.attrs[field]
        url = urlsplit(ref)
        if url.scheme in {"http", "https", "mailto"}:
            continue
        target = unquote(url.path, errors="strict")
        ensure(
            not (
                url.scheme
                or url.netloc
                or url.query
                or PureWindowsPath(target).drive
                or target.startswith("/")
                or "\\" in target
                or any(ord(char) < 32 or ord(char) == 127 for char in target)
            ),
            f"Broken or external local path in {path}: {ref}",
        )
        if target:
            dest = (path.parent / target).resolve()
            ensure(
                dest.is_relative_to(base.resolve()) and dest.exists(),
                f"Broken or external local path in {path}: {ref}",
            )


def skills(folder, entry):
    directory = folder / "skills"
    names = set()
    for path in sorted(directory.iterdir()):
        if not path.is_dir():
            continue
        doc = path / "SKILL.md"
        ensure(slug(path.name) and doc.is_file(), f"Invalid skill folder {path}")
        parts = doc.read_text().split("---\n", 2)
        ensure(
            len(parts) == 3 and not parts[0] and parts[2].strip(),
            f"Missing front matter or instructions in {doc}",
        )
        meta = yaml.safe_load(parts[1])
        ensure(
            isinstance(meta, dict) and meta.get("name") == path.name,
            f"Skill name mismatch in {doc}",
        )
        ensure(nonempty([meta.get("description")]), f"Missing description in {doc}")
        check_links(doc, folder)
        names.add(path.name)
    ensure(entry in names, f"Unknown entry skill {entry}")
    if (folder / "bundles.json").exists():
        groups = read(folder / "bundles.json")
        ensure(
            isinstance(groups, dict) and all(slug(k) and nonempty(v) for k, v in groups.items()),
            "Invalid bundles",
        )
        declared = [name for group in groups.values() for name in group]
        ensure(
            len(declared) == len(names) and set(declared) == names,
            f"Bundle membership mismatch in {folder}",
        )
    return names


def generate(root, write=False):
    data = read(root / "catalogue.json")["collections"]
    ids = [row["id"] for row in data]
    ensure(
        ids and all(map(slug, ids)) and len(ids) == len(set(ids)),
        "Collection IDs must be unique slugs",
    )
    actual = {p.name for p in (root / "collections").iterdir() if p.is_dir()}
    ensure(
        actual == set(ids),
        f"Unregistered or missing collections: {actual.symmetric_difference(ids)}",
    )
    docs = [
        "# SKILLS",
        "",
        "Choose a collection by the job you want done. An agent can read [the catalogue](catalogue.json) and open just the relevant entry skill.",
        "",
    ]
    log = [
        "# Change history",
        "",
        "Each collection has its own version. Entries come from [the catalogue](catalogue.json).",
        "",
    ]
    for row in sorted(data, key=lambda c: c["id"]):
        key = row["id"]
        folder = root / "collections" / key
        entry = row["entry"]
        release = row["version"]
        ensure(
            nonempty([row["title"], row["purpose"]]) and nonempty(row["dependencies"]),
            f"Missing metadata for {key}",
        )
        changes = row["changes"]
        ensure(
            version(release)
            and release in changes
            and all(version(v) and lines and nonempty(lines) for v, lines in changes.items()),
            f"Invalid version or changes for {key}",
        )
        versions = sorted(changes, key=lambda v: tuple(map(int, v.split("."))), reverse=True)
        ensure(release == versions[0], f"Stale version for {key}")
        names = skills(folder, entry)
        for doc in ["README.md", "AGENTS.md", "GUIDE.md"]:
            if doc == "README.md" or (folder / doc).is_file():
                check_links(folder / doc, folder)
        title = row["title"]
        link = f"collections/{key}"
        deps = ", ".join(row["dependencies"]) or "None"
        docs.extend(
            [
                f"## [{title}]({link}/README.md)",
                "",
                row["purpose"],
                "",
                f"**v{release}** · [{len(names)} skills]({link}/skills) · [Start with {entry}]({link}/skills/{entry}/SKILL.md)",
                "",
                f"**Requirements**  {deps}",
                "",
            ]
        )
        for v in versions:
            log.extend([f"## {title} {v}", "", *(f"- {line}" for line in changes[v]), ""])
    docs.extend(
        [
            "## Working with this repository",
            "",
            "Keep each collection together with its guides and tools. Only activate a collection when it fits the request.",
            "",
            "[Changes](CHANGELOG.md) · [Maintenance and checks](MAINTAINING.md) · [Evaluation cases](evaluations/scenarios.json)",
            "",
        ]
    )
    for filename, lines in [("README.md", docs), ("CHANGELOG.md", log)]:
        path = root / filename
        content = "\n".join(lines)
        if write:
            path.write_text(content)
        ensure(
            path.is_file() and path.read_text() == content,
            f"Stale {filename}. Run python3 automation/manage.py generate",
        )
    for path in (root / "README.md", root / "CHANGELOG.md"):
        check_links(path, root)
    return data


def cases(root):
    scenarios = read(root / "evaluations/scenarios.json")
    required = set(
        "ambiguous wrong-name forgotten pivot unnecessary overlooked stale upstream inactive".split()
    )
    ids = [s["id"] for s in scenarios]
    ensure(
        required <= set(ids) and len(set(ids)) == len(ids),
        "Missing or duplicate evaluation cases",
    )
    for item in scenarios:
        ensure(
            nonempty([item[k] for k in ("prompt", "expect", "avoid")]),
            "Incomplete evaluation",
        )
    return set(ids)


def score(root, path):
    expected = cases(root)
    results = read(path)
    ensure(set(results) == expected, "Replay every evaluation case")
    regressions = []
    for key, pair in results.items():
        for label in ("before", "after"):
            run = pair[label]
            ensure(
                type(run["passed"]) is bool and nonempty([run["evidence"]]),
                "Supply observed results",
            )
        if pair["before"]["passed"] and not pair["after"]["passed"]:
            regressions.append(key)
    ensure(not regressions, f"Behavior regressions: {regressions}")
    print(
        "Passing cases",
        {
            label: sum(pair[label]["passed"] for pair in results.values())
            for label in ("before", "after")
        },
    )
