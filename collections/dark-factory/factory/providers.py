"""Small read-only HTTP MCP client, including event streams and sessions."""

import json
import os
import urllib.request
from urllib.parse import urlparse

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


def probe(provider):
    client = Client(provider)
    tool, sample = next(iter(client.allowed.items()))
    content = client.call(tool, sample)["content"]
    text = " ".join(x.get("text", "") for x in content).lower()
    require(
        len(text) > 30 and any(word in text for word in ("python", "flask", "unittest")),
        "Public example unavailable",
    )
    return {
        "endpoint": urlparse(client.url).hostname,
        "tools": sorted(client.names),
        "sample": "passed",
    }
