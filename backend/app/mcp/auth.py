"""Who calls the MCP server: the holder of an API key.

`Authorization: Bearer mbc_...` or `X-API-Key: mbc_...`. A key of a person acts as that person; a
key of a group acts as the group's service account (see app.core.client_keys). Nothing else opens
the server: no Keycloak token and no browser session cookie, so a web page cannot make a browser
call it.

The key is checked at the door, with the request any client would make to be told who it is, so
that an unknown, revoked or expired key gets a 401 and the client knows to ask for another."""

import json

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.registry import CLIENT_KEY_PREFIX
from app.mcp import internal


def key_of(headers: Headers) -> str | None:
    """The API key of a request, from `X-API-Key` or, failing that, a Bearer token."""
    candidate = headers.get("x-api-key") or ""
    if not candidate:
        authorization = headers.get("authorization") or ""
        scheme, _, token = authorization.partition(" ")
        candidate = token.strip() if scheme.lower() == "bearer" else ""
    return candidate if candidate.startswith(CLIENT_KEY_PREFIX) else None


async def _reject(send: Send, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"www-authenticate", b'Bearer realm="maboulangerie"'),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class ApiKeyMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        key = key_of(Headers(scope=scope))
        if key is None:
            await _reject(
                send, "An API key is required (Authorization: Bearer mbc_... or X-API-Key)"
            )
            return
        try:
            # Any call that needs a signed-in caller tells who the key is, or refuses it with a 401.
            await internal.request("GET", "/api/services/mine", key=key, params={"limit": 1})
        except internal.ApiError as error:
            if error.status_code == 401:
                await _reject(send, error.detail)
                return
            raise
        # Each request carries its own key: the server is stateless (see app.mcp.server).
        token = internal.current_api_key.set(key)
        try:
            await self.app(scope, receive, send)
        finally:
            internal.current_api_key.reset(token)
