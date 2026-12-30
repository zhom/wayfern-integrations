"""Installs a packed plugin in Dify and runs a workflow. Usage: dify.py DIFY_API PACKAGE"""

import base64
import itertools
import json
import sys
import time
import uuid
from pathlib import Path

import requests

from fake_api import SHOP, TOKEN

url, package = sys.argv[1] + "/console/api", Path(sys.argv[2])
session = requests.Session()
EMAIL, PASSWORD = "admin@example.com", "shop-shelf-desk-1"
PROVIDER = "wayfern/wayfern/wayfern"


def call(method: str, path: str, **request) -> dict:
    csrf = session.cookies.get("csrf_token")
    response = session.request(method, url + path, headers={"X-CSRF-Token": csrf} if csrf else {}, timeout=120, **request)
    assert response.ok, f"{method} {path}: {response.status_code} {response.text[:600]}"
    return response.json() if response.content else {}


call("POST", "/setup", json={"email": EMAIL, "name": "Sam", "password": PASSWORD})
login = {"email": EMAIL, "password": base64.b64encode(PASSWORD.encode()).decode()}
call("POST", "/login", json=login)

with package.open("rb") as file:
    uploaded = call("POST", "/workspaces/current/plugin/upload/pkg", files={"pkg": file})
identifier = uploaded["unique_identifier"]
installed = call("POST", "/workspaces/current/plugin/install/pkg", json={"plugin_unique_identifiers": [identifier]})
for _ in range(150):
    if installed.get("all_installed"):
        break
    task = call("GET", f"/workspaces/current/plugin/tasks/{installed['task_id']}")["task"]
    assert task["status"] != "failed", task
    if task["status"] == "success":
        break
    time.sleep(2)
print("ok   installed", identifier.split("@")[0])

builtin = f"/workspaces/current/tool-provider/builtin/{PROVIDER}"
wrong = session.post(
    f"{url}{builtin}/add", json={"type": "api-key", "name": "Wrong", "credentials": {"api_token": "wf_wrong"}},
    headers={"X-CSRF-Token": session.cookies.get("csrf_token")}, timeout=60,
)
assert not wrong.ok and "Invalid, revoked, or expired API token" in wrong.text, wrong.text
call("POST", f"{builtin}/add", json={"type": "api-key", "name": "Test", "credentials": {"api_token": TOKEN}})
tools = call("GET", f"{builtin}/tools")
assert len(tools) == 5, [tool["name"] for tool in tools]
print("ok   a wrong token is refused, a good one is saved, and the five tools are there")


def tool_node(name: str, parameters: dict) -> dict:
    """A value is a text, or a list with the node and the variable that gives it."""
    return {
        "id": name,
        "type": "custom",
        "position": {"x": 0, "y": 0},
        "data": {
            "type": "tool", "title": name, "provider_id": PROVIDER, "provider_type": "builtin", "provider_name": PROVIDER,
            "tool_name": name, "tool_label": name, "tool_configurations": {}, "tool_node_version": "2",
            "tool_parameters": {
                key: {"type": "variable" if isinstance(value, list) else "constant", "value": value}
                for key, value in parameters.items()
            },
        },
    }


def run_workflow(nodes: list[dict], outputs: dict[str, list[str]]) -> dict:
    app = call("POST", "/apps", json={"name": "Test", "mode": "workflow", "icon_type": "emoji", "icon": "x", "icon_background": "#fff"})
    start = {"id": "start", "type": "custom", "position": {"x": 0, "y": 0}, "data": {"type": "start", "title": "Start", "variables": []}}
    end = {
        "id": "end", "type": "custom", "position": {"x": 0, "y": 0},
        "data": {"type": "end", "title": "End", "outputs": [{"variable": name, "value_selector": source} for name, source in outputs.items()]},
    }
    line = [start, *nodes, end]
    edges = [
        {"id": str(uuid.uuid4()), "source": a["id"], "target": b["id"], "sourceHandle": "source", "targetHandle": "target", "type": "custom",
         "data": {"sourceType": a["data"]["type"], "targetType": b["data"]["type"]}}
        for a, b in itertools.pairwise(line)
    ]
    draft = f"/apps/{app['id']}/workflows/draft"
    call("POST", draft, json={"graph": {"nodes": line, "edges": edges}, "features": {}})
    response = session.post(
        url + draft + "/run", json={"inputs": {}, "files": []}, stream=True, timeout=180,
        headers={"X-CSRF-Token": session.cookies.get("csrf_token")},
    )
    assert response.ok, response.text
    for raw in response.iter_lines():
        if raw.startswith(b"data:"):
            event = json.loads(raw[5:])
            if event["event"] == "workflow_finished":
                return event["data"]
    raise AssertionError("The workflow did not finish.")


result = run_workflow(
    [
        tool_node("search", {"query": "books", "source": "web", "limit": 2, "read_pages": True}),
        tool_node("scrape", {"url": SHOP}),
        tool_node("extract", {"urls": ["scrape", "title"], "prompt": "the first title"}),
        tool_node("map_site", {"url": SHOP, "limit": 5}),
        tool_node("crawl", {"url": SHOP, "limit": 2}),
    ],
    {
        "results": ["search", "results"],
        "markdown": ["scrape", "markdown"],
        "data": ["extract", "data"],
        "links": ["map_site", "links"],
        "pages": ["crawl", "pages"],
    },
)
assert result["status"] == "succeeded", result
outputs = result["outputs"]
assert outputs["markdown"] == "# Books" and outputs["data"] == {"titles": ["A Light in the Attic"]}, outputs
assert len(outputs["results"]) == 1 and len(outputs["links"]) == 2 and len(outputs["pages"]) == 2, outputs
print("ok   a workflow runs the five tools and gets their variables")

result = run_workflow([tool_node("scrape", {"url": SHOP + "gone"})], {"text": ["scrape", "markdown"]})
assert result["status"] == "failed" and "responded 404" in result["error"], result
assert TOKEN not in json.dumps(result)
print("ok   a missing page stops the workflow with the reason")
