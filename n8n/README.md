# n8n-nodes-wayfern

An [n8n](https://n8n.io) community node for [Wayfern](https://wayfern.com), an API that searches the web and reads pages in hosted anti-detect browsers. A workflow can also read pages that need JavaScript or block bots.

You need a Wayfern account with credits. A new account gets 400 free credits ($5) once, without a card. The [pricing page](https://wayfern.com/pricing) has the price of each call. The node has no dependencies, and it sends requests to `api.wayfern.com` only.

## Install

In n8n, open **Settings > Community nodes > Install** and enter `n8n-nodes-wayfern`. The [n8n guide](https://docs.n8n.io/integrations/community-nodes/installation/) has more ways.

Tested with n8n 1.123 and 3.7.

## Set up

1. Make an API token at [wayfern.com/tokens](https://wayfern.com/tokens) with the scopes `web` and `search`.
2. In n8n, make a **Wayfern API** credential with the token.

## Operations

| Resource | Operation | What you get |
| --- | --- | --- |
| Page | Scrape | The page or PDF as Markdown, HTML, links, images, emails, a summary and other formats |
| Page | Extract Data | JSON with the data you describe, from up to 20 pages. A JSON Schema fixes its shape |
| Page | Take Screenshot | The image as a file for the next node |
| Site | Crawl | Many pages of a site, one item each |
| Site | Get URLs | The addresses of a site, from its sitemap and links |
| Web | Search | Ranked web, news or image results, one item each. **Read Pages** adds the Markdown of each web result |

**Options > More Fields** takes each other field of the [API request](https://wayfern.com/docs/api) as JSON, for example clicks before the page is read:

```json
{ "actions": [{ "type": "click", "selector": "button.more" }] }
```

An AI Agent node can use the node as a tool.

When a page cannot be read, the node stops with the reason. Set **On Error** to *Continue* to get the reason in the field `error`.

## Example: watch the prices of a competitor

1. **Schedule Trigger**, each morning
2. **Wayfern**, Page: Extract Data, **URLs** `https://example.com/pricing`, **Prompt** *each plan with its monthly price in USD*
3. **Google Sheets**, *Append Row*

## Example: answer from the live web

1. **Chat Trigger**
2. **AI Agent**, with two **Wayfern** nodes as tools: Web: Search and Page: Scrape

## Help

Open an [issue](https://github.com/zhom/wayfern-integrations/issues) or write to contact@wayfern.com.

MIT license.
