from __future__ import annotations

from typing import Any, Literal

from langchain_core.callbacks import AsyncCallbackManagerForToolRun, CallbackManagerForToolRun
from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field
from wayfern_sdk import WayfernError

from langchain_wayfern._client import WayfernClients

Json = dict[str, Any]


def _refusal(error: WayfernError) -> ToolException:
    # A ToolException goes back to the model, which can then try another page.
    return ToolException(f"{error.code}: {error.message}")


class SearchInput(BaseModel):
    query: str = Field(description="What to search for")


class ScrapeInput(BaseModel):
    url: str = Field(description="The full address of the page, with https://")


class ExtractInput(BaseModel):
    urls: list[str] = Field(description="The full addresses of the pages to read")
    prompt: str = Field(description="What to take from the pages, in plain words")


class WayfernSearch(WayfernClients, BaseTool):
    """Search the web and get ranked results.

    .. code-block:: python

        WayfernSearch(limit=5).invoke("headless browser benchmark")
    """

    name: str = "wayfern_search"
    description: str = (
        "Search the web. Returns ranked results with title, url and description. "
        "Use it to find current information or pages to read."
    )
    args_schema: type[BaseModel] = SearchInput
    handle_tool_error: bool | str | None | Any = True

    limit: int = Field(default=5, ge=1, le=100)
    """Results for each source."""

    source: Literal["web", "news", "images"] = "web"

    def _request(self) -> Json:
        return {"limit": self.limit, "sources": [self.source], **self.options}

    def _results(self, data: Json) -> list[Json]:
        results: list[Json] = data.get(self.source) or []
        failed: list[Json] = data.get("failed") or []
        if not results and failed:
            raise ToolException(f"{failed[0].get('error')}: {failed[0].get('message')}")
        return results

    def _run(self, query: str, run_manager: CallbackManagerForToolRun | None = None) -> list[Json]:
        try:
            return self._results(self._wayfern.search(query, **self._request()).data)
        except WayfernError as error:
            raise _refusal(error) from error

    async def _arun(
        self, query: str, run_manager: AsyncCallbackManagerForToolRun | None = None
    ) -> list[Json]:
        try:
            return self._results((await self._awayfern.search(query, **self._request())).data)
        except WayfernError as error:
            raise _refusal(error) from error


class WayfernScrape(WayfernClients, BaseTool):
    """Read one page as Markdown. The artifact holds the whole answer of the API.

    .. code-block:: python

        WayfernScrape().invoke({"url": "https://example.com"})
    """

    name: str = "wayfern_scrape"
    description: str = (
        "Read a web page or PDF in a real browser, also when it needs JavaScript or blocks bots. "
        "Returns its content as Markdown."
    )
    args_schema: type[BaseModel] = ScrapeInput
    handle_tool_error: bool | str | None | Any = True
    response_format: Literal["content", "content_and_artifact"] = "content_and_artifact"

    def _request(self) -> Json:
        return {"formats": ["markdown"], **self.options}

    def _run(
        self, url: str, run_manager: CallbackManagerForToolRun | None = None
    ) -> tuple[str, Json]:
        try:
            page = self._wayfern.scrape(url, **self._request()).data
        except WayfernError as error:
            raise _refusal(error) from error
        return page.get("markdown") or "", page

    async def _arun(
        self, url: str, run_manager: AsyncCallbackManagerForToolRun | None = None
    ) -> tuple[str, Json]:
        try:
            page = (await self._awayfern.scrape(url, **self._request())).data
        except WayfernError as error:
            raise _refusal(error) from error
        return page.get("markdown") or "", page


class WayfernExtract(WayfernClients, BaseTool):
    """Take structured data from pages, described in plain words or by a JSON Schema.

    .. code-block:: python

        WayfernExtract().invoke(
            {"urls": ["https://example.com/pricing"], "prompt": "each plan with its price"}
        )
    """

    name: str = "wayfern_extract"
    description: str = (
        "Read web pages and return the data you describe as JSON. "
        "Use it for facts such as prices, names or dates, when you know the pages."
    )
    args_schema: type[BaseModel] = ExtractInput
    handle_tool_error: bool | str | None | Any = True

    json_schema: Json | None = None
    """JSON Schema that each result must match."""

    def _request(self, prompt: str) -> Json:
        fields: Json = {"prompt": prompt, **self.options}
        if self.json_schema is not None:
            fields["schema"] = self.json_schema
        return fields

    def _run(
        self,
        urls: list[str],
        prompt: str,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> Any:
        try:
            return self._wayfern.extract(urls, **self._request(prompt)).data["data"]
        except WayfernError as error:
            raise _refusal(error) from error

    async def _arun(
        self,
        urls: list[str],
        prompt: str,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> Any:
        try:
            answer = await self._awayfern.extract(urls, **self._request(prompt))
        except WayfernError as error:
            raise _refusal(error) from error
        return answer.data["data"]
