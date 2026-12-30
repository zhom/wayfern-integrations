"""The real API. Runs only with WAYFERN_API_TOKEN."""

from __future__ import annotations

import os

import pytest
from conftest import crawl

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("WAYFERN_API_TOKEN"), reason="needs WAYFERN_API_TOKEN"),
]


def test_reads_real_pages() -> None:
    result = crawl(
        [
            {"url": "https://books.toscrape.com/", "meta": {"wayfern": {"formats": ["markdown"]}}},
            {"url": "https://jsonplaceholder.typicode.com/todos/1"},
            {"url": "https://books.toscrape.com/nope", "meta": {"handle_httpstatus_all": True}},
        ],
        {},
    )
    by_url = {r["url"]: r for r in result["responses"]}
    page = by_url["https://books.toscrape.com/"]
    assert page["h1"] == "All products"
    assert "A Light in the" in page["wayfern"]["markdown"]
    assert by_url["https://jsonplaceholder.typicode.com/todos/1"]["json"]["id"] == 1
    assert by_url["https://books.toscrape.com/nope"]["status"] == 404
    assert result["stats"]["wayfern/pages"] == 2
