from __future__ import annotations

from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

from langchain_wayfern._client import WayfernClients, page_to_document


class WayfernLoader(BaseLoader):
    """Load pages, or a whole site, as Markdown documents.

    .. code-block:: python

        WayfernLoader(["https://example.com/a", "https://example.com/b"]).load()
        WayfernLoader("https://example.com/docs", crawl=True, options={"limit": 50}).load()

    Args:
        urls: One address or several.
        crawl: Follow the links of each address and load the pages that are found.
        wayfern_api_token: API token. Read from ``WAYFERN_API_TOKEN`` when it is not given.
        options: More fields of the scrape request, or of the crawl request with ``crawl``.
    """

    def __init__(
        self,
        urls: str | Sequence[str],
        *,
        crawl: bool = False,
        wayfern_api_token: str | None = None,
        options: dict[str, Any] | None = None,
    ) -> None:
        self.urls = [urls] if isinstance(urls, str) else list(urls)
        self.crawl = crawl
        given: dict[str, Any] = (
            {"wayfern_api_token": wayfern_api_token} if wayfern_api_token else {}
        )
        self._clients = WayfernClients(options=options or {}, **given)

    def lazy_load(self) -> Iterator[Document]:
        client, options = self._clients._wayfern, self._clients.options
        for url in self.urls:
            if self.crawl:
                _, pages = client.crawl.run(url, **options)
                yield from (page_to_document(page) for page in pages)
            else:
                yield page_to_document(client.scrape(url, **options).data, url)

    async def alazy_load(self) -> AsyncIterator[Document]:
        client, options = self._clients._awayfern, self._clients.options
        for url in self.urls:
            if self.crawl:
                _, pages = await client.crawl.run(url, **options)
                for page in pages:
                    yield page_to_document(page)
            else:
                yield page_to_document((await client.scrape(url, **options)).data, url)
