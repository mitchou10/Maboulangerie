import uuid

import httpx
import pytest

from tests.helpers import sign_in_as
from tests.test_tasks import ADMIN, _email, _member_of_a_group_with, _service

pytestmark = pytest.mark.anyio


async def _described(client: httpx.AsyncClient, description: str) -> dict:
    """A registered service (tasks `read` and `classify`) that an admin described."""
    service = await _service(client)
    sign_in_as(ADMIN, is_admin=True)
    await client.patch(f"/api/admin/services/{service['id']}", json={"description": description})
    return service


async def test_my_services_can_be_searched_by_name_description_or_task(
    client: httpx.AsyncClient,
) -> None:
    service = await _described(client, "Reads the tables of scanned invoices")
    baker = await _member_of_a_group_with(client, service)
    sign_in_as(baker, is_admin=False)

    by_name = await client.get("/api/services/mine", params={"q": service["name"][:12].upper()})
    by_description = await client.get("/api/services/mine", params={"q": "scanned INVOICES"})
    by_task = await client.get("/api/services/mine", params={"q": "classify"})
    nothing = await client.get("/api/services/mine", params={"q": "no such thing"})

    assert [s["id"] for s in by_name.json()["items"]] == [service["id"]]
    assert [s["id"] for s in by_description.json()["items"]] == [service["id"]]
    assert [s["id"] for s in by_task.json()["items"]] == [service["id"]]
    assert nothing.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}


async def test_a_search_never_shows_what_the_caller_may_not_use(client: httpx.AsyncClient) -> None:
    await _described(client, "Secret anonymisation")
    sign_in_as(_email("outsider"), is_admin=False)

    found = await client.get("/api/services/mine", params={"q": "anonymisation"})

    assert found.json()["total"] == 0


async def test_the_percent_and_the_underscore_of_a_search_are_literal(
    client: httpx.AsyncClient,
) -> None:
    service = await _described(client, "Takes 100% of the pages")
    baker = await _member_of_a_group_with(client, service)
    sign_in_as(baker, is_admin=False)

    percent = await client.get("/api/services/mine", params={"q": "100%"})
    wildcard = await client.get("/api/services/mine", params={"q": "%"})
    underscore = await client.get("/api/services/mine", params={"q": "_"})

    assert percent.json()["total"] == 1
    # `%` alone matches only a service that has a % in it: not everything.
    assert wildcard.json()["total"] == 1
    assert underscore.json()["total"] == 0


async def test_a_search_is_paginated(client: httpx.AsyncClient) -> None:
    service = await _described(client, "x")
    baker = await _member_of_a_group_with(client, service)
    sign_in_as(baker, is_admin=False)

    first = await client.get("/api/services/mine", params={"q": "read", "limit": 1})

    assert first.json()["total"] == 1 and first.json()["limit"] == 1


async def test_an_empty_search_is_refused(client: httpx.AsyncClient) -> None:
    sign_in_as(_email("baker"), is_admin=False)

    assert (await client.get("/api/services/mine", params={"q": ""})).status_code == 422


async def test_one_service_with_the_contract_of_its_tasks(client: httpx.AsyncClient) -> None:
    service = await _service(client)
    baker = await _member_of_a_group_with(client, service)
    sign_in_as(baker, is_admin=False)

    response = await client.get(f"/api/services/mine/{service['id']}")

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["name"]) == (service["id"], service["name"])
    read = next(task for task in body["tasks"] if task["name"] == "read")
    assert read["input_schema"]["required"] == ["s3_key"]
    assert read["output_schema"] is not None
    assert body["groups"]


async def test_a_service_that_is_not_the_callers_is_not_found(client: httpx.AsyncClient) -> None:
    service = await _service(client)
    sign_in_as(_email("outsider"), is_admin=False)

    unknown = await client.get(f"/api/services/mine/{uuid.uuid4()}")
    not_mine = await client.get(f"/api/services/mine/{service['id']}")

    assert (unknown.status_code, not_mine.status_code) == (404, 404)
    assert unknown.json() == not_mine.json()
