"""Runs the packed plugin with `dify plugin run` and calls each tool with the real API.

Usage: [WAYFERN_API_TOKEN=wf_...] run_package.py DIFY_CLI PACKAGE

Without a token it checks that each tool starts and shows why the API refused.
"""

import json
import os
import subprocess
import sys

TOKEN = os.environ.get("WAYFERN_API_TOKEN", "")
SHOP = "https://books.toscrape.com/"
SCHEMA = {"type": "object", "properties": {"titles": {"type": "array"}}, "required": ["titles"]}
CALLS = {
    "search": ({"query": "scrapy documentation", "source": "web", "limit": 2, "read_pages": True}, "scrapy.org"),
    "scrape": ({"url": SHOP, "country": "us"}, "A Light in the"),
    "extract": (
        {"urls": SHOP, "prompt": "the first three book titles", "schema": json.dumps(SCHEMA)},
        "A Light in the",
    ),
    "map_site": ({"url": SHOP, "limit": 5}, "catalogue/page-2.html"),
    "crawl": ({"url": SHOP, "limit": 3}, "A Light in the"),
}

process = subprocess.Popen(
    [sys.argv[1], "plugin", "run", sys.argv[2], "-r", "json"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
)


def call(tool: str, parameters: dict) -> list[dict]:
    credentials = {"api_token": TOKEN or "wf_wrong"}
    request = {
        "provider": "wayfern",
        "tool": tool,
        "tool_parameters": parameters,
        "credentials": credentials,
        "credential_type": "api-key",
    }
    message = {"invoke_id": tool, "type": "tool", "action": "invoke_tool", "request": request}
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    answers = []
    for line in process.stdout:
        answer = json.loads(line)
        if answer.get("invoke_id") != tool:
            continue
        if answer["type"] == "plugin_invoke_end":
            break
        answers.append(answer)
        if answer["type"] == "error":
            break
    return answers


try:
    for line in process.stdout:
        if line.startswith("{") and json.loads(line)["type"] == "plugin_ready":
            break
    for tool, (parameters, expected) in CALLS.items():
        answers = call(tool, parameters)
        text = json.dumps(answers)
        assert not TOKEN or TOKEN not in text
        if TOKEN:
            kinds = [answer["response"].get("type") for answer in answers]
            assert expected in text and {"variable", "text", "json"} <= set(kinds), (tool, text[:600])
            print(f"ok   {tool}: {', '.join(kinds)}")
        else:
            assert "Invalid, revoked, or expired API token" in text, (tool, text[:600])
            print(f"ok   {tool}: refused with a reason")
    wrong = json.dumps(call("extract", {"urls": SHOP, "prompt": "titles", "schema": "[1]"}))
    assert "JSON Schema must be a JSON object" in wrong, wrong
    print("ok   a wrong schema names the field")
finally:
    process.kill()
