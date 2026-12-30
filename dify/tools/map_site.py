from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from wayfern_api.client import Client, filled


class MapSite(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        answer = Client(self.runtime.credentials).post(
            "/map",
            filled(
                url=tool_parameters.get("url"),
                search=tool_parameters.get("contains"),
                limit=int(tool_parameters.get("limit") or 50),
            ),
        )
        links = answer.get("links") or []
        yield self.create_variable_message("links", links)
        yield self.create_text_message("\n".join(link["url"] for link in links) or "No pages found.")
        yield self.create_json_message({"links": links})
