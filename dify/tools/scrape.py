from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from wayfern_api.client import Client, filled


class Scrape(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        page = Client(self.runtime.credentials).post(
            "/scrape",
            filled(
                url=tool_parameters.get("url"),
                formats=["markdown"],
                country=tool_parameters.get("country"),
                waitForSelector=tool_parameters.get("wait_for_selector"),
            ),
        )
        markdown = page.get("markdown") or ""
        yield self.create_variable_message("title", (page.get("metadata") or {}).get("title") or "")
        yield self.create_variable_message("markdown", markdown)
        yield self.create_text_message(markdown)
        yield self.create_json_message(page)
