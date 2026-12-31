# wayfern-ai-sdk

[Vercel AI SDK](https://ai-sdk.dev) tools for [Wayfern](https://wayfern.com), an API that searches the web and reads pages in hosted anti-detect browsers. A model can also read pages that need JavaScript or block bots.

```bash
npm install wayfern-ai-sdk ai zod
```

Make an API token at [wayfern.com/tokens](https://wayfern.com/tokens) with the scopes `web` and `search`, and set it as `WAYFERN_API_TOKEN`. A new account gets 400 free credits ($5) once, without a card. The [pricing page](https://wayfern.com/pricing) has the price of each call.

```ts
import { generateText, isStepCount } from 'ai';
import { wayfernTools } from 'wayfern-ai-sdk';

const { text } = await generateText({
  model: 'anthropic/claude-sonnet-5.6',
  prompt: 'Which of the first three books on books.toscrape.com costs the least?',
  tools: wayfernTools(),
  stopWhen: isStepCount(5),
});
```

| Tool | The model gives | The model gets |
| --- | --- | --- |
| `wayfernSearch` | `query` | Ranked results with title, address and description |
| `wayfernScrape` | `url` | The page or PDF as Markdown |
| `wayfernExtract` | `urls`, `prompt` | JSON with the data it asked for |

## Options

Make a tool on its own to set the other fields of the [API request](https://wayfern.com/docs/api). They have types, and the model cannot change them.

```ts
import { wayfernExtract, wayfernScrape, wayfernSearch } from 'wayfern-ai-sdk';

const tools = {
  search: wayfernSearch({ limit: 10, includeDomains: ['docs.python.org'] }),
  read: wayfernScrape({ country: 'de', waitForSelector: '.price' }),
  prices: wayfernExtract({
    schema: {
      type: 'object',
      properties: { price: { type: 'number' }, currency: { type: 'string' } },
      required: ['price', 'currency'],
    },
  }),
};
```

`token` in the options replaces `WAYFERN_API_TOKEN`.

When a page cannot be read, the tool call fails with the reason, and the AI SDK gives that reason to the model.

Works with AI SDK 6 and 7.

## Tests

`npm test` runs the tools in `generateText` with a scripted model. With `WAYFERN_API_TOKEN` set, it also calls the real API.

Questions and bugs: [GitHub issues](https://github.com/zhom/wayfern-integrations/issues) or contact@wayfern.com. MIT license.
