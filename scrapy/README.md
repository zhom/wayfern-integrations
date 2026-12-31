# scrapy-wayfern

A Scrapy download handler for [Wayfern](https://wayfern.com). Your spider sends its requests to hosted anti-detect browsers and gets the rendered HTML. Selectors, pipelines, retries and feeds stay as they are.

```bash
pip install scrapy-wayfern
```

Make an API token at [wayfern.com/tokens](https://wayfern.com/tokens) with the scope `web`, and set it as `WAYFERN_API_TOKEN` in the environment or in the Scrapy settings. A new account gets 400 free credits ($5) once, without a card. The [pricing page](https://wayfern.com/pricing) has the price of a page.

## Send every request to Wayfern

```python
# settings.py
DOWNLOAD_HANDLERS = {
    "http": "scrapy_wayfern.WayfernDownloadHandler",
    "https": "scrapy_wayfern.WayfernDownloadHandler",
}
```

Set `meta={"wayfern": False}` on a request that Scrapy must send itself, such as an image or a form.

## Send only some requests

This needs Scrapy 2.20 or newer.

```python
# settings.py
DOWNLOAD_HANDLERS_BY_NAME = {"wayfern": "scrapy_wayfern.WayfernDownloadHandler"}

# in the spider
yield scrapy.Request(url, meta={"download_handler": "wayfern"})
```

## Options

`WAYFERN_OPTIONS` holds the options for all requests. `meta["wayfern"]` holds those of one request and wins. The names are the ones of the [scrape API](https://wayfern.com/docs/api).

```python
WAYFERN_OPTIONS = {"country": "us"}

yield scrapy.Request(
    url,
    meta={
        "wayfern": {
            "country": "de",
            "waitForSelector": ".price",
            "actions": [{"type": "click", "selector": "button.more"}],
            "formats": ["markdown", "screenshot"],
        }
    },
)
```

Other formats arrive in `response.wayfern`:

```python
def parse(self, response):
    yield {
        "title": response.css("h1::text").get(),
        "markdown": response.wayfern["markdown"],
        "screenshot": response.wayfern["screenshot"]["url"],
    }
```

## What to know

- A page that answers with JSON gives you a `JsonResponse`, so `response.json()` works.
- `response.url` is the address after redirects.
- An error keeps its HTTP status, so Scrapy's retry middleware tries 429 and 503 again. The header `Wayfern-Error` has the error code.
- A wrong token or an empty balance stops the spider with the reason `wayfern_unauthorized` or `wayfern_no_credits`.
- The stats `wayfern/pages`, `wayfern/credits` and `wayfern/errors/*` show what a crawl did and what it cost.
- Scrapy's own headers are not sent to the site, because they would contradict the browser. Put headers that the site needs in the `headers` option.
- Scrapy reads `robots.txt` itself, so `ROBOTSTXT_OBEY` works.
- Set `CONCURRENT_REQUESTS` to no more than the [pages your plan opens at once](https://wayfern.com/docs/limits).

Works with Scrapy 2.14 and newer.

## Tests

```bash
uv run --group dev pytest
```

With `WAYFERN_API_TOKEN` set, the tests also read three real pages.

Questions and bugs: [GitHub issues](https://github.com/zhom/wayfern-integrations/issues) or contact@wayfern.com. MIT license.
