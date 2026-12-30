import time
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from wayfern_api.client import Client, WayfernError, filled, lines

MAX_PAGES = 100
POLL_SECONDS = 2
#: Dify stops a plugin call after some minutes, so the tool ends before that.
WAIT_SECONDS = 540


class Crawl(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        client = Client(self.runtime.credentials)
        job = client.post(
            "/crawl",
            filled(
                url=tool_parameters.get("url"),
                limit=min(int(tool_parameters.get("limit") or 10), MAX_PAGES),
                includePaths=lines(tool_parameters.get("include_paths")),
                scrapeOptions={"formats": ["markdown"]},
            ),
        )
        path = f"/crawl/{job['id']}"
        deadline = time.monotonic() + WAIT_SECONDS
        while True:
            answer = client.get(path, {"limit": MAX_PAGES})
            job = answer["job"]
            if job["status"] in ("completed", "failed", "cancelled") or time.monotonic() > deadline:
                break
            time.sleep(POLL_SECONDS)
        pages = [_page(page) for page in answer.get("data") or []]
        if not pages:
            raise WayfernError(job.get("error") or f"The crawl ended as {job['status']} with no pages.")
        yield self.create_variable_message("pages", pages)
        yield self.create_text_message("\n\n".join(f"# {page['url']}\n\n{page['markdown']}" for page in pages))
        yield self.create_json_message({"status": job["status"], "pages": pages})


def _page(page: dict[str, Any]) -> dict[str, Any]:
    metadata = page.get("metadata") or {}
    return {
        "url": metadata.get("sourceUrl"),
        "title": metadata.get("title"),
        "markdown": page.get("markdown") or "",
    }
