"""Use a Maboulangerie service from an application: find it, run one of its tasks, wait for the
result, read its logs.

    with MaboulangerieClient() as client:
        result = client.run("OCR", "ocr", {"s3_key": "pages/1.jpg"}, {"threshold": 0.5})

The caller is the holder of an API key `mbc_...` (the one of the MCP server; not the `mbk_...` key
of a worker), sent as `X-API-Key`. `MaboulangerieClient` is synchronous, `AsyncMaboulangerieClient`
has the same methods, to `await`.

Reads are retried a few times on network errors and on 502/503/504. Creating a task never is: it
would not be idempotent, so a failure is raised and the caller decides.
"""

import asyncio
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

import httpx

from maboulangerie_sdk.agent import URL_ENV

CLIENT_API_KEY_ENV = "MABOULANGERIE_CLIENT_API_KEY"

REQUEST_TIMEOUT_SECONDS = 30.0
DEFAULT_WAIT_TIMEOUT_SECONDS = 300.0
DEFAULT_POLL_INTERVAL_SECONDS = 0.5
MAX_POLL_INTERVAL_SECONDS = 5.0
# Each poll waits this many times longer than the previous one, up to the maximum.
POLL_BACKOFF = 1.5
READ_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 0.5
RETRIED_STATUSES = frozenset({502, 503, 504})
PAGE_SIZE = 100


# --- errors --------------------------------------------------------------------------------------


class MaboulangerieError(Exception):
    """Base of everything this client raises."""


class ApiError(MaboulangerieError):
    """The backend refused a request. `status_code` and `detail` are what it answered."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(f"HTTP {status_code}: {detail}" if detail else f"HTTP {status_code}")
        self.status_code = status_code
        self.detail = detail


class AuthenticationError(ApiError):
    """401: the key is missing, unknown, revoked or expired."""


class PermissionDeniedError(ApiError):
    """403: the key is valid but may not do this."""


class NotFoundError(ApiError):
    """404: unknown, or not the caller's (the backend does not tell which)."""


class ServiceNotFoundError(NotFoundError):
    """The service does not exist or is not accessible with this key."""


class TaskNotFoundError(NotFoundError):
    """The task does not exist (a task of the service, or a task id) or is not the caller's."""


class InvalidInputError(ApiError):
    """422: the input or the params do not match the task's contract. `detail` says where."""


class ServiceWithoutQueueError(ApiError):
    """409: no worker has registered for the service yet."""


class QueueUnavailableError(ApiError):
    """503: the task could not be handed to the workers (it was marked as failed)."""


class RateLimitedError(ApiError):
    """429: the group's limits are reached."""


class ServerError(ApiError):
    """Any other 5xx, once the retries of a read are spent."""


class BackendUnreachableError(MaboulangerieError):
    """The backend could not be reached (network error, after the retries of a read)."""


class TaskFailedError(MaboulangerieError):
    """The worker reported the task as failed. `task` is its final state; `str()` is its error."""

    def __init__(self, task: "Task") -> None:
        super().__init__(task.error or "The task failed")
        self.task = task


class TaskTimeoutError(MaboulangerieError):
    """The wait ended before the task did. The task goes on: look it up again with `task.id`."""

    def __init__(self, task: "Task", timeout: float) -> None:
        super().__init__(f"Task {task.id} was still {task.status} after {timeout:g}s")
        self.task = task
        self.timeout = timeout


_BY_STATUS: dict[int, type[ApiError]] = {
    401: AuthenticationError,
    403: PermissionDeniedError,
    422: InvalidInputError,
    409: ServiceWithoutQueueError,
    429: RateLimitedError,
    503: QueueUnavailableError,
}


