"""Probe preinstalled compiler and LSP combinations in clean disposable workspaces."""

import json
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path


def check(prefix):
    tools = Path(prefix).resolve() / "node_modules"
    compiler = tools / ".bin/tsc"
    server = tools / ".bin/typescript-language-server"
    argv = [str(server), "--stdio"] if server.exists() else [str(compiler), "--lsp", "--stdio"]
    version = subprocess.check_output([compiler, "--version"], text=True).strip()
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        f = folder / "sample.ts"
        src = "export const count: number = 1;\nexport const next = count + 1;\n"
        (folder / "tsconfig.json").write_text(
            '{"compilerOptions":{"strict":true,"noEmit":true,"target":"es2022"}}'
        )
        f.write_text(src)
        subprocess.run([compiler], cwd=tmp, check=True)
        f.write_text(src.replace("= 1;", '= "x";'))
        bad = subprocess.run([compiler], cwd=tmp, capture_output=True, check=False, text=True)
        if bad.returncode == 0 or "TS2322" not in bad.stdout:
            raise ValueError("Missing assignment diagnostic")
        f.write_text(src)
        proc = subprocess.Popen(argv, cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        timer = threading.Timer(30, proc.kill)
        timer.start()

        def send(**msg):
            data = json.dumps({"jsonrpc": "2.0", **msg}).encode()
            proc.stdin.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
            proc.stdin.flush()

        def request(number, method, **params):
            send(id=number, method=method, params=params)
            while True:
                size = 0
                while True:
                    line = proc.stdout.readline()
                    if not line:
                        raise ValueError(f"No response to {method}")
                    if not line.strip():
                        break
                    if line.lower().startswith(b"content-length:"):
                        size = int(line.split(b":")[1])
                msg = json.loads(proc.stdout.read(size))
                if "method" in msg and "id" in msg:
                    send(id=msg["id"], result=None)
                elif msg.get("id") == number:
                    if not msg.get("result"):
                        raise ValueError(f"Missing {method} result {msg}")
                    return msg["result"]

        try:
            request(1, "initialize", processId=None, rootUri=folder.as_uri(), capabilities={})
            send(method="initialized", params={})
            doc = {"uri": f.as_uri()}
            send(
                method="textDocument/didOpen",
                params={"textDocument": {**doc, "languageId": "typescript", "version": 1, "text": src}},
            )
            pos = {"textDocument": doc, "position": {"line": 1, "character": 22}}
            definition = request(2, "textDocument/definition", **pos)
            refs = request(3, "textDocument/references", context={"includeDeclaration": True}, **pos)
            rename = request(4, "textDocument/rename", newName="total", **pos)
            if (
                f.as_uri() not in json.dumps(definition)
                or len(refs) != 2
                or json.dumps(rename).count('"total"') != 2
            ):
                raise ValueError("Incomplete navigation or rename")
        finally:
            timer.cancel()
            proc.kill()
            proc.wait()
            proc.stdout.close()
            proc.stdin.close()
    print(version, "pass", round(time.monotonic() - start, 2), "seconds", flush=True)


if __name__ == "__main__":
    for directory in sys.argv[1:]:
        check(directory)
