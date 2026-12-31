"""Factory-owned tools. Never run setup in a discovered repository."""

import concurrent.futures
import importlib.resources
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .core import execute, load, name, now, require, write
from .providers import PROVIDERS, probe


def asset(filename):
    return importlib.resources.files("factory").joinpath("assets", filename).read_bytes()


def tools(home):
    pointer = home / "toolsets/active.json"
    if pointer.exists():
        return Path(load(pointer)["path"]).resolve()
    return Path(os.environ.get("DARK_TOOLS") or str(home / "tools")).resolve()


def toolpath(home):
    base = tools(home)
    return os.pathsep.join(
        [str(base / "bin"), str(base / "node/node_modules/.bin"), os.environ["PATH"]]
    )


def install(home, profiles, *, destination=None, locks=None):
    base = destination or tools(home)

    def contents(filename):
        return (locks / filename).read_bytes() if locks else asset(filename)

    require(
        not base.exists() or (base / "pyvenv.cfg").is_file() or not list(base.iterdir()),
        "Choose an empty tool directory or managed virtual environment",
    )
    if not (base / "pyvenv.cfg").exists():
        if shutil.which("uv"):
            execute(["uv", "venv", "--python", sys.executable, str(base)], home)
        else:
            execute([sys.executable, "-m", "venv", str(base)], home)
    lock = base / "requirements.lock"
    lock.write_bytes(contents(lock.name))
    python = str(base / "bin/python")
    if shutil.which("uv"):
        execute(
            ["uv", "pip", "install", "--python", python, "--only-binary=:all:", "-r", str(lock)], base
        )
    else:
        execute([python, "-m", "pip", "install", "--only-binary=:all:", "-r", str(lock)], base)
    if "node" in profiles:
        require(shutil.which("npm"), "Node profile needs npm")
        directory = base / "node"
        directory.mkdir(exist_ok=True)
        for f in ("package.json", "package-lock.json"):
            (directory / f).write_bytes(contents(f))
        execute(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], directory)
    write(home / "mcp.json", {"mcpServers": {k: {"url": v[0]} for k, v in PROVIDERS.items()}})


def lsp(command, env, folder):
    import threading

    proc = subprocess.Popen(
        [*command, "--stdio"],
        cwd=folder,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    assert proc.stdin is not None and proc.stdout is not None
    timer = threading.Timer(15, proc.kill)
    timer.start()
    try:
        msg = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"processId": None, "rootUri": folder.as_uri(), "capabilities": {}},
        }
        body = json.dumps(msg).encode()
        proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
        proc.stdin.flush()
        for _ in range(30):
            size = 0
            while True:
                line = proc.stdout.readline()
                require(line, "Language server closed before initialize")
                if not line.strip():
                    break
                if line.lower().startswith(b"content-length:"):
                    size = int(line.split(b":", 1)[1])
            response = json.loads(proc.stdout.read(size))
            if response.get("id") == 1:
                capabilities = response.get("result", {}).get("capabilities", {})
                require(
                    capabilities.get("definitionProvider") and capabilities.get("referencesProvider"),
                    "Server lacks definition or reference support",
                )
                return
        raise ValueError("No LSP initialize response")
    finally:
        timer.cancel()
        proc.kill()
        proc.wait()
        proc.stdout.close()
        proc.stdin.close()


def local_check(label, cmd, stdin, expected, env, folder):
    try:
        if label.endswith("-lsp"):
            lsp(cmd, env, folder)
        else:
            result = subprocess.run(
                cmd,
                cwd=folder,
                env=env,
                input=stdin,
                text=True,
                capture_output=True,
                check=False,
                timeout=15,
            )
            require(
                result.returncode == 0 and expected in result.stdout + result.stderr,
                "Functional sample failed",
            )
        return {"ok": True, "path": shutil.which(cmd[0], path=env["PATH"])}
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "error": str(e)}


