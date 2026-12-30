import { tool, type Tool } from 'ai';
import { Wayfern, type Schemas, type ScrapeDocument } from 'wayfern-sdk';
import { z } from 'zod';

export interface ClientOptions {
  /** API token. Read from `WAYFERN_API_TOKEN` when it is not given. */
  token?: string;
}

type Without<Body, Named extends string> = Partial<Omit<Body, Named>>;

/** Each field of the search request except `query`, such as `limit` or `includeDomains`. */
export type SearchOptions = ClientOptions & Without<Schemas['WebSearchRequestDto'], 'query'>;
/** Each field of the scrape request except `url`, such as `country` or `waitForSelector`. */
export type ScrapeOptions = ClientOptions & Without<Schemas['ScrapeRequestDto'], 'url'>;
/** Each field of the extract request except `urls` and `prompt`, such as `schema`. */
export type ExtractOptions = ClientOptions & Without<Schemas['ExtractRequestDto'], 'urls' | 'prompt'>;

type Answer<Method extends 'search' | 'extract'> = Awaited<ReturnType<Wayfern[Method]>>['data'];
export type SearchResults = Answer<'search'>;
export type ExtractedData = Answer<'extract'>;
/** The formats that were asked for, with the address and the title of the page. */
export type PageContent = Omit<ScrapeDocument, 'metadata' | 'id' | 'cached'> & {
  url: string;
  title: ScrapeDocument['metadata']['title'];
};

/** Made at the first call, so that a build without the token does not fail. */
function lazyClient(token: string | undefined): () => Wayfern {
  let client: Wayfern | undefined;
  return () => (client ??= new Wayfern(token === undefined ? {} : { token }));
}

/** Search the web. The model gives the query and gets ranked results. */
export function wayfernSearch({ token, ...options }: SearchOptions = {}): Tool<
  { query: string },
  SearchResults
> {
  const client = lazyClient(token);
  return tool({
    description:
      'Search the web. Returns ranked results with title, url and description. ' +
      'Use it to find current information or pages to read.',
    inputSchema: z.object({
      query: z.string().min(1).describe('What to search for'),
    }),
    execute: async ({ query }) => (await client().search(query, { limit: 5, ...options })).data,
  });
}

/** Read one page or PDF as Markdown, in a real browser. */
export function wayfernScrape({ token, ...options }: ScrapeOptions = {}): Tool<{ url: string }, PageContent> {
  const client = lazyClient(token);
  return tool({
    description:
      'Read a web page or PDF in a real browser, also when it needs JavaScript or blocks bots. ' +
      'Returns its content as Markdown.',
    inputSchema: z.object({
      url: z.string().url().describe('The full address of the page, with https://'),
    }),
    execute: async ({ url }) => {
      const { data } = await client().scrape(url, { formats: ['markdown'], ...options });
      const { metadata, id: _id, cached: _cached, ...content } = data;
      return { url: metadata.sourceUrl, title: metadata.title, ...content };
    },
  });
}

/** Take data from pages, described in plain words or by a JSON Schema in `schema`. */
export function wayfernExtract({ token, ...options }: ExtractOptions = {}): Tool<
  { urls: string[]; prompt: string },
  ExtractedData
> {
  const client = lazyClient(token);
  return tool({
    description:
      'Read web pages and return the data you describe as JSON. ' +
      'Use it for facts such as prices, names or dates, when you know the pages.',
    inputSchema: z.object({
      urls: z.array(z.string().url()).min(1).max(20).describe('The full addresses of the pages'),
      prompt: z.string().min(1).describe('What to take from the pages, in plain words'),
    }),
    execute: async ({ urls, prompt }) => (await client().extract({ ...options, urls, prompt })).data,
  });
}

/** All three tools, with one token. */
export function wayfernTools(options: ClientOptions = {}): {
  wayfernSearch: ReturnType<typeof wayfernSearch>;
  wayfernScrape: ReturnType<typeof wayfernScrape>;
  wayfernExtract: ReturnType<typeof wayfernExtract>;
} {
  return {
    wayfernSearch: wayfernSearch(options),
    wayfernScrape: wayfernScrape(options),
    wayfernExtract: wayfernExtract(options),
  };
}
