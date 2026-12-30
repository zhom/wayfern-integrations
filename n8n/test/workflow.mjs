/** Writes the workflow and the credential of the end-to-end test. Usage: workflow.mjs FOLDER */
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';

const SHOP = 'https://books.toscrape.com/';
const steps = {
	Scrape: { resource: 'page', operation: 'scrape', url: SHOP, formats: ['markdown', 'links'], options: { country: 'us' } },
	Screenshot: { resource: 'page', operation: 'screenshot', url: SHOP, fullPage: false },
	Extract: { resource: 'page', operation: 'extract', urls: SHOP, prompt: 'the titles of the first three books', schema: '{"type":"object","properties":{"titles":{"type":"array","items":{"type":"string"}}},"required":["titles"]}' },
	Search: { resource: 'web', operation: 'search', query: 'scrapy documentation', source: 'web', limit: 3 },
	Urls: { resource: 'site', operation: 'getUrls', url: SHOP, limit: 5 },
	Crawl: { resource: 'site', operation: 'crawl', url: SHOP, limit: 3, formats: ['markdown'] },
	Missing: { resource: 'page', operation: 'scrape', url: `${SHOP}no-such-page`, formats: ['markdown'] },
};
const start = { id: 'start', name: 'Start', type: 'n8n-nodes-base.manualTrigger', typeVersion: 1, position: [0, 0], parameters: {} };
const nodes = Object.entries(steps).map(([name, parameters], row) => ({
	id: name,
	name,
	type: 'n8n-nodes-wayfern.wayfern',
	typeVersion: 1,
	position: [220, row * 160],
	parameters,
	credentials: { wayfernApi: { id: 'wayfernTest', name: 'Wayfern' } },
	onError: 'continueRegularOutput',
}));
const workflow = {
	id: 'wayfernTest',
	name: 'Wayfern test',
	active: false,
	versionId: '5f0c4c5e-7c0b-4a8e-9d55-0d1c1c5b7a11',
	nodes: [start, ...nodes],
	connections: { Start: { main: [nodes.map(({ name }) => ({ node: name, type: 'main', index: 0 }))] } },
	settings: { executionOrder: 'v1' },
};
const credential = {
	id: 'wayfernTest',
	name: 'Wayfern',
	type: 'wayfernApi',
	data: { apiToken: process.env.WAYFERN_API_TOKEN || 'wf_wrong' },
};
const folder = process.argv[2];
writeFileSync(join(folder, 'workflow.json'), JSON.stringify([workflow]));
writeFileSync(join(folder, 'credential.json'), JSON.stringify([credential]), { mode: 0o600 });
