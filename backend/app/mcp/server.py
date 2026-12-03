"""The MCP server: what a program (an agent, an IDE, another service) can do with Maboulangerie.

Find the services it may use (list them page by page, search them), read what a task of a service
takes and gives, run a task, and follow it. Every call is made with an API key (see app.mcp.auth)
and goes through the REST API of the backend (see app.mcp.internal): the same access rules, the
same rate limits, the same validation of what a task takes.

Streamable HTTP, stateless (one request, one answer): a call carries its own key and the server
holds nothing between two calls, so any replica of the backend can answer.
"""

import asyncio
import uuid
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.types import Receive, Scope, Send

from app.config import McpSettings
from app.mcp import internal
from app.mcp.auth import ApiKeyMiddleware

MAX_PAGE = 100
DEFAULT_PAGE = 20
POLL_SECONDS = 1.0
FINISHED = ("succeeded", "failed")

INSTRUCTIONS = (
    "Maboulangerie runs tasks (OCR, layout analysis, entity extraction, anonymisation, tables, "
    "spreadsheets, vision models...) on services that workers provide. Typical use: call "
    "`search_services` (or `list_services`, which pages through all of them) to find a service; "
    "call `get_service` to read the contract of its tasks (the JSON Schema of the `input` and of "
    "the `params` a task takes, and of the `output` it gives); call `run_task` with the service, "
    "the task and its input. A task runs in the background: `run_task` returns its `id` at once, "
    "or waits for the result up to `wait_seconds`; otherwise call `get_task` until its status is "
    "succeeded or failed (the result is in `output`). `get_task_logs` says what the worker did, "
    "`list_tasks` lists your tasks. You only see the services of your groups and your own tasks. "
    "Files are not sent: a task reads the S3 key of a file already stored, and returns S3 keys "
    "or data."
)


def _page(limit: int, offset: int) -> dict[str, int]:
    """The page asked for, kept inside what the API accepts."""
    return {"limit": min(max(limit, 1), MAX_PAGE), "offset": max(offset, 0)}


def _error(error: internal.ApiError) -> dict[str, Any]:
    """What the API refused, as a result: the model reads the reason and tries again, or stops."""
    return {"error": error.detail, "status_code": error.status_code}


def _service_summary(service: dict, *, contracts: bool = False) -> dict[str, Any]:
    """A service as a list shows it: what it is and which tasks it has. `contracts` adds the JSON
    Schema of each task (input, params, output), which is long: `get_service` only."""
    tasks = [
        {
            "name": task["name"],
            "description": task["description"],
            **(
                {
                    "input_schema": task["input_schema"],
                    "params_schema": task["params_schema"],
                    "output_schema": task["output_schema"],
                }
                if contracts
                else {}
            ),
        }
        for task in service["tasks"]
    ]
    return {
        "id": service["id"],
        "name": service["name"],
        "description": service["description"],
        "status": service["status"],
        "groups": service["groups"],
        "tasks": tasks,
    }


def _services_page(page: dict) -> dict[str, Any]:
    return {
        "services": [_service_summary(service) for service in page["items"]],
        "total": page["total"],
        "limit": page["limit"],
        "offset": page["offset"],
        "has_more": page["offset"] + len(page["items"]) < page["total"],
    }


def _task_json(task: dict, *, data: bool = True) -> dict[str, Any]:
    """A task as the model needs it. `data` adds what it carried (input, params) and its output."""
    result = {
        "id": task["id"],
        "service": task["service_name"],
        "task": task["task_name"],
        "status": task["status"],
        "finished": task["status"] in FINISHED,
        "progress": task["progress"],
        "progress_message": task["progress_message"],
        "error": task["error"],
        "created_at": task["created_at"],
        "finished_at": task["finished_at"],
    }
    if data and "output" in task:
        result["output"] = task["output"]
    return result


async def _service_id(service: str) -> str:
    """The id of a service given as an id or as its exact name (any case)."""
    try:
        return str(uuid.UUID(service))
    except ValueError:
        pass
    page = await internal.request(
        "GET", "/api/services/mine", params={"q": service, "limit": MAX_PAGE}
    )
    exact = [item for item in page["items"] if item["name"].casefold() == service.casefold()]
    if len(exact) != 1:
        raise internal.ApiError(
            404, f"No service named '{service}' among yours: use search_services to find it"
        )
    return exact[0]["id"]


async def list_services(limit: int = DEFAULT_PAGE, offset: int = 0) -> dict[str, Any]:
    """Lists, page by page, the services you may use (those of your groups), by name.

    limit: services per page (1 to 100, 20 by default). offset: services to skip.
    Returns {"services", "total", "limit", "offset", "has_more"}: while `has_more` is true, call
    again with offset + limit. Each service has its `id`, `name`, `description`, `status` (healthy,
    degraded, down or pending: a service that is down or pending will not run a task) and the
    `name` and `description` of its tasks. `get_service` gives their contract.
    """
    try:
        page = await internal.request("GET", "/api/services/mine", params=_page(limit, offset))
    except internal.ApiError as error:
        return _error(error)
    return _services_page(page)


async def search_services(query: str, limit: int = DEFAULT_PAGE, offset: int = 0) -> dict[str, Any]:
    """Searches, among the services you may use, the ones whose name or description, or the name
    or description of one of their tasks, contains the text (any case): `search_services("ocr")`,
    `search_services("table")`, `search_services("anonymis")`.

    Paged like `list_services`: {"services", "total", "limit", "offset", "has_more"}.
    """
    if not query.strip():
        return {
            "error": "query is empty: use list_services to see all the services",
            "status_code": 422,
        }
    try:
        page = await internal.request(
            "GET", "/api/services/mine", params={"q": query.strip(), **_page(limit, offset)}
        )
    except internal.ApiError as error:
        return _error(error)
    return _services_page(page)


