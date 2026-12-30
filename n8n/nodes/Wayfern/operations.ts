import {
	NodeOperationError,
	sleep,
	type IDataObject,
	type IExecuteFunctions,
	type INodeExecutionData,
} from 'n8n-workflow';

import { request } from './api';

type Operation = (this: IExecuteFunctions, index: number) => Promise<INodeExecutionData[]>;

const POLL_MS = 2_000;
const CRAWL_PAGE_SIZE = 100;
const FINISHED = ['completed', 'failed', 'cancelled'];

const items = (rows: IDataObject[]): INodeExecutionData[] => rows.map((json) => ({ json }));

/** Values of a text field with one entry on each line or between commas. */
export function lines(value: string): string[] {
	return value
		.split(/[\n,]/)
		.map((entry) => entry.trim())
		.filter(Boolean);
}

/** The fields that are filled in. An empty text or list means "not set". */
export function filled(fields: IDataObject): IDataObject {
	return Object.fromEntries(
		Object.entries(fields).filter(([, value]) => value !== '' && !(Array.isArray(value) && value.length === 0)),
	);
}

/** Page options of the form, with more fields of the API as JSON. */
function pageOptions(this: IExecuteFunctions, index: number): IDataObject {
	const { moreFields, ...options } = this.getNodeParameter('options', index, {}) as IDataObject;
	return { ...filled(options), ...json.call(this, moreFields, 'More Fields', index) };
}

function json(this: IExecuteFunctions, value: unknown, field: string, itemIndex: number): IDataObject {
	if (value === undefined || value === '') return {};
	try {
		const parsed: unknown = typeof value === 'string' ? JSON.parse(value) : value;
		if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as IDataObject;
	} catch {
		// The message below names the field.
	}
	throw new NodeOperationError(this.getNode(), `${field} must be a JSON object`, { itemIndex });
}

const scrape: Operation = async function (index) {
	const page = await request.call(this, 'POST', '/api/v1/scrape', {
		body: {
			...pageOptions.call(this, index),
			url: this.getNodeParameter('url', index) as string,
			formats: this.getNodeParameter('formats', index) as string[],
		},
	});
	return items([page]);
};

const screenshot: Operation = async function (index) {
	const { screenshot: file, metadata } = await request.call(this, 'POST', '/api/v1/screenshot', {
		body: {
			...pageOptions.call(this, index),
			url: this.getNodeParameter('url', index) as string,
			capture: { fullPage: this.getNodeParameter('fullPage', index) as boolean },
		},
	});
	const { url, contentType } = file as { url: string; contentType: string };
	const image = (await this.helpers.httpRequest({
		method: 'GET',
		url,
		encoding: 'arraybuffer',
	})) as ArrayBuffer;
	const name = `screenshot.${contentType.split('/')[1]}`;
	const data = await this.helpers.prepareBinaryData(Buffer.from(image), name, contentType);
	return [{ json: { ...(file as IDataObject), metadata }, binary: { data } }];
};

const extract: Operation = async function (index) {
	const schema = json.call(this, this.getNodeParameter('schema', index), 'JSON Schema', index);
	const { data, sources } = await request.call(this, 'POST', '/api/v1/extract', {
		body: {
			...pageOptions.call(this, index),
			urls: lines(this.getNodeParameter('urls', index) as string),
			prompt: this.getNodeParameter('prompt', index) as string,
			...(Object.keys(schema).length ? { schema } : {}),
		},
	});
	return items([{ data, sources }]);
};

const search: Operation = async function (index) {
	const source = this.getNodeParameter('source', index) as string;
	const { includeDomains, excludeDomains, ...options } = this.getNodeParameter(
		'searchOptions',
		index,
		{},
	) as IDataObject;
	const readPages = source === 'web' && (this.getNodeParameter('readPages', index) as boolean);
	const found = await request.call(this, 'POST', '/api/v1/search', {
		body: {
			...filled({
				...options,
				includeDomains: lines((includeDomains as string | undefined) ?? ''),
				excludeDomains: lines((excludeDomains as string | undefined) ?? ''),
			}),
			query: this.getNodeParameter('query', index) as string,
			limit: this.getNodeParameter('limit', index) as number,
			sources: [source],
			...(readPages ? { scrapeOptions: { formats: ['markdown'] } } : {}),
		},
	});
	const results = (found[source] as IDataObject[] | undefined) ?? [];
	const [failed] = (found.failed as Array<{ message: string }> | undefined) ?? [];
	if (!results.length && failed) {
		throw new NodeOperationError(this.getNode(), failed.message, { itemIndex: index });
	}
	return items(results);
};

const getUrls: Operation = async function (index) {
	const { links } = await request.call(this, 'POST', '/api/v1/map', {
		body: {
			...filled({ search: this.getNodeParameter('contains', index) as string }),
			url: this.getNodeParameter('url', index) as string,
			limit: this.getNodeParameter('limit', index) as number,
		},
	});
	return items(links as IDataObject[]);
};

const crawl: Operation = async function (index) {
	const { includePaths, excludePaths, ...options } = this.getNodeParameter(
		'crawlOptions',
		index,
		{},
	) as IDataObject;
	const started = await request.call(this, 'POST', '/api/v1/crawl', {
		body: {
			...filled({
				...options,
				includePaths: lines((includePaths as string | undefined) ?? ''),
				excludePaths: lines((excludePaths as string | undefined) ?? ''),
			}),
			url: this.getNodeParameter('url', index) as string,
			limit: this.getNodeParameter('limit', index) as number,
			scrapeOptions: { formats: this.getNodeParameter('formats', index) as string[] },
		},
	});
	const path = `/api/v1/crawl/${String(started.id)}`;
	let job = started;
	while (!FINISHED.includes(job.status as string)) {
		await sleep(POLL_MS);
		({ job } = (await request.call(this, 'GET', path, { qs: { limit: 1 } })) as { job: IDataObject });
	}
	const pages: IDataObject[] = [];
	for (let skip = 0; skip < (job.completed as number); skip += CRAWL_PAGE_SIZE) {
		const part = await request.call(this, 'GET', path, { qs: { skip, limit: CRAWL_PAGE_SIZE } });
		pages.push(...(part.data as IDataObject[]));
	}
	if (!pages.length) {
		const reason = (job.error as string | null) ?? `The crawl ended as ${String(job.status)} with no pages`;
		throw new NodeOperationError(this.getNode(), reason, { itemIndex: index });
	}
	return items(pages);
};

export const OPERATIONS: Record<string, Record<string, Operation>> = {
	page: { scrape, screenshot, extract },
	site: { getUrls, crawl },
	web: { search },
};