def _detail(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if detail is None:
        return response.text
    if isinstance(detail, str):
        return detail
    # FastAPI's own validation errors: a list of {loc, msg, ...}.
    if isinstance(detail, list):
        return "; ".join(
            f"{'/'.join(str(p) for p in item.get('loc', ()))}: {item.get('msg', '')}"
            if isinstance(item, dict)
            else str(item)
            for item in detail
        )
    return str(detail)


def _error_for(response: httpx.Response, not_found: type[NotFoundError]) -> ApiError:
    status, detail = response.status_code, _detail(response)
    if status == 404:
        return not_found(status, detail)
    error_type = _BY_STATUS.get(status)
    if error_type is None:
        error_type = ServerError if status >= 500 else ApiError
    return error_type(status, detail)


# --- what the API returns ------------------------------------------------------------------------

PENDING, RUNNING, SUCCEEDED, FAILED = "pending", "running", "succeeded", "failed"


def _when(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


@dataclass(frozen=True)
class TaskDefinition:
    """One kind of task of a service, with its contract (JSON Schemas, when it declared them)."""

    name: str
    description: str = ""
    input_schema: dict | None = None
    params_schema: dict | None = None
    output_schema: dict | None = None


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    description: str = ""
    type: str = ""
    status: str = ""
    # Only given by `get_service` (and `list_services`: the API lists them with their contract).
    tasks: list[TaskDefinition] = field(default_factory=list)

    @classmethod
    def from_api(cls, body: dict) -> "Service":
        return cls(
            id=body["id"],
            name=body["name"],
            description=body.get("description", ""),
            type=body.get("type", ""),
            status=body.get("status", ""),
            tasks=[
                TaskDefinition(
                    name=task["name"],
                    description=task.get("description", ""),
                    input_schema=task.get("input_schema"),
                    params_schema=task.get("params_schema"),
                    output_schema=task.get("output_schema"),
                )
                for task in body.get("tasks", [])
            ],
        )


@dataclass(frozen=True)
class Task:
    """The state of a task when it was read. Read it again (`get_task`, `wait`) to see it move."""

    id: str
    service_id: str
    service_name: str
    task_name: str
    status: str
    progress: int = 0
    progress_message: str | None = None
    error: str | None = None
    created_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    # Only in the detail of a task (`run_task`, `get_task`), not in `list_tasks`.
    input: dict | None = None
    params: dict | None = None
    output: Any = None

    @property
    def done(self) -> bool:
        return self.status in (SUCCEEDED, FAILED)

    @classmethod
    def from_api(cls, body: dict) -> "Task":
        return cls(
            id=body["id"],
            service_id=body["service_id"],
            service_name=body["service_name"],
            task_name=body["task_name"],
            status=body["status"],
            progress=body.get("progress", 0),
            progress_message=body.get("progress_message"),
            error=body.get("error"),
            created_at=_when(body.get("created_at")),
            started_at=_when(body.get("started_at")),
            finished_at=_when(body.get("finished_at")),
            input=body.get("input"),
            params=body.get("params"),
            output=body.get("output"),
        )


@dataclass(frozen=True)
class LogLine:
    id: int
    level: str
    message: str
    created_at: datetime | None = None

    @classmethod
    def from_api(cls, body: dict) -> "LogLine":
        return cls(body["id"], body["level"], body["message"], _when(body.get("created_at")))


# --- shared by both clients ----------------------------------------------------------------------


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True


def _settings(
    url: str | None, api_key: str | None, timeout: float
) -> tuple[str, dict[str, str], float]:
    url = url or os.environ.get(URL_ENV)
    api_key = api_key or os.environ.get(CLIENT_API_KEY_ENV)
    if not url or not api_key:
        raise ValueError(f"{URL_ENV} and {CLIENT_API_KEY_ENV} (or url and api_key) are required")
    return url.rstrip("/"), {"X-API-Key": api_key}, timeout


def _next_interval(interval: float) -> float:
    return min(interval * POLL_BACKOFF, MAX_POLL_INTERVAL_SECONDS)


def _service_ref(service: "Service | str") -> str:
    return service.id if isinstance(service, Service) else service


def _task_id(task: "Task | str") -> str:
    return task.id if isinstance(task, Task) else task


def _list_params(
    service_id: str | None, task_name: str | None, status: str | None, limit: int, offset: int
) -> dict[str, Any]:
    params = {
        "service_id": service_id,
        "task_name": task_name,
        "status": status,
        "limit": limit,
        "offset": offset,
    }
    return {key: value for key, value in params.items() if value is not None}


def _find_service(services: list[Service], name: str) -> Service:
    matches = [service for service in services if service.name.lower() == name.lower()]
    if len(matches) != 1:
        raise ServiceNotFoundError(404, f"Service '{name}' not found")
    return matches[0]


def _output_of(task: Task) -> Any:
    if task.status == FAILED:
        raise TaskFailedError(task)
    return task.output


class MaboulangerieClient:
    """Synchronous client. Use it as a context manager, or call `close()`."""

    def __init__(
        self,
        url: str | None = None,
        api_key: str | None = None,
        *,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        base, headers, timeout = _settings(url, api_key, timeout)
        self._http = httpx.Client(
            base_url=base, headers=headers, timeout=timeout, transport=transport
        )
        self._service_ids: dict[str, str] = {}

    def __enter__(self) -> "MaboulangerieClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    # -- transport --

    def _send(
        self,
        method: str,
        path: str,
        not_found: type[NotFoundError],
        *,
        params: dict | None = None,
        body: dict | None = None,
        retry: bool = False,
    ) -> Any:
        attempts = READ_ATTEMPTS if retry else 1
        for attempt in range(1, attempts + 1):
            try:
                response = self._http.request(method, path, params=params, json=body)
            except httpx.TransportError as error:
                if attempt == attempts:
                    raise BackendUnreachableError(
                        f"Could not reach the backend: {error}"
                    ) from error
            else:
                if response.is_success:
                    return response.json() if response.content else None
                if response.status_code not in RETRIED_STATUSES or attempt == attempts:
                    raise _error_for(response, not_found)
            time.sleep(RETRY_DELAY_SECONDS * attempt)
        raise AssertionError("unreachable")  # pragma: no cover

    def _get(self, path: str, not_found: type[NotFoundError], **params: Any) -> Any:
        return self._send("GET", path, not_found, params=params or None, retry=True)

    # -- services --

    def list_services(self) -> list[Service]:
        """The services this key may use, with the contract of their tasks."""
        services: list[Service] = []
        while True:
            page = self._get(
                "/api/services/mine", ServiceNotFoundError, limit=PAGE_SIZE, offset=len(services)
            )
            services += [Service.from_api(item) for item in page["items"]]
            if not page["items"] or len(services) >= page["total"]:
                break
        self._service_ids = {service.name.lower(): service.id for service in services}
        return services

    def get_service(self, service: str) -> Service:
        """A service by id or by name (not case sensitive)."""
        if not _is_uuid(service):
            service = self._resolve(service)
        return Service.from_api(self._get(f"/api/services/mine/{service}", ServiceNotFoundError))

    def _resolve(self, name: str) -> str:
        if name.lower() not in self._service_ids:
            self.list_services()
        return _find_service(
            [Service(id, name_) for name_, id in self._service_ids.items()], name
        ).id

    # -- tasks --

    def run_task(
        self, service: "Service | str", task: str, input: dict, params: dict | None = None
    ) -> Task:
        """Creates the task and returns at once, without waiting. Never retried."""
        service_id = self._service_id(service)
        body = {"input": input, "params": params or {}}
        return Task.from_api(
            self._send(
                "POST", f"/api/services/{service_id}/tasks/{task}", TaskNotFoundError, body=body
            )
        )

    def _service_id(self, service: "Service | str") -> str:
        reference = _service_ref(service)
        return reference if _is_uuid(reference) else self._resolve(reference)

    def get_task(self, task: "Task | str") -> Task:
        return Task.from_api(self._get(f"/api/tasks/{_task_id(task)}", TaskNotFoundError))

    def get_logs(self, task: "Task | str") -> list[LogLine]:
        """All the lines the worker logged, oldest first."""
        lines: list[LogLine] = []
        while True:
            page = self._get(
                f"/api/tasks/{_task_id(task)}/logs",
                TaskNotFoundError,
                limit=PAGE_SIZE,
                offset=len(lines),
            )
            lines += [LogLine.from_api(item) for item in page["items"]]
            if not page["items"] or len(lines) >= page["total"]:
                return lines

    def list_tasks(
        self,
        *,
        service: "Service | str | None" = None,
        task_name: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Task]:
        """The caller's tasks (those of its group, for a group's key), newest first."""
        service_id = self._service_id(service) if service is not None else None
        page = self._get(
            "/api/tasks",
            TaskNotFoundError,
            **_list_params(service_id, task_name, status, limit, offset),
        )
        return [Task.from_api(item) for item in page["items"]]

    def wait(
        self,
        task: "Task | str",
        timeout: float = DEFAULT_WAIT_TIMEOUT_SECONDS,
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
    ) -> Task:
        """Polls until the task succeeded or failed (a failed task is returned, not raised: see
        `run`). Raises TaskTimeoutError after `timeout` seconds; the task is not cancelled."""
        deadline = time.monotonic() + timeout
        current = self.get_task(task)
        while not current.done:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TaskTimeoutError(current, timeout)
            time.sleep(min(poll_interval, remaining))
            poll_interval = _next_interval(poll_interval)
            current = self.get_task(current)
        return current

    def run(
        self,
        service: "Service | str",
        task: str,
        input: dict,
        params: dict | None = None,
        timeout: float = DEFAULT_WAIT_TIMEOUT_SECONDS,
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
    ) -> Any:
        """`run_task` then `wait`: the output of the task, or TaskFailedError / TaskTimeoutError."""
        created = self.run_task(service, task, input, params)
        return _output_of(self.wait(created, timeout, poll_interval))


class AsyncMaboulangerieClient:
    """Same methods as `MaboulangerieClient`, to `await`. Use it with `async with`."""

    def __init__(
        self,
        url: str | None = None,
        api_key: str | None = None,
        *,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        base, headers, timeout = _settings(url, api_key, timeout)
        self._http = httpx.AsyncClient(
            base_url=base, headers=headers, timeout=timeout, transport=transport
        )
        self._service_ids: dict[str, str] = {}

    async def __aenter__(self) -> "AsyncMaboulangerieClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()

    async def close(self) -> None:
        await self._http.aclose()

    async def _send(
        self,
        method: str,
        path: str,
        not_found: type[NotFoundError],
        *,
        params: dict | None = None,
        body: dict | None = None,
        retry: bool = False,
    ) -> Any:
        attempts = READ_ATTEMPTS if retry else 1
        for attempt in range(1, attempts + 1):
            try:
                response = await self._http.request(method, path, params=params, json=body)
            except httpx.TransportError as error:
                if attempt == attempts:
                    raise BackendUnreachableError(
                        f"Could not reach the backend: {error}"
                    ) from error
            else:
                if response.is_success:
                    return response.json() if response.content else None
                if response.status_code not in RETRIED_STATUSES or attempt == attempts:
                    raise _error_for(response, not_found)
            await asyncio.sleep(RETRY_DELAY_SECONDS * attempt)
        raise AssertionError("unreachable")  # pragma: no cover

    async def _get(self, path: str, not_found: type[NotFoundError], **params: Any) -> Any:
        return await self._send("GET", path, not_found, params=params or None, retry=True)

    async def list_services(self) -> list[Service]:
        services: list[Service] = []
        while True:
            page = await self._get(
                "/api/services/mine", ServiceNotFoundError, limit=PAGE_SIZE, offset=len(services)
            )
            services += [Service.from_api(item) for item in page["items"]]
            if not page["items"] or len(services) >= page["total"]:
                break
        self._service_ids = {service.name.lower(): service.id for service in services}
        return services

    async def get_service(self, service: str) -> Service:
        if not _is_uuid(service):
            service = await self._resolve(service)
        return Service.from_api(
            await self._get(f"/api/services/mine/{service}", ServiceNotFoundError)
        )

    async def _resolve(self, name: str) -> str:
        if name.lower() not in self._service_ids:
            await self.list_services()
        return _find_service(
            [Service(id, name_) for name_, id in self._service_ids.items()], name
        ).id

    async def _service_id(self, service: "Service | str") -> str:
        reference = _service_ref(service)
        return reference if _is_uuid(reference) else await self._resolve(reference)

    async def run_task(
        self, service: "Service | str", task: str, input: dict, params: dict | None = None
    ) -> Task:
        service_id = await self._service_id(service)
        body = {"input": input, "params": params or {}}
        return Task.from_api(
            await self._send(
                "POST", f"/api/services/{service_id}/tasks/{task}", TaskNotFoundError, body=body
            )
        )

    async def get_task(self, task: "Task | str") -> Task:
        return Task.from_api(await self._get(f"/api/tasks/{_task_id(task)}", TaskNotFoundError))

    async def get_logs(self, task: "Task | str") -> list[LogLine]:
        lines: list[LogLine] = []
        while True:
            page = await self._get(
                f"/api/tasks/{_task_id(task)}/logs",
                TaskNotFoundError,
                limit=PAGE_SIZE,
                offset=len(lines),
            )
            lines += [LogLine.from_api(item) for item in page["items"]]
            if not page["items"] or len(lines) >= page["total"]:
                return lines

    async def list_tasks(
        self,
        *,
        service: "Service | str | None" = None,
        task_name: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Task]:
        service_id = await self._service_id(service) if service is not None else None
        page = await self._get(
            "/api/tasks",
            TaskNotFoundError,
            **_list_params(service_id, task_name, status, limit, offset),
        )
        return [Task.from_api(item) for item in page["items"]]

    async def wait(
        self,
        task: "Task | str",
        timeout: float = DEFAULT_WAIT_TIMEOUT_SECONDS,
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
    ) -> Task:
        deadline = time.monotonic() + timeout
        current = await self.get_task(task)
        while not current.done:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TaskTimeoutError(current, timeout)
            await asyncio.sleep(min(poll_interval, remaining))
            poll_interval = _next_interval(poll_interval)
            current = await self.get_task(current)
        return current

    async def run(
        self,
        service: "Service | str",
        task: str,
        input: dict,
        params: dict | None = None,
        timeout: float = DEFAULT_WAIT_TIMEOUT_SECONDS,
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
    ) -> Any:
        created = await self.run_task(service, task, input, params)
        return _output_of(await self.wait(created, timeout, poll_interval))
