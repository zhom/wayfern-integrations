from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from wayfern_api.client import Client, WayfernError


class WayfernProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        try:
            Client(credentials).get("/usage")
        except WayfernError as error:
            raise ToolProviderCredentialValidationError(str(error)) from None
