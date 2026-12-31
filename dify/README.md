# Wayfern

Tools for [Wayfern](https://wayfern.com), an API that searches the web and reads pages in hosted anti-detect browsers. A workflow or an agent can also read pages that need JavaScript or block bots.

The plugin needs a Wayfern account with credits, and Dify 1.15.0 or later. A new account gets 400 free credits ($5) once, without a card. The [pricing page](https://wayfern.com/pricing) has the price of each call.

Source code: https://github.com/zhom/wayfern-integrations/tree/main/dify

## Setup

1. Make an API token at [wayfern.com/tokens](https://wayfern.com/tokens) with the scopes `web` and `search`. It starts with `wf_` and is shown once.
2. In Dify, install the plugin, open Wayfern under the tools, select **Authorize** and paste the token.

Dify must reach `https://api.wayfern.com` over HTTPS. The plugin connects to no other address.

## Tools

| Tool | What it gives |
| --- | --- |
| Search the web | Ranked web, news or image results. It can also read each web result as Markdown |
| Read a page | A web page or PDF as Markdown |
| Extract data | The data you describe from up to 20 pages, as JSON. A JSON Schema fixes its shape |
| List the pages of a site | The addresses of a site, from its sitemap and links |
| Crawl a site | Up to 100 pages of a site as Markdown |

Each tool gives its result as text, as JSON and as a variable for the next step.

## Usage in a workflow

This workflow answers a question from the live web:

1. **Start** with a text input `question`.
2. **Search the web** with the query `question`. Turn on **Read the pages** and set the limit to 3.
3. **LLM** with the text of the search step as context.
4. **Answer**.

## Usage in an agent

Add **Search the web**, **Read a page** and **Extract data** to the agent. The model fills in the query, the addresses and the prompt. You set the other fields, such as the country and the limit, and the model cannot change them.

## Help

Open an [issue](https://github.com/zhom/wayfern-integrations/issues) or write to contact@wayfern.com.
