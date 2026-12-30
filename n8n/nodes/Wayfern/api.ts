import {
	NodeApiError,
	type IDataObject,
	type IExecuteFunctions,
	type IHttpRequestMethods,
	type JsonObject,
} from 'n8n-workflow';

const BASE_URL = 'https://api.wayfern.com';

/** The `data` of an answer. A refusal is thrown with the API's own message and code. */
export async function request(
	this: IExecuteFunctions,
	method: IHttpRequestMethods,
	path: string,
	{ body, qs }: { body?: IDataObject; qs?: IDataObject } = {},
): Promise<IDataObject> {
	try {
		const answer = (await this.helpers.httpRequestWithAuthentication.call(this, 'wayfernApi', {
			method,
			url: `${BASE_URL}${path}`,
			json: true,
			body,
			qs,
			timeout: 180_000,
		})) as { data: IDataObject };
		return answer.data;
	} catch (error) {
		const failure = new NodeApiError(this.getNode(), error as JsonObject);
		const refused = refusal(error);
		if (refused) {
			// Set here, because n8n ignores the options for an error that it wrapped before.
			failure.message = refused.message;
			failure.description = `Error code: ${refused.error}`;
		}
		throw failure;
	}
}

function refusal(error: unknown): { error: string; message: string } | undefined {
	const { response, context } = error as {
		response?: { data?: unknown };
		context?: { data?: unknown };
	};
	const data = (response?.data ?? context?.data) as { error?: string; message?: string } | undefined;
	return data?.error && data.message ? { error: data.error, message: data.message } : undefined;
}
