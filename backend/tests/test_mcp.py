import json
import uuid

import httpx
import pytest

from app.core.security.factory import get_current_user
from app.core.task_dispatch import get_task_dispatcher
from app.main import app
from app.mcp import internal
from app.mcp.server import create_mcp_app
from tests.helpers import sign_in_as
from tests.test_tasks import ADMIN, FakeDispatcher, _email, _member_of_a_group_with, _service

pytestmark = pytest.mark.anyio

HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
TOOLS = {
    "list_services",
    "search_services",
    "get_service",
    "run_task",
    "get_task",
    "list_tasks",
    "get_task_logs",
}


@pytest.fixture
def dispatcher():
    fake = FakeDispatcher()
    app.dependency_overrides[get_task_dispatcher] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_task_dispatcher, None)


@pytest.fixture
async def mcp(client: httpx.AsyncClient):
    """The application of the MCP server, with its lifespan (the test client does not run it)."""
    # The session manager of the SDK runs once per instance: a fresh server for each test.
    fresh = create_mcp_app()
    mount = next(route for route in app.routes if getattr(route, "path", None) == "/mcp")
    original, mount.app = mount.app, fresh
    try:
        async with fresh.router.lifespan_context(fresh):
            yield client
    finally:
        mount.app = original


async def _api_key(client: httpx.AsyncClient, email: str, **body) -> dict:
    """A personal API key of `email`; afterwards nobody is signed in: only the key identifies."""
    sign_in_as(email, is_admin=False)
    created = (await client.post("/api/me/api-keys", json={"label": "mcp", **body})).json()
    app.dependency_overrides.pop(get_current_user, None)
    return created


async def _rpc(client: httpx.AsyncClient, key: str | None, method: str, params=None, **headers):
    sent = {**HEADERS, **({"Authorization": f"Bearer {key}"} if key else {}), **headers}
    return await client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        headers=sent,
    )


async def _tool(client: httpx.AsyncClient, key: str, name: str, **arguments) -> dict:
    response = await _rpc(client, key, "tools/call", {"name": name, "arguments": arguments})
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert not result.get("isError"), result
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


async def _setup(client: httpx.AsyncClient) -> tuple[dict, str]:
    """A service and the API key of a member of a group that may use it."""
    service = await _service(client)
    baker = await _member_of_a_group_with(client, service)
    return service, (await _api_key(client, baker))["key"]


# --- who may call it ---------------------------------------------------------------------------


async def test_the_server_needs_an_api_key(mcp: httpx.AsyncClient) -> None:
    for key in (None, "mbk_a-worker-key", "a-keycloak-token", "mbc_unknown"):
        response = await _rpc(mcp, key, "tools/list")
        assert response.status_code == 401, key
        assert response.headers["www-authenticate"].startswith("Bearer")


async def test_a_session_cookie_does_not_open_the_server(mcp: httpx.AsyncClient) -> None:
    response = await _rpc(mcp, None, "tools/list", Cookie="maboulangerie_session=abc")

    assert response.status_code == 401


async def test_the_key_is_read_from_x_api_key_too(mcp: httpx.AsyncClient) -> None:
    _, key = await _setup(mcp)

    response = await _rpc(mcp, None, "tools/list", **{"X-API-Key": key})

    assert response.status_code == 200
    assert {tool["name"] for tool in response.json()["result"]["tools"]} == TOOLS


async def test_a_revoked_key_is_refused(mcp: httpx.AsyncClient) -> None:
    email = _email("baker")
    created = await _api_key(mcp, email)
    assert (await _rpc(mcp, created["key"], "tools/list")).status_code == 200

    sign_in_as(email, is_admin=False)
    await mcp.delete(f"/api/me/api-keys/{created['id']}")
    app.dependency_overrides.pop(get_current_user, None)

    assert (await _rpc(mcp, created["key"], "tools/list")).status_code == 401


async def test_each_call_is_made_as_the_holder_of_its_own_key(mcp: httpx.AsyncClient) -> None:
    service = await _service(mcp)
    baker = await _member_of_a_group_with(mcp, service)
    member = (await _api_key(mcp, baker))["key"]
    outsider = (await _api_key(mcp, _email("outsider")))["key"]

    mine = await _tool(mcp, member, "list_services")
    theirs = await _tool(mcp, outsider, "list_services")
    again = await _tool(mcp, member, "list_services")

    assert [s["id"] for s in mine["services"]] == [service["id"]]
    assert theirs["services"] == []
    assert again == mine


