"""A stand-in for the Wayfern API, with the shapes of its real answers. Usage: fake_api.py PORT"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

TOKEN = "wf_test_token"
SHOP = "https://books.toscrape.com/"
PAGE = {"metadata": {"title": "https://books.toscrape.com/", "sourceUrl": SHOP, "statusCode": 200}, "markdown": "# Books"}
LINKS = [{"url": f"{SHOP}page-{n}.html", "title": str(n), "description": None} for n in (1, 2)]
polls = 0


class Handler(BaseHTTPRequestHandler):
    def _answer(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data if status != 200 else {"success": True, "data": data, "credits": 0.1}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _refused(self) -> bool:
        if self.headers["Authorization"] == f"Bearer {TOKEN}":
            return False
        self._answer({"error": "unauthorized", "code": 401, "message": "Invalid, revoked, or expired API token"}, 401)
        return True

    def do_GET(self) -> None:
        global polls
        if self._refused():
            return
        if self.path == "/api/v1/usage":
            return self._answer({"credits": {"remaining": 5}})
        polls += 1
        done = polls > 1
        self._answer({"job": {"id": "c1", "status": "completed" if done else "scraping"}, "data": [PAGE] * (2 if done else 0)})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self._refused():
            return
        if str(body.get("url", "")).endswith("gone"):
            return self._answer({"error": "not_found", "code": 404, "message": f"{body['url']} responded 404"}, 404)
        answers = {
            "/api/v1/search": {"web": [{"position": 1, "url": SHOP, "title": "Books", "document": PAGE}], "failed": []},
            "/api/v1/scrape": PAGE,
            "/api/v1/extract": {"data": {"titles": ["A Light in the Attic"]}, "sources": []},
            "/api/v1/map": {"links": LINKS},
            "/api/v1/crawl": {"id": "c1", "status": "queued"},
        }
        self._answer(answers[self.path])

    def log_message(self, *args: Any) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
