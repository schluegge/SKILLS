"""Public fictional replies. Exercise normal MCP result handling without live network calls."""

import unittest
from unittest.mock import patch

from factory import providers


def content(text):
    return {"content": [{"type": "text", "text": text}]}


SAMPLES = {
    "searchGitHub": (
        "Repository: example/demo\nPath: tests/test_demo.py\n"
        "URL: https://github.com/example/demo/blob/main/tests/test_demo.py\n"
        "Snippets:\n--- Snippet 1 (Line 1) ---\nimport unittest"
    ),
    "resolve-library-id": "- Title: Flask\n- Context7-compatible library ID: /pallets/flask",
    "query-docs": (
        "Source: https://github.com/pallets/flask/blob/main/docs/quickstart.rst\n"
        "```python\n"
        "@app.route('/')\ndef hello():\n    return 'Hi'\n```"
    ),
    "find_awesome_section": "### Python examples - Tools\n- **Repository**: `example/python-tools`",
    "get_awesome_items": "## 1. Example\n\n**URL**: https://example.com/tool",
}
UNAVAILABLE = "Sorry, the Python and Flask example is temporarily unavailable."


def trial(provider, override=None):
    calls = {}
    responses = {name: content(sample) for name, sample in SAMPLES.items()} | (override or {})

    def request(client, method, params, notify=False):
        if method == "initialize":
            return {"protocolVersion": "2025-03-26"}
        if notify:
            return {}
        if method == "tools/list":
            return {"tools": [{"name": t} for t in [*client.allowed, "unrelated"]]}
        if method != "tools/call":
            raise AssertionError(method)
        calls[params["name"]] = params["arguments"]
        return responses[params["name"]]

    with patch.object(providers.Client, "request", request):
        result = providers.probe(provider)
    return result, calls


class ProviderReadiness(unittest.TestCase):
    def test_public_examples_exercise_only_allowed_tools(self):
        for provider, (_, declared) in providers.PROVIDERS.items():
            with self.subTest(provider=provider):
                result, calls = trial(provider)
                self.assertEqual(result["sample"], "passed")
                self.assertEqual(set(calls), set(declared))
                self.assertEqual(set(result["exercised"]), set(calls))
                if provider == "context7":
                    self.assertEqual(calls["query-docs"]["libraryId"], "/pallets/flask")
                elif provider == "awesome":
                    self.assertEqual(calls["get_awesome_items"]["githubRepo"], "example/python-tools")

    def test_unflagged_error_text_is_not_readiness(self):
        for provider, (_, declared) in providers.PROVIDERS.items():
            for tool in declared:
                with self.subTest(tool=tool), self.assertRaises(ValueError):
                    trial(provider, {tool: content(UNAVAILABLE)})

    def test_flagged_or_empty_result_rejected_at_each_stage(self):
        for provider, (_, declared) in providers.PROVIDERS.items():
            for tool in declared:
                for bad in ({"isError": True, **content(SAMPLES[tool])}, {"content": []}):
                    with self.subTest(tool=tool, bad=bad), self.assertRaises(ValueError):
                        trial(provider, {tool: bad})

    def test_near_miss_is_not_functional_evidence(self):
        for provider, tool, wrong in (
            (
                "grep",
                "searchGitHub",
                SAMPLES["searchGitHub"].replace("import unittest", "import flask"),
            ),
            (
                "grep",
                "searchGitHub",
                SAMPLES["searchGitHub"].replace("github.com/example/", "example.com/"),
            ),
            (
                "context7",
                "resolve-library-id",
                SAMPLES["resolve-library-id"].replace("/pallets/flask", "/other/flask"),
            ),
            ("context7", "query-docs", SAMPLES["query-docs"].replace("@app.route", "@other.unknown")),
            (
                "awesome",
                "find_awesome_section",
                SAMPLES["find_awesome_section"].replace("example/python-tools", "not a repository"),
            ),
            ("awesome", "get_awesome_items", "## Python tools\n**URL**: invalid"),
        ):
            with self.subTest(tool=tool, wrong=wrong), self.assertRaises(ValueError):
                trial(provider, {tool: content(wrong)})

    def test_github_url_identifies_the_reported_source(self):
        for suffix in ("", "main/README.md", "tests/test_demo.py", "main/../tests/test_demo.py"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                trial(
                    "grep",
                    {
                        "searchGitHub": content(
                            SAMPLES["searchGitHub"].replace(
                                "/blob/main/tests/test_demo.py", "/blob/" + suffix
                            )
                        )
                    },
                )
        positive = (
            SAMPLES["searchGitHub"]
            .replace("Path: tests/test_demo.py", "Path: tests/test demo.py")
            .replace("/blob/main/tests/test_demo.py", "/blob/feature/branch/tests/test%20demo.py#L1")
        )
        self.assertEqual(trial("grep", {"searchGitHub": content(positive)})[0]["sample"], "passed")

    def test_documented_flask_verb_shortcuts_are_routes(self):
        for verb in ("get", "post", "put", "patch", "delete"):
            with self.subTest(verb=verb):
                example = SAMPLES["query-docs"].replace("@app.route", "@app." + verb)
                self.assertEqual(
                    trial("context7", {"query-docs": content(example)})[0]["sample"], "passed"
                )

    def test_awesome_links_belong_to_numbered_items(self):
        for bad in (
            "Python service unavailable.\n**URL**: https://status.example.org/outages",
            "## 1. Python tool\nNo link\n---\n\n## Metadata\n**URL**: https://status.example.org/outages",
            "## 1. Python tool\nNo link\n## Status\n**URL**: https://status.example.org/outages",
            "## 1. Python tool\n**URL**: relative",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                trial("awesome", {"get_awesome_items": content(bad)})

    def test_flask_route_belongs_to_the_same_source(self):
        flask = "Source: https://flask.palletsprojects.com/en/stable/quickstart/"
        other = "Source: https://example.com/tutorial/"
        route = "@app.get('/hello')"
        for text in (f"{flask}\nNo example\n{other}\n{route}", f"{other}\n{route}\n{flask}"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                trial("context7", {"query-docs": content(text)})
        positive = f"{other}\nNo route\n{flask}\n{route}"
        self.assertEqual(trial("context7", {"query-docs": content(positive)})[0]["sample"], "passed")

    def test_malformed_content_holds_without_crashing_preflight(self):
        for malformed in ({"content": ["unstructured"]}, {"content": {"text": "Python"}}):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                trial("grep", {"searchGitHub": malformed})


if __name__ == "__main__":
    unittest.main()
