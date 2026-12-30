import type {
	IAuthenticateGeneric,
	Icon,
	ICredentialTestRequest,
	ICredentialType,
	INodeProperties,
} from 'n8n-workflow';

export class WayfernApi implements ICredentialType {
	name = 'wayfernApi';

	displayName = 'Wayfern API';

	icon: Icon = { light: 'file:../icons/wayfern.svg', dark: 'file:../icons/wayfern.svg' };

	documentationUrl = 'https://wayfern.com/integrations/n8n';

	properties: INodeProperties[] = [
		{
			displayName: 'API Token',
			name: 'apiToken',
			type: 'string',
			typeOptions: { password: true },
			default: '',
			required: true,
			placeholder: 'wf_...',
			description: 'Make it at https://wayfern.com/tokens with the scopes web and search',
		},
	];

	authenticate: IAuthenticateGeneric = {
		type: 'generic',
		properties: { headers: { Authorization: '=Bearer {{$credentials.apiToken}}' } },
	};

	test: ICredentialTestRequest = {
		request: { baseURL: 'https://api.wayfern.com', url: '/api/v1/usage' },
	};
}
