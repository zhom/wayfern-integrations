"""Real spiders against a local API with the answers of the real one."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from conftest import crawl

PAGE = {
    "metadata": {
        "statusCode": 200,
        "sourceUrl": "https://shop.example/final",
        "contentType": "text/html",
    },
    "rawHtml": "<html><body><h1>Prix : 3 €</h1><a href='/next'>next</a></body></html>",
    "markdown": "# Prix : 3 €",
}
JSON_PAGE = {
    "metadata": {"statusCode": 200, "contentType": "application/json"},
    "rawHtml": "<html><body><pre><code>{&quot;id&quot;: 1}</code></pre></body></html>",
}


class Api(ThreadingHTTPServer):
    calls: list[dict[str, Any]]
    seen: list[tuple[str, str]]
    busy: int


class Handler(BaseHTTPRequestHandler):
    server: Api

    def _send(self, status: int, body: Any, kind: str = "application/json") -> None:
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        self.server.seen.append(("GET", self.path))
        robots = self.path == "/robots.txt"
        text = "User-agent: *\nDisallow: /private" if robots else "<p>direct</p>"
        self._send(200, text, "text/plain" if robots else "text/html")

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append({**body, "authorization": self.headers["Authorization"]})
        url = body["url"]
        if "gone" in url:
            return self._send(404, {"error": "not_found", "message": f"{url} responded 404"})
        if "broke" in url:
            return self._send(402, {"error": "insufficient_credits", "message": "No credits left"})
        if "busy" in url and self.server.busy:
            self.server.busy -= 1
            return self._send(429, {"error": "rate_limited", "message": "Slow down"})
        page = JSON_PAGE if "api.json" in url else PAGE
        self._send(200, {"success": True, "data": page, "credits": 0.1})

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def api() -> Iterator[Api]:
    server = Api(("127.0.0.1", 0), Handler)
    server.calls, server.seen, server.busy = [], [], 2
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


def run(api: Api, *requests: dict[str, Any], **settings: Any) -> dict[str, Any]:
    base = f"http://127.0.0.1:{api.server_port}"
    requests = tuple({**r, "url": r["url"].replace("LOCAL", base)} for r in requests)
    return crawl(requests, {"WAYFERN_API_TOKEN": "wf_test", "WAYFERN_API_URL": base, **settings})


def test_page_becomes_a_normal_response(api: Api) -> None:
    result = run(api, {"url": "https://shop.example/a"})
    page = result["responses"][0]
    assert page["type"] == "WayfernResponse"
    assert (page["status"], page["url"]) == (200, "https://shop.example/final")
    assert page["h1"] == "Prix : 3 €"
    assert page["next"] == "https://shop.example/next"
    assert page["wayfern"]["markdown"] == "# Prix : 3 €"
    assert result["stats"]["wayfern/credits"] == pytest.approx(0.1)
    call = api.calls[0]
    assert call["authorization"] == "Bearer wf_test"
    # Scrapy's own headers would contradict the browser that reads the page.
    assert call.keys() == {"url", "formats", "authorization"}


def test_options_of_the_request_win(api: Api) -> None:
    run(
        api,
        {
            "url": "https://a.example/",
            "meta": {"wayfern": {"country": "de", "formats": ["markdown"]}},
        },
        WAYFERN_OPTIONS={"country": "us", "proxy": "residential"},
    )
    call = api.calls[0]
    assert (call["country"], call["proxy"]) == ("de", "residential")
    assert call["formats"] == ["rawHtml", "markdown"]


def test_json_is_json(api: Api) -> None:
    page = run(api, {"url": "https://a.example/api.json"})["responses"][0]
    assert page["type"] == "JsonResponse"
    assert page["json"] == {"id": 1}


def test_missing_page_keeps_its_status(api: Api) -> None:
    result = run(api, {"url": "https://a.example/gone", "meta": {"handle_httpstatus_list": [404]}})
    assert result["responses"][0]["status"] == 404
    assert result["stats"]["wayfern/errors/not_found"] == 1


def test_rate_limit_is_retried(api: Api) -> None:
    result = run(api, {"url": "https://a.example/busy"})
    assert result["responses"][0]["status"] == 200
    assert len(api.calls) == 3


def test_empty_balance_stops_the_spider(api: Api) -> None:
    urls = [{"url": f"https://a.example/broke/{n}"} for n in range(30)]
    result = run(api, *urls, CONCURRENT_REQUESTS=1)
    assert result["stats"]["finish_reason"] == "wayfern_no_credits"
    assert len(api.calls) < 10


def test_false_and_robots_go_direct(api: Api) -> None:
    result = run(
        api,
        {"url": "LOCAL/direct", "meta": {"wayfern": False}},
        {"url": "LOCAL/private/x"},
        ROBOTSTXT_OBEY=True,
    )
    assert [r["body"] for r in result["responses"]] == ["<p>direct</p>"]
    assert ("GET", "/robots.txt") in api.seen
    assert api.calls == []


def test_post_is_refused_with_the_way_out(api: Api) -> None:
    result = run(api, {"url": "https://a.example/form", "method": "POST", "body": "x=1"})
    assert result["responses"] == []
    assert '"wayfern": False' in result["log"]


def test_without_a_token(api: Api) -> None:
    result = run(api, {"url": "https://a.example/"}, WAYFERN_API_TOKEN="")
    assert "https://wayfern.com/tokens" in result["log"]


def test_earlier_name_of_the_token(api: Api) -> None:
    run(api, {"url": "https://a.example/"}, WAYFERN_API_TOKEN=None, WAYFERN_TOKEN="wf_earlier")
    assert api.calls[0]["authorization"] == "Bearer wf_earlier"


def test_handler_by_name(api: Api) -> None:
    pytest.importorskip("scrapy", minversion="2.20")
    result = run(
        api,
        {"url": "https://a.example/", "meta": {"download_handler": "wayfern"}},
        {"url": "LOCAL/direct"},
        DOWNLOAD_HANDLERS={},
        DOWNLOAD_HANDLERS_BY_NAME={"wayfern": "scrapy_wayfern.WayfernDownloadHandler"},
    )
    assert {r["type"] for r in result["responses"]} == {"WayfernResponse", "HtmlResponse"}
    assert len(api.calls) == 1
