from __future__ import annotations

import os
from functools import cached_property
from typing import Any

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from wayfern_sdk import AsyncWayfern, Wayfern


def _token_from_env() -> SecretStr:
    for name in ("WAYFERN_API_TOKEN", "WAYFERN_TOKEN"):
        if token := os.environ.get(name):
            return SecretStr(token)
    raise ValueError(
        "Set WAYFERN_API_TOKEN or pass wayfern_api_token. "
        "Make a token at https://wayfern.com/tokens."
    )


class WayfernClients(BaseModel):
    """The API token and the clients that every component shares."""

    model_config = ConfigDict(ignored_types=(cached_property,))

    wayfern_api_token: SecretStr = Field(default_factory=_token_from_env)
    """API token. Read from ``WAYFERN_API_TOKEN`` when it is not given."""

    options: dict[str, Any] = Field(default_factory=dict)
    """More fields of the API request, in snake case, such as ``{"country": "de"}``."""

    @cached_property
    def _wayfern(self) -> Wayfern:
        return Wayfern(self.wayfern_api_token.get_secret_value())

    @cached_property
    def _awayfern(self) -> AsyncWayfern:
        return AsyncWayfern(self.wayfern_api_token.get_secret_value())


def page_to_document(page: dict[str, Any], url: str | None = None) -> Document:
    """The Markdown of a scraped page, with the metadata that has a value."""
    meta = page.get("metadata") or {}
    source = meta.get("sourceUrl") or url
    known = {
        "source": source,
        "title": meta.get("title"),
        "description": meta.get("description"),
        "language": meta.get("language"),
        "published_time": meta.get("publishedTime"),
    }
    return Document(
        page_content=page.get("markdown") or "",
        metadata={key: value for key, value in known.items() if value},
    )