async def get_service(service: str) -> dict[str, Any]:
    """One service with the contract of each of its tasks: the JSON Schema of the `input` it
    takes, of its `params` (optional settings) and of the `output` it gives. Read it before
    `run_task`: an input that does not match is refused.

    service: its id or its exact name.
    """
    try:
        found = await internal.request("GET", f"/api/services/mine/{await _service_id(service)}")
    except internal.ApiError as error:
        return _error(error)
    return _service_summary(found, contracts=True)


async def run_task(
    service: str,
    task: str,
    input: dict[str, Any],
    params: dict[str, Any] | None = None,
    wait_seconds: int = 0,
) -> dict[str, Any]:
    """Runs a task of a service, in the background.

    service: its id or its exact name. task: the name of one of its tasks. input: what the task
    takes (see `get_service`). params: its optional settings. wait_seconds: how long to wait for
    the task to finish before answering (0 to 60; 0 by default: answer at once).

    Returns the task: its `id`, `status` (pending, running, succeeded, failed), `finished`, and,
    once it succeeded, its `output`. If it is not finished, call `get_task` with its `id`. The task
    is refused (with the reason) if the service is not yours, has no worker yet, or if `input` or
    `params` do not match the contract of the task.
    """
    try:
        created = await internal.request(
            "POST",
            f"/api/services/{await _service_id(service)}/tasks/{task}",
            body={"input": input, "params": params or {}},
        )
        deadline = asyncio.get_running_loop().time() + min(
            max(wait_seconds, 0), McpSettings().MCP_MAX_WAIT_SECONDS
        )
        while created["status"] not in FINISHED and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(POLL_SECONDS)
            created = await internal.request("GET", f"/api/tasks/{created['id']}")
    except internal.ApiError as error:
        return _error(error)
    return _task_json(created)


async def get_task(task_id: str) -> dict[str, Any]:
    """The state of a task of yours: `status` (pending, running, succeeded, failed), `progress` (0
    to 100) and its message, `error` if it failed, and its `output` once it succeeded."""
    try:
        found = await internal.request("GET", f"/api/tasks/{task_id}")
    except internal.ApiError as error:
        return _error(error)
    return _task_json(found)


async def list_tasks(
    service: str | None = None,
    status: str | None = None,
    limit: int = DEFAULT_PAGE,
    offset: int = 0,
) -> dict[str, Any]:
    """Lists your tasks, newest first, page by page: {"tasks", "total", "limit", "offset",
    "has_more"} (without their data: `get_task` gives it).

    service: only the tasks of this service (its id or its exact name). status: only pending,
    running, succeeded or failed ones.
    """
    try:
        page = await internal.request(
            "GET",
            "/api/tasks",
            params={
                "service_id": await _service_id(service) if service else None,
                "status": status,
                **_page(limit, offset),
            },
        )
    except internal.ApiError as error:
        return _error(error)
    return {
        "tasks": [_task_json(task, data=False) for task in page["items"]],
        "total": page["total"],
        "limit": page["limit"],
        "offset": page["offset"],
        "has_more": page["offset"] + len(page["items"]) < page["total"],
    }


async def get_task_logs(task_id: str, limit: int = 50, offset: int = 0) -> dict[str, Any]:
    """What the worker said while running a task of yours, oldest first, page by page:
    {"logs": [{"level", "message", "created_at"}], "total", "limit", "offset", "has_more"}."""
    try:
        page = await internal.request(
            "GET", f"/api/tasks/{task_id}/logs", params=_page(limit, offset)
        )
    except internal.ApiError as error:
        return _error(error)
    return {
        "logs": [
            {"level": log["level"], "message": log["message"], "created_at": log["created_at"]}
            for log in page["items"]
        ],
        "total": page["total"],
        "limit": page["limit"],
        "offset": page["offset"],
        "has_more": page["offset"] + len(page["items"]) < page["total"],
    }


TOOLS = (
    list_services,
    search_services,
    get_service,
    run_task,
    get_task,
    list_tasks,
    get_task_logs,
)


def create_mcp_app() -> Starlette:
    """The ASGI application of the server, to mount under /mcp, behind the API key check. Each call
    builds a server of its own (the session manager of the SDK runs once per instance)."""
    server = MCPServer(name="maboulangerie", instructions=INSTRUCTIONS)
    for tool in TOOLS:
        server.tool()(tool)
    app = server.streamable_http_app(
        # The route is the root of this application, mounted under /mcp (not /mcp/mcp).
        streamable_http_path="/",
        # One request, one answer, no session to keep: a call carries its own key (see
        # app.mcp.auth), and any replica of the backend can serve the next one.
        stateless_http=True,
        json_response=True,
        # The Host check of the SDK is for servers without authentication on localhost. This one
        # refuses every call without a valid API key, and reads no cookie.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    app.add_middleware(ApiKeyMiddleware)
    return app


class WithoutSlash:
    """`/mcp` served as `/mcp/`: the mount only matches the second, and a redirect is not
    followed by every client."""

    def __init__(self, mcp_app: Starlette) -> None:
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.mcp_app({**scope, "path": "/", "raw_path": b"/"}, receive, send)
