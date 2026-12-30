from __future__ import annotations

from typing import Any

from langchain_core.callbacks import (
    AsyncCallbackManagerForRetrieverRun,
    CallbackManagerForRetrieverRun,
)
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import Field

from langchain_wayfern._client import WayfernClients, page_to_document


class WayfernRetriever(WayfernClients, BaseRetriever):
    """Search the web and return the pages that were found, as Markdown.

    .. code-block:: python

        WayfernRetriever(k=3).invoke("how do scrapy download handlers work")
    """

    k: int = Field(default=5, ge=1, le=20)
    """How many documents to return."""

    read_pages: bool = True
    """Read each page. With ``False``, a document holds the text of the search result only."""

    def _request(self, k: int | None) -> dict[str, Any]:
        request: dict[str, Any] = {"limit": k or self.k}
        if self.read_pages:
            request["scrape_options"] = {"formats": ["markdown"]}
        return {**request, **self.options}

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
        k: int | None = None,
    ) -> list[Document]:
        return _documents(self._wayfern.search(query, **self._request(k)).data)

    async def _aget_relevant_documents(
        self,
        query: str,
        *,
        run_manager: AsyncCallbackManagerForRetrieverRun,
        k: int | None = None,
    ) -> list[Document]:
        return _documents((await self._awayfern.search(query, **self._request(k))).data)


def _documents(data: dict[str, Any]) -> list[Document]:
    documents = []
    for result in data.get("web") or []:
        document = page_to_document(result.get("document") or {}, result["url"])
        if not document.page_content:
            # The page could not be read, or was not asked for.
            document.page_content = result.get("description") or ""
        document.metadata.setdefault("title", result.get("title"))
        document.metadata["position"] = result["position"]
        documents.append(document)
    return documents
