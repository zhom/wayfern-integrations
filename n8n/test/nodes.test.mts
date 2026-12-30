/** The requests that each operation sends, and what it makes of the answers. */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { IDataObject, IExecuteFunctions, INodeExecutionData } from 'n8n-workflow';

const { OPERATIONS, filled, lines } = await import('../dist/nodes/Wayfern/operations.js');

type Call = { method: string; path: string; body?: IDataObject; qs?: IDataObject };

function context(parameters: IDataObject, answer: (call: Call) => unknown) {
	const calls: Call[] = [];
	const self = {
		getNode: () => ({ name: 'Wayfern', type: 'wayfern', typeVersion: 1, position: [0, 0], parameters: {} }),
		getNodeParameter: (name: string, _index: number, fallback?: unknown) => parameters[name] ?? fallback,
		helpers: {
			httpRequestWithAuthentication: async (_credential: string, { method, url, body, qs }: IDataObject) => {
				const call = { method, path: String(url).replace('https://api.wayfern.com', ''), body, qs } as Call;
				calls.push(call);
				return { data: answer(call) };
			},
		},
	};
	const run = (resource: string, operation: string): Promise<INodeExecutionData[]> =>
		OPERATIONS[resource][operation].call(self as unknown as IExecuteFunctions, 0);
	return { calls, run };
}

test('text fields become lists, and empty fields are left out', () => {
	assert.deepEqual(lines(' a.example, b.example\n\nc.example '), ['a.example', 'b.example', 'c.example']);
	assert.deepEqual(filled({ a: '', b: [], c: 0, d: false, e: 'x' }), { c: 0, d: false, e: 'x' });
});

test('scrape joins the options with the JSON fields', async () => {
	const { calls, run } = context(
		{
			url: 'https://a.example',
			formats: ['markdown'],
			options: { country: 'de', waitForSelector: '', moreFields: '{"mobile": true}' },
		},
		() => ({ markdown: '# A' }),
	);
	assert.deepEqual(await run('page', 'scrape'), [{ json: { markdown: '# A' } }]);
	assert.deepEqual(calls[0].body, { country: 'de', mobile: true, url: 'https://a.example', formats: ['markdown'] });
});

test('wrong JSON names the field', async () => {
	const { calls, run } = context({ url: 'x', formats: [], options: { moreFields: '[1]' } }, () => ({}));
	await assert.rejects(run('page', 'scrape'), /More Fields must be a JSON object/);
	assert.equal(calls.length, 0);
});

test('search gives one item for each result, and reads pages only for the web', async () => {
	const parameters = { query: 'q', limit: 2, source: 'news', readPages: true, searchOptions: { includeDomains: 'a.example' } };
	const { calls, run } = context(parameters, () => ({ news: [{ title: 'A' }, { title: 'B' }], failed: [] }));
	assert.deepEqual((await run('web', 'search')).map(({ json }) => json.title), ['A', 'B']);
	assert.deepEqual(calls[0].body, { includeDomains: ['a.example'], query: 'q', limit: 2, sources: ['news'] });
});

test('search with a failed engine is an error and not an empty list', async () => {
	const failed = [{ source: 'web', message: 'No engine answered' }];
	const { run } = context({ query: 'q', limit: 2, source: 'web', readPages: false }, () => ({ web: [], failed }));
	await assert.rejects(run('web', 'search'), /No engine answered/);
});

test('crawl waits for the end and reads every page', async () => {
	let polls = 0;
	const { calls, run } = context({ url: 'https://a.example', limit: 150, formats: ['markdown'], crawlOptions: { includePaths: '^/docs' } }, ({ method, qs }) => {
		if (method === 'POST') return { id: 'c1', status: 'queued', completed: 0 };
		if (qs?.skip === undefined) return { job: { status: ++polls < 2 ? 'scraping' : 'completed', completed: 130 } };
		return { data: Array.from({ length: Math.min(100, 130 - Number(qs.skip)) }, (_, n) => ({ n: Number(qs.skip) + n })) };
	});
	const pages = await run('site', 'crawl');
	assert.equal(pages.length, 130);
	assert.equal(pages[129].json.n, 129);
	assert.deepEqual(calls[0].body?.includePaths, ['^/docs']);
	assert.deepEqual(calls.slice(-2).map(({ qs }) => qs?.skip), [0, 100]);
});

test('a crawl without pages says why', async () => {
	const { run } = context({ url: 'https://a.example', limit: 5, formats: ['markdown'] }, ({ method }) =>
		method === 'POST' ? { id: 'c1', status: 'queued' } : { job: { status: 'failed', completed: 0, error: 'The site refused' } },
	);
	await assert.rejects(run('site', 'crawl'), /The site refused/);
});
