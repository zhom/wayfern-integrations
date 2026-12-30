"""LangChain's standard tests, and our parsing of the API's answers."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from langchain_core.tools import BaseTool, ToolException
from langchain_tests.unit_tests import ToolsUnitTests
from wayfern_sdk import Wayfern

from langchain_wayfern import (
    WayfernExtract,
    WayfernLoader,
    WayfernRetriever,
    WayfernScrape,
    WayfernSearch,
)

ENV = ({"WAYFERN_API_TOKEN": "wf_env"}, {}, {"wayfern_api_token": "wf_env"})


class TestSearch(ToolsUnitTests):
    init_from_env_params = ENV

    @property
    def tool_constructor(self) -> type[BaseTool]:
        return WayfernSearch

    @property
    def tool_constructor_params(self) -> dict[str, Any]:
        return {"wayfern_api_token": "wf_test"}

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"query": "scrapy"}


class TestScrape(TestSearch):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return WayfernScrape

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"url": "https://example.com"}


class TestExtract(TestSearch):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return WayfernExtract

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"urls": ["https://example.com"], "prompt": "the title"}


def answer(component: Any, body: dict[str, Any], status: int = 200) -> list[httpx.Request]:
    """Let the component's own client talk to a transport that gives ``body``."""
    seen: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json=body)

    client = Wayfern("wf_test", max_retries=0)
    client._http._client = httpx.Client(
        base_url="https://api.wayfern.com", transport=httpx.MockTransport(reply)
    )
    component.__dict__["_wayfern"] = client
    return seen


def test_missing_token_says_where_to_get_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WAYFERN_API_TOKEN", raising=False)
    monkeypatch.delenv("WAYFERN_TOKEN", raising=False)
    with pytest.raises(ValueError, match="https://wayfern.com/tokens"):
        WayfernSearch()


def test_the_earlier_variable_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WAYFERN_API_TOKEN", raising=False)
    monkeypatch.setenv("WAYFERN_TOKEN", "wf_earlier")
    assert WayfernSearch().wayfern_api_token.get_secret_value() == "wf_earlier"


def test_a_refused_page_goes_back_to_the_model() -> None:
    tool = WayfernScrape(wayfern_api_token="wf_test")
    answer(tool, {"error": "blocked", "code": 503, "message": "The site blocked us"}, 503)
    assert tool.invoke({"url": "https://a.example"}) == "blocked: The site blocked us"


def test_search_raises_when_the_engine_failed() -> None:
    tool = WayfernSearch(wayfern_api_token="wf_test", handle_tool_error=False)
    failed = [{"source": "web", "error": "blocked", "message": "No engine answered"}]
    answer(tool, {"data": {"web": [], "failed": failed}, "credits": 0})
    with pytest.raises(ToolException, match="No engine answered"):
        tool.invoke({"query": "x"})


def test_retriever_uses_the_result_text_when_a_page_is_unreadable() -> None:
    retriever = WayfernRetriever(wayfern_api_token="wf_test", k=2)
    page = {"markdown": "# A", "metadata": {"title": "A page", "sourceUrl": "https://a.example/"}}
    web = [
        {"position": 1, "url": "https://a.example", "title": "A", "document": page},
        {"position": 2, "url": "https://b.example", "title": "B", "description": "About B"},
    ]
    seen = answer(retriever, {"data": {"web": web}, "credits": 1})
    first, second = retriever.invoke("letters")
    assert (first.page_content, first.metadata["source"]) == ("# A", "https://a.example/")
    assert (second.page_content, second.metadata["title"]) == ("About B", "B")
    assert b'"scrapeOptions":{"formats":["markdown"]}' in seen[0].content.replace(b" ", b"")


def test_loader_gives_one_document_for_each_page() -> None:
    loader = WayfernLoader(["https://a.example", "https://b.example"], wayfern_api_token="wf_test")
    page = {"markdown": "text", "metadata": {"title": "T", "sourceUrl": "https://a.example/"}}
    answer(loader._clients, {"data": page, "credits": 0.1})
    assert [d.metadata["title"] for d in loader.load()] == ["T", "T"]
