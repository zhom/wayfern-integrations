"""LangChain's standard tests against the real API. They run only with WAYFERN_API_TOKEN."""

from __future__ import annotations

import os
from typing import Any

import pytest
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import BaseTool
from langchain_tests.integration_tests import RetrieversIntegrationTests, ToolsIntegrationTests

from langchain_wayfern import (
    WayfernExtract,
    WayfernLoader,
    WayfernRetriever,
    WayfernScrape,
    WayfernSearch,
)

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("WAYFERN_API_TOKEN"), reason="needs WAYFERN_API_TOKEN"),
]
SHOP = "https://books.toscrape.com/"


class TestSearch(ToolsIntegrationTests):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return WayfernSearch

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"query": "scrapy documentation"}


class TestScrape(ToolsIntegrationTests):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return WayfernScrape

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"url": SHOP}


class TestExtract(ToolsIntegrationTests):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return WayfernExtract

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"urls": [SHOP], "prompt": "the first three books with title and price"}


class TestRetriever(RetrieversIntegrationTests):
    @property
    def retriever_constructor(self) -> type[BaseRetriever]:
        return WayfernRetriever

    @property
    def retriever_constructor_params(self) -> dict[str, Any]:
        return {"k": 2}

    @property
    def retriever_query_example(self) -> str:
        return "scrapy documentation"


def test_loader_scrapes_and_crawls() -> None:
    page = WayfernLoader(SHOP).load()[0]
    assert "A Light in the" in page.page_content
    assert page.metadata["source"] == SHOP
    assert len(WayfernLoader(SHOP, crawl=True, options={"limit": 3}).load()) == 3
