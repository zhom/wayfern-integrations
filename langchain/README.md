# langchain-wayfern

LangChain tools, a retriever and a document loader for [Wayfern](https://wayfern.com), an API that searches the web and reads pages in hosted anti-detect browsers. An agent can also read pages that need JavaScript or block bots.

```bash
pip install langchain-wayfern
```

Make an API token at [wayfern.com/tokens](https://wayfern.com/tokens) with the scopes `web` and `search`, and set it as `WAYFERN_API_TOKEN`. A new account gets 400 free credits ($5) once, without a card. The [pricing page](https://wayfern.com/pricing) has the price of each call.

## Tools for an agent

```python
from langchain.agents import create_agent
from langchain_wayfern import WayfernExtract, WayfernScrape, WayfernSearch

agent = create_agent(
    "anthropic:claude-sonnet-5-6",
    tools=[WayfernSearch(limit=5), WayfernScrape(), WayfernExtract()],
)
agent.invoke({"messages": "Compare the prices of the first three books on books.toscrape.com"})
```

| Tool | Input | Output |
| --- | --- | --- |
| `WayfernSearch` | `query` | Ranked results with title, address and description. `source` is `web`, `news` or `images` |
| `WayfernScrape` | `url` | The page or PDF as Markdown. The artifact has the whole answer of the API |
| `WayfernExtract` | `urls`, `prompt` | JSON with the data you describe. Set `json_schema` to fix its shape |

When a page cannot be read, the tool gives the reason to the model instead of raising. Set `handle_tool_error=False` to get a `ToolException`.

## Retriever

It searches the web and gives you the pages as documents.

```python
from langchain_wayfern import WayfernRetriever

documents = WayfernRetriever(k=3).invoke("how do scrapy download handlers work")
```

With `read_pages=False`, each document holds only the text of the search result, and you do not pay for the pages.

## Document loader

```python
from langchain_wayfern import WayfernLoader

pages = WayfernLoader(["https://example.com/a", "https://example.com/b"]).load()
site = WayfernLoader("https://example.com/docs", crawl=True, options={"limit": 50}).load()
```

## More options

`options` takes each other field of the [API request](https://wayfern.com/docs/api) in snake case. This example reads the page from a German address and waits for the price:

```python
WayfernScrape(options={"country": "de", "wait_for_selector": ".price"})
```

Everything here also has the async methods of LangChain, such as `ainvoke` and `alazy_load`.

## Tests

```bash
uv run --group dev pytest tests/unit_tests
WAYFERN_API_TOKEN=wf_... uv run --group dev pytest tests/integration_tests
```

Questions and bugs: [GitHub issues](https://github.com/zhom/wayfern-integrations/issues) or contact@wayfern.com. MIT license.