async def test_the_tools_are_declared_with_their_description(mcp: httpx.AsyncClient) -> None:
    _, key = await _setup(mcp)

    tools = (await _rpc(mcp, key, "tools/list")).json()["result"]["tools"]

    assert {tool["name"] for tool in tools} == TOOLS
    assert all(tool["description"] for tool in tools)
    run = next(tool for tool in tools if tool["name"] == "run_task")
    assert set(run["inputSchema"]["required"]) == {"service", "task", "input"}


# --- finding the services ----------------------------------------------------------------------


async def test_the_services_are_listed_page_by_page(mcp: httpx.AsyncClient) -> None:
    services = [await _service(mcp) for _ in range(3)]
    baker = _email("baker")
    for service in services:
        await _member_of_a_group_with(mcp, service)  # a group each, for other members
    sign_in_as(ADMIN, is_admin=True)
    group = (await mcp.post("/api/groups", json={"name": f"G {uuid.uuid4()}"})).json()
    await mcp.post(f"/api/groups/{group['id']}/members", json={"email": baker, "role": "member"})
    for service in services:
        await mcp.put(f"/api/groups/{group['id']}/services/{service['id']}")
    key = (await _api_key(mcp, baker))["key"]

    first = await _tool(mcp, key, "list_services", limit=2)
    second = await _tool(mcp, key, "list_services", limit=2, offset=2)

    assert (first["total"], len(first["services"]), first["has_more"]) == (3, 2, True)
    assert (len(second["services"]), second["has_more"]) == (1, False)
    names = [s["name"] for s in first["services"] + second["services"]]
    assert names == sorted(names) and len(set(names)) == 3
    one = first["services"][0]
    assert {t["name"] for t in one["tasks"]} == {"read", "classify"}
    assert "input_schema" not in one["tasks"][0]  # the contracts are for get_service


async def test_a_page_asked_too_large_is_kept_to_what_the_api_accepts(
    mcp: httpx.AsyncClient,
) -> None:
    _, key = await _setup(mcp)

    page = await _tool(mcp, key, "list_services", limit=100000, offset=-5)

    assert (page["limit"], page["offset"]) == (100, 0)


async def test_services_are_searched_by_what_they_do(mcp: httpx.AsyncClient) -> None:
    service = await _service(mcp)
    sign_in_as(ADMIN, is_admin=True)
    await mcp.patch(f"/api/admin/services/{service['id']}", json={"description": "Anonymises"})
    baker = await _member_of_a_group_with(mcp, service)
    key = (await _api_key(mcp, baker))["key"]

    by_description = await _tool(mcp, key, "search_services", query="ANONYMISES")
    by_task = await _tool(mcp, key, "search_services", query="classif")
    nothing = await _tool(mcp, key, "search_services", query="something else")
    empty = await _tool(mcp, key, "search_services", query="  ")

    assert [s["id"] for s in by_description["services"]] == [service["id"]]
    assert [s["id"] for s in by_task["services"]] == [service["id"]]
    assert nothing["services"] == [] and nothing["total"] == 0
    assert empty["status_code"] == 422


async def test_a_service_comes_with_the_contract_of_its_tasks(mcp: httpx.AsyncClient) -> None:
    service, key = await _setup(mcp)

    by_id = await _tool(mcp, key, "get_service", service=service["id"])
    by_name = await _tool(mcp, key, "get_service", service=service["name"].upper())

    assert by_id == by_name
    read = next(task for task in by_id["tasks"] if task["name"] == "read")
    assert read["input_schema"]["required"] == ["s3_key"]
    assert read["params_schema"] is not None and read["output_schema"] is not None


