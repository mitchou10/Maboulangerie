"""How the MCP server talks to the rest of the backend: through its own REST API, in the process.

A tool never reads the database by itself. It makes the request a client of the API would make,
with the API key it was called with (`X-API-Key`), and the application answers it like any other:
who may use which service, the rate limits of the groups, the JSON Schema of each task, the hand-off
to the queue. So the MCP server and the REST API cannot disagree, and a rule is written once.
"""

import contextvars
import json
from typing import Any

import httpx
from fastapi import FastAPI

# The key of the request being served (set by app.mcp.auth, once it has checked it).
current_api_key: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "mcp_api_key", default=None
)

_api: FastAPI | None = None


def bind(api: FastAPI) -> None:
    """The application the requests go to. Done once, where the MCP server is mounted."""
    global _api
    _api = api


class ApiError(Exception):
    """The REST API refused the request: its status and its reason, for the model to act on."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _detail(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if detail is None:
        return response.text or f"HTTP {response.status_code}"
    return detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)


async def request(
    method: str,
    path: str,
    *,
    key: str | None = None,
    params: dict[str, Any] | None = None,
    body: Any = None,
) -> Any:
    """Calls `path` of the API as the holder of `key` (the key of the current request by default).
    Raises ApiError for a status of 400 or more."""
    api_key = key or current_api_key.get()
    if api_key is None or _api is None:
        raise ApiError(401, "Not authenticated")
    params = {name: value for name, value in (params or {}).items() if value is not None}
    transport = httpx.ASGITransport(app=_api)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://maboulangerie.internal",
        headers={"X-API-Key": api_key},
        timeout=60,
    ) as client:
        response = await client.request(method, path, params=params, json=body)
    if response.status_code >= 400:
        raise ApiError(response.status_code, _detail(response))
    return response.json() if response.content else None
