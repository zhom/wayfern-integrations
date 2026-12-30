from __future__ import annotations

from typing import Any

from scrapy.http import HtmlResponse


class WayfernResponse(HtmlResponse):
    """An HTML response with the rest of the API's answer in ``wayfern``.

    ``wayfern`` holds ``metadata`` and each format that the request asked for, such as
    ``markdown`` or ``screenshot``.
    """

    attributes: tuple[str, ...] = (*HtmlResponse.attributes, "wayfern")

    def __init__(self, *args: Any, wayfern: dict[str, Any] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.wayfern: dict[str, Any] = wayfern or {}
