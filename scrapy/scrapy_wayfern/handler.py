from __future__ import annotations

import json
import logging
import os
from typing import TYPE_CHECKING, Any

from scrapy import Request, Selector
from scrapy.exceptions import NotConfigured, NotSupported
from scrapy.http import JsonResponse, Response, TextResponse
from scrapy.utils.httpobj import urlparse_cached
from scrapy.utils.misc import build_from_crawler, load_object

from scrapy_wayfern.response import WayfernResponse

if TYPE_CHECKING:
    from scrapy.crawler import Crawler

logger = logging.getLogger(__name__)

API_URL = "https://api.wayfern.com"
#: Settings and variables that can hold the token, the current name first.
TOKEN_NAMES = ("WAYFERN_API_TOKEN", "WAYFERN_TOKEN")
#: The token or the balance is the problem, so every other request would fail too.
FATAL_STATUSES = {401: "wayfern_unauthorized", 402: "wayfern_no_credits"}


class WayfernDownloadHandler:
    """Reads each page in a hosted Wayfern browser and answers with its HTML.

    Every request that reaches the handler goes to Wayfern, except with
    ``meta={"wayfern": False}`` and for ``robots.txt``.
    """

    lazy = False

    def __init__(self, crawler: Crawler) -> None:
        settings = crawler.settings
        found = (settings.get(name) or os.environ.get(name) for name in TOKEN_NAMES)
        token = next(filter(None, found), None)
        if not token:
            raise NotConfigured(
                "Set WAYFERN_API_TOKEN in the settings or in the environment. "
                "Make a token at https://wayfern.com/tokens."
            )
        self._crawler = crawler
        self._authorization = f"Bearer {token}"
        self._api = str(settings.get("WAYFERN_API_URL") or API_URL).rstrip("/")
        self._options: dict[str, Any] = settings.getdict("WAYFERN_OPTIONS")
        # Scrapy's own client carries the API calls and the requests that skip Wayfern.
        self._http = build_from_crawler(
            load_object(settings["DOWNLOAD_HANDLERS_BASE"]["https"]), crawler
        )
        self._stopping = False

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> WayfernDownloadHandler:
        return cls(crawler)

    async def close(self) -> None:
        await self._http.close()

    async def download_request(self, request: Request) -> Response:
        chosen = request.meta.get("wayfern", True)
        # The API gives robots.txt as a rendered page, which the robots parser cannot read.
        if chosen is False or urlparse_cached(request).path == "/robots.txt":
            return await self._direct(request)
        if request.method != "GET" or request.body:
            raise NotSupported(
                f"Wayfern reads pages with GET, not {request.method}. "
                'Set meta={"wayfern": False} to send this request yourself.'
            )
        options = {**self._options, **(chosen if isinstance(chosen, dict) else {})}
        return self._response(request, await self._scrape(request, options))

    async def _direct(self, request: Request) -> Response:
        response: Response = await self._http.download_request(request)
        return response

    async def _scrape(self, request: Request, options: dict[str, Any]) -> Response:
        formats = [f for f in options.get("formats") or [] if f != "rawHtml"]
        body = {**options, "url": request.url, "formats": ["rawHtml", *formats]}
        call = Request(
            f"{self._api}/api/v1/scrape",
            method="POST",
            headers={"Authorization": self._authorization, "Content-Type": "application/json"},
            body=json.dumps(body),
            meta={
                key: request.meta[key]
                for key in ("download_timeout", "download_maxsize", "download_warnsize")
                if key in request.meta
            },
        )
        return await self._direct(call)

    def _response(self, request: Request, answer: Response) -> Response:
        try:
            content: dict[str, Any] = json.loads(answer.body)
        except ValueError:
            content = {}
        stats = self._crawler.stats
        if answer.status != 200 or "data" not in content:
            code = str(content.get("error") or "no_answer")
            message = str(content.get("message") or f"Wayfern answered {answer.status}")
            if stats:
                stats.inc_value(f"wayfern/errors/{code}")
            if answer.status in FATAL_STATUSES:
                self._stop(FATAL_STATUSES[answer.status], message)
            # The status of the page or of the API, so that Scrapy's retry and HTTP error
            # middlewares treat it as they treat every other response.
            return TextResponse(
                request.url,
                status=answer.status if answer.status != 200 else 502,
                headers={"Wayfern-Error": code},
                body=message.encode(),
                encoding="utf-8",
                request=request,
            )
        page: dict[str, Any] = content["data"]
        if stats:
            stats.inc_value("wayfern/pages")
            stats.inc_value("wayfern/credits", content.get("credits") or 0)
        html = page.pop("rawHtml", None) or ""
        metadata = page.get("metadata") or {}
        url = metadata.get("sourceUrl") or request.url
        status = metadata.get("statusCode") or 200
        if "json" in (metadata.get("contentType") or ""):
            # A browser shows JSON as a page. Give the JSON itself, so response.json() works.
            text = Selector(text=html).xpath("string(//pre)").get() or html
            return JsonResponse(
                url, status=status, body=text.encode(), encoding="utf-8", request=request
            )
        return WayfernResponse(
            url, status=status, body=html.encode(), encoding="utf-8", request=request, wayfern=page
        )

    def _stop(self, reason: str, message: str) -> None:
        if self._stopping or not self._crawler.engine or not self._crawler.spider:
            return
        self._stopping = True
        logger.error("Wayfern refused the request, so the spider stops: %s", message)
        self._crawler.engine.close_spider(self._crawler.spider, reason)
