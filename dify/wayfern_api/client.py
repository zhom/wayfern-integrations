"""The Wayfern REST API: https://wayfern.com/docs/api."""

import time
from typing import Any

import requests

API_URL = "https://api.wayfern.com/api/v1"
TIMEOUT_SECONDS = 110
RETRY_STATUSES = (429, 503)
RETRY_WAIT_SECONDS = 3


class WayfernError(Exception):
    """A text for the person who runs the tool. It never has the token."""


class Client:
    def __init__(self, credentials: dict[str, Any]) -> None:
        token = str(credentials.get("api_token") or "").strip()
        if not token:
            raise WayfernError("Enter an API token from https://wayfern.com/tokens.")
        self._headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    def get(self, path: str, query: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._send("GET", path, params=query)

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._send("POST", path, json=body)

    def _send(self, method: str, path: str, **request: Any) -> dict[str, Any]:
        """The ``data`` of the answer. Tries once more when the API is busy."""
        for last_try in (False, True):
            try:
                response = requests.request(
                    method,
                    API_URL + path,
                    headers=self._headers,
                    timeout=TIMEOUT_SECONDS,
                    allow_redirects=False,
                    **request,
                )
            except requests.RequestException as error:
                reason = type(error).__name__
                raise WayfernError(f"Wayfern did not answer ({reason}). Try again later.") from None
            if response.status_code not in RETRY_STATUSES or last_try:
                break
            time.sleep(RETRY_WAIT_SECONDS)
        try:
            answer = response.json()
        except ValueError:
            answer = {}
        if response.ok and "data" in answer:
            return answer["data"]
        if answer.get("message"):
            raise WayfernError(f"{answer['message']} ({answer.get('error', response.status_code)})")
        raise WayfernError(f"Wayfern answered with the status {response.status_code}. Try again later.")


def filled(**values: Any) -> dict[str, Any]:
    """Leaves out the parameters that a person or a model left empty."""
    return {key: value for key, value in values.items() if value not in (None, "", [])}


def lines(value: Any) -> list[str]:
    """Entries of a text with one on each line or between commas."""
    return [entry.strip() for entry in str(value or "").replace(",", "\n").split("\n") if entry.strip()]
