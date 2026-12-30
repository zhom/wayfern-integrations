"""Scrapy download handler that reads pages through the Wayfern API."""

from scrapy_wayfern.handler import WayfernDownloadHandler
from scrapy_wayfern.response import WayfernResponse

__all__ = ["WayfernDownloadHandler", "WayfernResponse"]
