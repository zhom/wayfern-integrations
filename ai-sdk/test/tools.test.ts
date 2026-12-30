import assert from 'node:assert/strict';
import { test } from 'node:test';
import { generateText, isStepCount } from 'ai';
import { MockLanguageModelV4 } from 'ai/test';
import { wayfernExtract, wayfernScrape, wayfernSearch, wayfernTools } from '../src/index.ts';

const SHOP = 'https://books.toscrape.com/';
const usage = {
  inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 },
  outputTokens: { total: 1, text: 1, reasoning: 0 },
};

/** A model that calls one tool, then answers. */
function modelThatCalls(toolName: string, input: object) {
  let step = 0;
  return new MockLanguageModelV4({
    doGenerate: async () =>
      step++ === 0
        ? {
            content: [{ type: 'tool-call', toolCallId: '1', toolName, input: JSON.stringify(input) }],
            finishReason: { unified: 'tool-calls', raw: undefined },
            usage,
            warnings: [],
          }
        : {
            content: [{ type: 'text', text: 'done' }],
            finishReason: { unified: 'stop', raw: undefined },
            usage,
            warnings: [],
          },
  });
}

async function firstStep(tools: Parameters<typeof generateText>[0]['tools'], name: string, input: object) {
  const { steps } = await generateText({
    model: modelThatCalls(name, input),
    prompt: 'go',
    tools: tools!,
    stopWhen: isStepCount(3),
  });
  assert.equal(steps.length, 2, 'the model gets the result and answers');
  return steps[0]!;
}

test('a build without a token works, and the first call says what is missing', async (t) => {
  const env = { ...process.env };
  delete process.env.WAYFERN_API_TOKEN;
  delete process.env.WAYFERN_TOKEN;
  t.after(() => Object.assign(process.env, env));
  const step = await firstStep(wayfernTools(), 'wayfernScrape', { url: SHOP });
  const failure = step.content.find((part) => part.type === 'tool-error');
  assert.match(String(failure?.error), /WAYFERN_API_TOKEN/);
});

test('fixed options go to the API, and the model cannot change them', async (t) => {
  const bodies: unknown[] = [];
  t.mock.method(globalThis, 'fetch', async (_url: string, init: RequestInit) => {
    bodies.push(JSON.parse(String(init.body)));
    return Response.json({ success: true, data: { web: [] }, credits: 0 });
  });
  const tools = { search: wayfernSearch({ token: 'wf_test', limit: 9, country: 'de' }) };
  await firstStep(tools, 'search', { query: 'prices', limit: 100 });
  assert.deepEqual(bodies, [{ limit: 9, country: 'de', query: 'prices' }]);
});

test('a refused page reaches the model as a reason', async (t) => {
  t.mock.method(globalThis, 'fetch', async () =>
    Response.json({ error: 'not_found', code: 404, message: `${SHOP} responded 404` }, { status: 404 }),
  );
  const step = await firstStep({ read: wayfernScrape({ token: 'wf_test' }) }, 'read', { url: SHOP });
  assert.match(String(step.content.find((part) => part.type === 'tool-error')?.error), /responded 404/);
});

const live = { skip: process.env.WAYFERN_API_TOKEN ? false : 'needs WAYFERN_API_TOKEN', concurrency: true };
test('the real API', live, async (t) => {
  const output = async (tools: Parameters<typeof firstStep>[0], name: string, input: object) =>
    JSON.stringify((await firstStep(tools, name, input)).toolResults[0]?.output);
  await Promise.all([
    t.test('search', async () => {
      assert.match(await output(wayfernTools(), 'wayfernSearch', { query: 'scrapy' }), /scrapy\.org/);
    }),
    t.test('scrape', async () => {
      assert.match(await output(wayfernTools(), 'wayfernScrape', { url: SHOP }), /A Light in the/);
    }),
    t.test('extract with a schema', async () => {
      const schema = {
        type: 'object',
        properties: { titles: { type: 'array', items: { type: 'string' } } },
        required: ['titles'],
      };
      const input = { urls: [SHOP], prompt: 'the first three book titles' };
      assert.match(await output({ x: wayfernExtract({ schema }) }, 'x', input), /"titles":\["A Light/);
    }),
  ]);
});