def preflight(home, profiles, offline=False):
    checks = {
        "git": (["git", "check-ref-format", "refs/heads/example"], "", ""),
        "ast-grep": (
            ["ast-grep", "run", "-l", "python", "-p", "print($A)", "--stdin"],
            "print(42)\n",
            "print(42)",
        ),
        "rg": (["rg", "literal", "-"], "literal\n", "literal"),
        "jq": (["jq", ".n"], '{"n":314}', "314"),
        "yq": (["yq", ".n"], "n: 314", "314"),
        "secrets": (["detect-secrets", "scan", "sample.py"], "", "results"),
        "hooks": (["prek", "validate-config", "hooks.yaml"], "", ""),
        "sandbox": (
            [
                "bwrap",
                "--unshare-all",
                "--ro-bind",
                "/usr",
                "/usr",
                "--symlink",
                "usr/lib",
                "/lib",
                "--symlink",
                "usr/lib64",
                "/lib64",
                "/usr/bin/true",
            ],
            "",
            "",
        ),
    }
    optional = {"jq", "yq", "hooks", "rg"}
    if "python" in profiles:
        checks.update(
            {
                "python-format": (["ruff", "format", "--isolated", "--check", "-"], "x = 1\n", ""),
                "python-lint": (["ruff", "check", "--isolated", "--no-cache", "-"], "x = 1\n", ""),
                "python-types": (["basedpyright", "sample.py"], "", "0 errors"),
                "python-lsp": (["basedpyright-langserver"], "", ""),
                "python-test": (["pytest", "-q", "sample.py"], "", "1 passed"),
                "python-audit": (
                    ["pip-audit", "--disable-pip", "--no-deps", "-r", "empty.txt"],
                    "",
                    "",
                ),
            }
        )
    if "node" in profiles:
        checks.update(
            {
                "node": (["node", "-p", "6*7"], "", "42"),
                "biome": (["biome", "check", "sample.ts"], "", ""),
                "typescript": (["tsc", "--noEmit", "sample.ts"], "", ""),
                "node-lsp": (
                    ["typescript-language-server"]
                    if (tools(home) / "node/node_modules/.bin/typescript-language-server").exists()
                    else ["tsc", "--lsp"],
                    "",
                    "",
                ),
            }
        )
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "hooks.yaml").write_text("repos: []\n")
        (folder / "empty.txt").touch()
        (folder / "sample.py").write_text("def test_one() -> None:\n    assert 1 + 1 == 2\n")
        (folder / "sample.ts").write_text("export const n: number = 1;\n")
        env = {
            **os.environ,
            "PATH": toolpath(home),
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            jobs = {key: pool.submit(local_check, key, *v, env, folder) for key, v in checks.items()}
            if not offline:
                for key in PROVIDERS:
                    jobs[key] = pool.submit(probe, key)
            result = {}
            for key, job in jobs.items():
                try:
                    result[key] = {"ok": True, **job.result()}
                except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
                    result[key] = {"ok": False, "error": str(exc)}
        extra = adapter(home)
        if extra:
            result.update(run_probes(home, folder, extra))
    missing = [k for k, v in result.items() if not v["ok"] and k not in optional and k not in PROVIDERS]
    limited = [k for k in (*sorted(optional), *PROVIDERS) if not result.get(k, {}).get("ok")]
    report = {
        "state": "blocked" if missing else "degraded" if limited else "ready",
        "checked": now(),
        "profiles": profiles,
        "blocked": missing,
        "limited": limited,
        "checks": result,
    }
    write(home / "readiness.json", report)
    return report


def adapter(home):
    path = home / "adapter.json"
    if not path.exists():
        return None
    return parse_adapter(load(path))


def parse_adapter(data):
    require(isinstance(data, dict), "An adapter is a JSON object")
    name(data.get("name"))
    require(isinstance(data.get("probes"), list) and data["probes"], "Adapter requires probes")
    require(isinstance(data.get("checks"), list) and data["checks"], "Adapter requires project checks")
    labels = set()
    for entry in data["probes"]:
        label = name(entry["id"])
        require(label not in labels, "Each probe needs a distinct id")
        labels.add(label)
    for cmd in [*[x["command"] for x in data["probes"]], *data["checks"]]:
        require(
            isinstance(cmd, list) and cmd and all(isinstance(s, str) for s in cmd),
            "Invalid adapter command",
        )
    return data


def run_probes(home, folder, extra):
    # No host execution for an extension, even when supplied at setup.
    from .operations import sandbox

    results = {}
    for spec in extra["probes"]:
        label = extra["name"] + "/" + spec["id"]
        try:
            code, out, err = sandbox(home, folder, spec["command"], spec.get("stdin", ""))
            require(code == 0 and spec.get("contains", "") in out + err, "Positive fixture failed")
            if "invalid_stdin" in spec:
                code, _, _ = sandbox(home, folder, spec["command"], spec["invalid_stdin"])
                require(code != 0, "Invalid fixture unexpectedly passed")
            results[label] = {"ok": True, "tool": spec["command"][0]}
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            results[label] = {"ok": False, "error": str(exc)}
    return results
