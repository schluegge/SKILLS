"""One host entry point for local hooks and GitHub checks."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / ".tools/bin"


def run(*cmd, cwd=ROOT, **kwargs):
    subprocess.run(cmd, check=True, cwd=cwd, **kwargs)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def require(value, message):
    if not value:
        raise ValueError(message)


def setup():
    if not (BIN / "python").exists():
        run(sys.executable, "-m", "venv", ROOT / ".tools")
    run(
        BIN / "python",
        "-m",
        "pip",
        "install",
        "--only-binary=:all:",
        "-q",
        "-r",
        "automation/requirements.txt",
    )
    if os.getenv("CI") != "true":
        current = (
            git("config", "--get", "core.hooksPath")
            if subprocess.call(
                ["git", "config", "--get", "core.hooksPath"],
                cwd=ROOT,
                stdout=subprocess.DEVNULL,
            )
            == 0
            else ""
        )
        require(
            current in ("", "automation/hooks"),
            "Existing hooks detected. Integrate the catalogue hooks without overwriting them.",
        )
        for hook in ("pre-commit", "post-commit", "pre-push"):
            require(
                not (ROOT / git("rev-parse", "--git-dir") / "hooks" / hook).exists(),
                f"Existing {hook} hook needs integration",
            )
        run("git", "config", "--local", "core.hooksPath", "automation/hooks")
        email = subprocess.run(
            ["git", "config", "--get", "user.email"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if (
            not email.endswith("@users.noreply.github.com")
            and shutil.which("gh")
            and subprocess.run(
                ["gh", "auth", "status"], capture_output=True, check=False
            ).returncode
            == 0
        ):
            account = subprocess.check_output(
                ["gh", "api", "user", "--jq", ".id|tostring"], text=True
            ).strip()
            login = subprocess.check_output(
                ["gh", "api", "user", "--jq", ".login"], text=True
            ).strip()
            run("git", "config", "--local", "user.name", login)
            run(
                "git",
                "config",
                "--local",
                "user.email",
                f"{account}+{login}@users.noreply.github.com",
            )


# This exact fixture tests that a worker cannot see a fake host variable.
FIXTURE = r'^\s*with patch\.dict\(os\.environ, \{"SECRET_KEY_FOR_TESTS": "private"\}\):\s*$'  # pragma: allowlist secret
EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)\b")


def privacy(text, label):
    for domain in EMAIL.findall(text):
        require(
            domain.lower()
            in (
                "users.noreply.github.com",
                "noreply.github.com",
                "example.com",
                "example.org",
                "example.net",
            ),
            f"Review email in {label}",
        )


def snapshot(tree, base, seen):
    lines = git("ls-tree", "-rz", tree)
    for line in lines.split("\0"):
        if not line:
            continue
        meta, filename = line.split("\t", 1)
        mode, kind, oid = meta.split()
        path = Path(filename)
        require(
            kind == "blob"
            and mode in ("100644", "100755")
            and not path.is_absolute()
            and ".." not in path.parts,
            f"Unsafe entry {path}",
        )
        require(
            not set(path.parts).intersection(
                {
                    ".git",
                    ".smoke",
                    ".factory",
                    ".tools",
                    ".node",
                    ".venv",
                    "node_modules",
                    "__pycache__",
                    "dist",
                }
            )
            and not path.name.startswith(".env")
            and path.suffix not in {".key", ".pem", ".pfx", ".pyc", ".zip", ".pyz"},
            f"Private or generated path {path}",
        )
        privacy(filename, "file name")
        if oid in seen:
            continue
        seen.add(oid)
        data = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT)
        privacy(data.decode(), filename)
        dest = base / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if mode == "100755":
            dest.chmod(0o755)


def scan(base):
    paths = ["./" + str(p.relative_to(base)) for p in base.rglob("*") if p.is_file()]
    for start in range(0, len(paths), 100):
        run(
            BIN / "detect-secrets-hook",
            "--no-verify",
            "--exclude-lines",
            FIXTURE,
            *paths[start : start + 100],
            cwd=base,
        )


def commit_metadata(rev):
    author, author_email, committer, email, message = git(
        "show", "-s", "--format=%an%x00%ae%x00%cn%x00%ce%x00%B", rev
    ).split("\0", 4)
    privacy(f"{author} <{author_email}>", f"commit {rev} author")
    privacy(committer, f"commit {rev} committer name")
    # GitHub.com web commits and merges use this public service identity. This
    # is a privacy exception for one committer field, not proof of authorship.
    if not (committer == "GitHub" and email.partition("@") == ("noreply", "@", "github.com")):
        privacy(email, f"commit {rev} committer email")
    privacy(message, f"commit {rev} message")
    return f"{author} <{author_email}>\n{committer} <{email}>\n{message}"


def history():
    seen = set()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for rev in git("rev-list", "HEAD").splitlines():
            dest = base / rev
            body = commit_metadata(rev)
            dest.mkdir()
            (dest / ".message.txt").write_text(body)
            snapshot(rev, dest, seen)
        scan(base)
    print("Checked public history,", len(seen), "distinct file contents")


def quick(base):
    from catalogue import cases, generate

    rows = generate(base)
    cases(base)
    for folder in [
        base / "automation",
        *(base / "collections" / c["id"] for c in rows),
    ]:
        run(
            BIN / "ruff",
            "check",
            "--no-cache",
            "--exclude",
            ".smoke,.tools,.node,.factory,dist,.venv",
            ".",
            cwd=folder,
        )
        run(
            BIN / "ruff",
            "format",
            "--check",
            "--no-cache",
            "--exclude",
            ".smoke,.tools,.node,.factory,dist,.venv",
            ".",
            cwd=folder,
        )
    return rows


def staged():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        snapshot(git("write-tree"), base, set())
        scan(base)
        quick(base)
        for role in ["AUTHOR", "COMMITTER"]:
            privacy(git("var", "GIT_" + role + "_IDENT"), role)


def collection(row, action, *args):
    folder = ROOT / "collections" / row["id"]
    script = folder / "maintain.py"
    if script.exists():
        run(sys.executable, script, action, *args, cwd=folder)
    elif action == "package":
        run(
            "git",
            "archive",
            "--format=zip",
            "-o",
            Path(args[0]) / (row["id"] + ".zip"),
            "HEAD:collections/" + row["id"],
        )


def package(rows, tag):
    found = [row for row in rows if tag == row["id"] + "/v" + row["version"]]
    require(len(found) == 1, "Expected a collection/vX.Y.Z tag matching the catalogue")
    row = found[0]
    out = ROOT / "dist" / row["id"] / row["version"]
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        collection(row, "package", tmp)
        files = list(Path(tmp).glob("*.zip"))
        require(files, "No bundle generated")
        for z in files:
            with zipfile.ZipFile(z) as archive:
                require(archive.testzip() is None, "Damaged archive")
            target = out / f"{z.stem}-v{row['version']}.zip"
            shutil.copyfile(z, target)
            print(target.relative_to(ROOT))


def main():
    action = sys.argv[1]
    if action == "setup" and Path(sys.prefix).resolve() != BIN.parent.resolve():
        setup()
    if not (BIN / "python").exists():
        raise ValueError("Run python3 automation/manage.py setup first")
    if Path(sys.prefix).resolve() != BIN.parent.resolve():
        os.execv(BIN / "python", [str(BIN / "python"), *sys.argv])
    from catalogue import generate, score

    if action == "setup":
        for row in generate(ROOT):
            collection(row, "setup")
    elif action == "generate":
        generate(ROOT, write=True)
    elif action == "staged":
        staged()
    elif action == "history":
        history()
    elif action == "score":
        score(ROOT, Path(sys.argv[2]))
    elif action == "package":
        package(generate(ROOT), sys.argv[2])
    elif action == "audit":
        for row in generate(ROOT):
            collection(row, "audit")
    elif action in ("quick", "check"):
        rows = quick(ROOT)
        run(sys.executable, "-m", "unittest", "discover", "-s", "automation", "-v")
        if action == "check":
            history()
            for row in rows:
                collection(row, "check")
    else:
        raise ValueError(
            "Use setup, generate, quick, staged, history, check, score, package or audit"
        )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
