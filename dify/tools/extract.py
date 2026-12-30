import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from wayfern_api.client import Client, WayfernError, filled, lines


class Extract(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        answer = Client(self.runtime.credentials).post(
            "/extract",
            filled(
                urls=lines(tool_parameters.get("urls")),
                prompt=tool_parameters.get("prompt"),
                schema=_schema(tool_parameters.get("schema")),
                country=tool_parameters.get("country"),
            ),
        )
        data = answer.get("data")
        # A variable of the type object cannot hold a list.
        yield self.create_variable_message("data", data if isinstance(data, dict) else {"items": data})
        yield self.create_text_message(json.dumps(data, ensure_ascii=False))
        yield self.create_json_message(answer)


def _schema(text: Any) -> dict[str, Any] | None:
    if not str(text or "").strip():
        return None
    try:
        schema = json.loads(text)
    except ValueError:
        schema = None
    if not isinstance(schema, dict):
        raise WayfernError("JSON Schema must be a JSON object.")
    return schema
