"""Runs the requests from stdin and writes what the callbacks got to stdout."""

from __future__ import annotations

import json
import sys
from collections.abc import AsyncIterator
from typing import Any

import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.http import JsonResponse, Response

HANDLER = "scrapy_wayfern.WayfernDownloadHandler"
job = json.load(sys.stdin)
responses: list[dict[str, Any]] = []


class TestSpider(scrapy.Spider):
    name = "test"

    async def start(self) -> AsyncIterator[scrapy.Request]:
        for number, request in enumerate(job["requests"]):
            yield scrapy.Request(**request, callback=self.parse, dont_filter=True, priority=-number)

    def parse(self, response: Response) -> None:
        found = {
            "type": type(response).__name__,
            "status": response.status,
            "url": response.url,
            "body": response.text,
            "wayfern": getattr(response, "wayfern", None),
        }
        if isinstance(response, JsonResponse):
            found["json"] = response.json()
        else:
            link = response.css("a::attr(href)").get()
            found["h1"] = response.css("h1::text").get()
            found["next"] = link and response.urljoin(link)
        responses.append(found)


process = CrawlerProcess(
    {
        "DOWNLOAD_HANDLERS": {"http": HANDLER, "https": HANDLER},
        "RETRY_PRIORITY_ADJUST": 0,
        "TELNETCONSOLE_ENABLED": False,
        **job["settings"],
    }
)
crawler = process.create_crawler(TestSpider)
process.crawl(crawler)
process.start()
stats = {k: v for k, v in crawler.stats.get_stats().items() if isinstance(v, (int, float, str))}
json.dump({"responses": responses, "stats": stats}, sys.stdout)
