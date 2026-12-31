"""Small read-only HTTP MCP client, including event streams and sessions."""

import json
import os
import re
import urllib.request
from urllib.parse import unquote, urlparse

from .core import now, require

PROVIDERS = {
    "grep": (
        "https://mcp.grep.app",
        {"searchGitHub": {"query": "import unittest", "language": ["Python"]}},
    ),
    "context7": (
        "https://mcp.context7.com/mcp",
        {
            "resolve-library-id": {"libraryName": "Flask", "query": "route decorator"},
            "query-docs": None,
        },
    ),
    "awesome": (
        "https://www.context-awesome.com/api/mcp",
        {"find_awesome_section": {"query": "Python", "limit": 2}, "get_awesome_items": None},
    ),
}


class DirectOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected provider redirect")


class Client:
    def __init__(self, provider):
        self.provider = provider
        self.url, self.allowed = PROVIDERS[provider]
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if provider == "context7" and os.getenv("CONTEXT7_API_KEY"):
            self.headers["Authorization"] = "Bearer " + os.environ["CONTEXT7_API_KEY"]
        self.seq = 0
        self.opener = urllib.request.build_opener(DirectOnly)
        hello = self.request(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "dark-factory", "version": "1"},
            },
        )
        self.headers["MCP-Protocol-Version"] = hello["protocolVersion"]
        self.request("notifications/initialized", {}, notify=True)
        advertised = self.request("tools/list", {})["tools"]
        self.names = {tool["name"] for tool in advertised}
        require(self.names.issuperset(self.allowed), f"Changed tool list on {provider}")

    def request(self, method, params, notify=False):
        self.seq += 1
        data = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            data["id"] = self.seq
        req = urllib.request.Request(self.url, data=json.dumps(data).encode(), headers=self.headers)
        with self.opener.open(req, timeout=22) as response:
            if "Mcp-Session-Id" in response.headers:
                self.headers["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
            if notify:
                return {}
            limit = 8_000_000
            if response.headers.get_content_type() == "text/event-stream":
                event = None
                for line in response:
                    limit -= len(line)
                    require(limit >= 0, "Response too large, narrow the search")
                    if line.startswith(b"data:"):
                        candidate = json.loads(line[5:])
                        if candidate.get("id") == self.seq:
                            event = candidate
                            break
            else:
                event = json.loads(response.read(limit))
        if not event or event.get("id") != self.seq or not isinstance(event.get("result"), dict):
            raise ValueError("Invalid response or provider error")
        return event["result"]

    def call(self, tool, arguments):
        require(
            tool in self.allowed and isinstance(arguments, dict),
            "Unknown read-only tool or invalid arguments",
        )
        result = self.request("tools/call", {"name": tool, "arguments": arguments})
        require(
            not result.get("isError") and result.get("content"),
            "Provider returned an error or empty response",
        )
        return result


def call_tool(provider, tool, arguments):
    return {
        "provider": provider,
        "tool": tool,
        "arguments": arguments,
        "time": now(),
        "result": Client(provider).call(tool, arguments),
    }


def _github_blob(hit):
    """Match the advertised repository and decoded file path; a ref may have slashes."""
    repo, path = hit["repo"], hit["path"]
    if not path or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        return False
    url = urlparse(hit["url"] or "")
    prefix = f"/{repo}/blob/"
    tail = unquote(url.path).removeprefix(prefix)
    return (
        url.scheme == "https"
        and url.netloc == "github.com"
        and unquote(url.path).startswith(prefix)
        and tail.endswith("/" + path)
        and bool(tail[: -(len(path) + 1)])
        and all(part not in {"", ".", ".."} for part in tail.split("/"))
    )


def probe(provider):
    from .intelligence import candidates

    client = Client(provider)
    exercised = []

    def sample(tool, arguments):
        result = client.call(tool, arguments)
        blocks = result["content"]
        require(isinstance(blocks, list), f"{tool}: expected content blocks")
        text = [
            b
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
        ]
        require(text, f"{tool}: expected text from the public example")
        if tool == "get_awesome_items":
            # The upstream formatter emits numbered level-two headings for actual items.
            # Do not let a status or footer URL stand in for a returned resource.
            text = [
                {"type": "text", "text": section}
                for block in text
                for section in re.split(r"(?m)^(?=#{1,2} |---[ \t]*$)", block["text"])
                if re.match(r"## [1-9]\d*\. [^\s]", section)
            ]
        hits = candidates({"tool": tool, "result": {"content": text}}) or []
        exercised.append(tool)
        return [b["text"] for b in text], hits

    if provider == "grep":
        blocks, hits = sample("searchGitHub", client.allowed["searchGitHub"])
        require(
            any(
                _github_blob(h) and "import unittest" in blocks[h["page"]].partition("Snippets:")[2]
                for h in hits
            ),
            "searchGitHub: no matching public code snippet",
        )
    elif provider == "context7":
        _, hits = sample("resolve-library-id", client.allowed["resolve-library-id"])
        library = "/pallets/flask"
        require(any(h["repo"] == library for h in hits), "resolve-library-id: Flask ID not found")
        blocks, _ = sample(
            "query-docs", {"libraryId": library, "query": "Flask route decorator example"}
        )
        require(
            any(
                re.match(
                    r"Source: https://(?:github\.com/pallets/flask/|flask\.palletsprojects\.com/)",
                    section,
                    re.I,
                )
                and re.search(r"^\s*@\w+\.(?:route|get|post|put|patch|delete)\(", section, re.M)
                for block in blocks
                for section in re.split(r"(?im)^(?=Source:)", block)
            ),
            "query-docs: no sourced Flask route example",
        )
    else:
        _, hits = sample("find_awesome_section", client.allowed["find_awesome_section"])
        repo = next((h["repo"] for h in hits if re.fullmatch(r"[\w.-]+/[\w.-]+", h["repo"])), None)
        require(repo, "find_awesome_section: no repository found")
        _, items = sample("get_awesome_items", {"githubRepo": repo, "tokens": 1000})
        require(
            any(
                urlparse(h["repo"]).scheme in {"http", "https"} and urlparse(h["repo"]).hostname
                for h in items
            ),
            "get_awesome_items: no linked item returned",
        )
    require(set(exercised) == set(client.allowed), "Missing public example for a configured tool")
    return {
        "endpoint": urlparse(client.url).hostname,
        "tools": sorted(client.names),
        "exercised": exercised,
        "sample": "passed",
    }
