from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from wayfern_api.client import Client, WayfernError, filled, lines


class Search(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        source = tool_parameters.get("source") or "web"
        body = filled(
            query=tool_parameters.get("query"),
            limit=int(tool_parameters.get("limit") or 5),
            sources=[source],
            includeDomains=lines(tool_parameters.get("include_domains")),
        )
        if source == "web" and tool_parameters.get("read_pages"):
            body["scrapeOptions"] = {"formats": ["markdown"]}
        found = Client(self.runtime.credentials).post("/search", body)
        results = found.get(source) or []
        failed = found.get("failed") or []
        if not results and failed:
            raise WayfernError(failed[0].get("message") or "No search engine answered. Try again later.")
        yield self.create_variable_message("results", results)
        yield self.create_text_message("\n\n".join(_as_text(result) for result in results) or "No results.")
        yield self.create_json_message({"results": results})


def _as_text(result: dict[str, Any]) -> str:
    page = (result.get("document") or {}).get("markdown")
    return f"[{result.get('title')}]({result['url']})\n{page or result.get('description') or ''}".strip()