async def test_an_unknown_service_or_one_that_is_not_yours_is_not_found(
    mcp: httpx.AsyncClient,
) -> None:
    service = await _service(mcp)
    outsider = (await _api_key(mcp, _email("outsider")))["key"]

    unknown = await _tool(mcp, outsider, "get_service", service="no-such-service")
    not_mine = await _tool(mcp, outsider, "get_service", service=service["id"])
    by_name = await _tool(mcp, outsider, "get_service", service=service["name"])

    assert unknown["status_code"] == 404 and "search_services" in unknown["error"]
    assert not_mine["status_code"] == 404
    assert by_name["status_code"] == 404


# --- running a task ----------------------------------------------------------------------------


async def test_a_task_is_run_and_handed_to_the_queue(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service, key = await _setup(mcp)

    task = await _tool(
        mcp, key, "run_task", service=service["name"], task="read",
        input={"s3_key": "scans/a.pdf"}, params={"threshold": 0.5},
    )  # fmt: skip

    assert (task["status"], task["finished"], task["task"]) == ("pending", False, "read")
    assert task["service"] == service["name"]
    assert dispatcher.sent == [(task["id"], service["queue"])]
    again = await _tool(mcp, key, "get_task", task_id=task["id"])
    assert again["id"] == task["id"] and again["status"] == "pending"


async def test_a_task_is_checked_against_the_contract_of_the_service(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service, key = await _setup(mcp)

    bad_input = await _tool(mcp, key, "run_task", service=service["id"], task="read", input={})
    bad_params = await _tool(
        mcp, key, "run_task", service=service["id"], task="read",
        input={"s3_key": "a"}, params={"threshold": 9},
    )  # fmt: skip
    unknown = await _tool(
        mcp, key, "run_task", service=service["id"], task="nope", input={"s3_key": "a"}
    )

    assert (bad_input["status_code"], bad_params["status_code"], unknown["status_code"]) == (
        422, 422, 404,
    )  # fmt: skip
    assert "s3_key" in bad_input["error"] and "params" in bad_params["error"]
    assert dispatcher.sent == []


async def test_a_task_of_a_service_that_is_not_yours_is_not_run(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(mcp)
    outsider = (await _api_key(mcp, _email("outsider")))["key"]

    refused = await _tool(
        mcp, outsider, "run_task", service=service["id"], task="read", input={"s3_key": "a"}
    )

    assert refused["status_code"] == 404 and dispatcher.sent == []


async def test_a_broker_that_is_down_is_told_not_hidden(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service, key = await _setup(mcp)
    dispatcher.broken = True

    refused = await _tool(
        mcp, key, "run_task", service=service["id"], task="read", input={"s3_key": "a"}
    )

    assert refused["status_code"] == 503


async def _worker_does(client: httpx.AsyncClient, service: dict, task_id: str) -> None:
    """What a worker does: takes the task, says something, finishes it."""
    base, headers = f"/api/registry/tasks/{task_id}", service["headers"]
    await client.post(f"{base}/start", headers=headers)
    await client.post(
        f"{base}/logs",
        json={"entries": [{"level": "info", "message": "reading"}]},
        headers=headers,
    )
    await client.post(f"{base}/complete", json={"output": {"pages": [1, 2]}}, headers=headers)


async def test_the_output_is_there_once_the_task_succeeded(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service, key = await _setup(mcp)
    task = await _tool(
        mcp, key, "run_task", service=service["id"], task="read", input={"s3_key": "a"}
    )
    await _worker_does(mcp, service, task["id"])

    done = await _tool(mcp, key, "get_task", task_id=task["id"])
    logs = await _tool(mcp, key, "get_task_logs", task_id=task["id"])

    assert (done["status"], done["finished"], done["output"]) == (
        "succeeded", True, {"pages": [1, 2]},
    )  # fmt: skip
    assert [log["message"] for log in logs["logs"]] == ["reading"]
    assert logs["has_more"] is False


async def test_run_task_waits_for_the_result_when_asked(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, key = await _setup(mcp)
    monkeypatch.setattr("app.mcp.server.POLL_SECONDS", 0)
    real = internal.request
    polls: list[str] = []

    async def worker_finishes_on_the_first_poll(method, path, **kwargs):
        if method == "GET" and path.startswith("/api/tasks/") and not polls:
            polls.append(path)
            await _worker_does(mcp, service, path.rsplit("/", 1)[1])
        return await real(method, path, **kwargs)

    monkeypatch.setattr(internal, "request", worker_finishes_on_the_first_poll)

    task = await _tool(
        mcp, key, "run_task", service=service["id"], task="read",
        input={"s3_key": "a"}, wait_seconds=5,
    )  # fmt: skip

    assert (task["status"], task["finished"], task["output"]) == (
        "succeeded", True, {"pages": [1, 2]},
    )  # fmt: skip


async def test_run_task_gives_back_the_id_when_the_task_is_not_done_in_time(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, key = await _setup(mcp)
    monkeypatch.setattr("app.mcp.server.POLL_SECONDS", 0.01)

    task = await _tool(
        mcp, key, "run_task", service=service["id"], task="read",
        input={"s3_key": "a"}, wait_seconds=1,
    )  # fmt: skip

    assert (task["status"], task["finished"]) == ("pending", False) and task["id"]


async def test_the_longest_wait_is_set_by_the_configuration(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, key = await _setup(mcp)
    monkeypatch.setenv("MCP_MAX_WAIT_SECONDS", "0")
    monkeypatch.setattr("app.mcp.server.POLL_SECONDS", 5)

    # Asked to wait an hour, the cap of 0 seconds answers at once (a 5 s poll would hang the test).
    task = await _tool(
        mcp, key, "run_task", service=service["id"], task="read",
        input={"s3_key": "a"}, wait_seconds=3600,
    )  # fmt: skip

    assert task["status"] == "pending"


# --- following the tasks -----------------------------------------------------------------------


async def test_my_tasks_are_listed_page_by_page_and_are_only_mine(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service, key = await _setup(mcp)
    for number in range(3):
        await _tool(
            mcp, key, "run_task", service=service["id"], task="read", input={"s3_key": f"{number}"}
        )
    other = (await _api_key(mcp, _email("outsider")))["key"]

    page = await _tool(mcp, key, "list_tasks", limit=2)
    rest = await _tool(mcp, key, "list_tasks", limit=2, offset=2)
    named = await _tool(mcp, key, "list_tasks", service=service["name"], status="pending")
    none = await _tool(mcp, key, "list_tasks", status="succeeded")
    theirs = await _tool(mcp, other, "list_tasks")

    assert (page["total"], len(page["tasks"]), page["has_more"]) == (3, 2, True)
    assert (len(rest["tasks"]), rest["has_more"]) == (1, False)
    assert named["total"] == 3 and none["total"] == 0 and theirs["total"] == 0
    assert "output" not in page["tasks"][0]  # a list does not carry data


async def test_a_task_of_someone_else_is_not_found(
    mcp: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service, key = await _setup(mcp)
    task = await _tool(
        mcp, key, "run_task", service=service["id"], task="read", input={"s3_key": "a"}
    )
    other = (await _api_key(mcp, _email("outsider")))["key"]

    status = await _tool(mcp, other, "get_task", task_id=task["id"])
    logs = await _tool(mcp, other, "get_task_logs", task_id=task["id"])
    bad_id = await _tool(mcp, key, "get_task", task_id="not-a-uuid")

    assert status["status_code"] == 404 and logs["status_code"] == 404
    assert bad_id["status_code"] == 422


# --- limits, and the URL -----------------------------------------------------------------------


async def test_the_rate_limit_of_the_group_applies_through_the_server(
    mcp: httpx.AsyncClient,
) -> None:
    service = await _service(mcp)
    sign_in_as(ADMIN, is_admin=True)
    group = (await mcp.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await mcp.put(f"/api/groups/{group['id']}/services/{service['id']}")
    await mcp.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 3})
    key = (await mcp.post(f"/api/groups/{group['id']}/api-keys", json={})).json()["key"]
    app.dependency_overrides.pop(get_current_user, None)

    answers = [await _tool(mcp, key, "list_tasks") for _ in range(6)]

    assert "tasks" in answers[0]
    # The tool tells what the API answered: too many requests, not an empty list.
    assert answers[-1]["status_code"] == 429


async def test_the_url_works_with_or_without_the_final_slash(mcp: httpx.AsyncClient) -> None:
    response = await mcp.post("/mcp", json={}, headers={"X-API-Key": "mbc_unknown"})

    # Not a redirect: straight to the check of the key.
    assert response.status_code == 401
