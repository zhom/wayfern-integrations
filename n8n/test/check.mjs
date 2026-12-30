/** Checks what the workflow of `workflow.mjs` gave. Without a token, each node must show the refusal. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const output = readFileSync(process.argv[2], 'utf8');
const { data } = JSON.parse(output.slice(output.indexOf('{')));
const items = (name) => {
	const [run] = data.resultData.runData[name];
	return run.data.main[0];
};
const names = ['Scrape', 'Screenshot', 'Extract', 'Search', 'Urls', 'Crawl', 'Missing'];

if (process.env.WAYFERN_API_TOKEN) {
	const [page] = items('Scrape');
	assert.match(page.json.markdown, /A Light in the/);
	assert.ok(page.json.links.length > 10);
	const [image] = items('Screenshot');
	assert.equal(image.binary.data.mimeType, 'image/png');
	const [extracted] = items('Extract');
	assert.equal(extracted.json.data.titles.length, 3);
	assert.equal(items('Search').length, 3);
	assert.ok(items('Search').every(({ json }) => json.title && json.url));
	assert.equal(items('Urls').length, 5);
	assert.equal(items('Crawl').length, 3);
	assert.match(items('Missing')[0].json.error, /responded 404/);
	console.log('ok: 7 operations against the real API');
} else {
	for (const name of names) assert.match(items(name)[0].json.error, /Invalid, revoked, or expired API token/, name);
	console.log('ok: the node loads, and shows why the API refused');
}
