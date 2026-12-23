"""Create, list, read and delete policies."""

import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import (
    BRIEF_CONDITIONS,
    MATCH_ALL,
    Json,
    create_policy,
    list_policies,
)
from fastapi.testclient import TestClient

pytestmark = pytest.mark.policies


def test_example_create_brief_policy(client: TestClient) -> None:
    """FR-1: the brief's policy without an id gets 201 and a new GUID."""
    # Given an empty service
    assert list_policies(client) == []
    # When the brief's policy is posted
    response = client.post("/policies", json={"conditions": BRIEF_CONDITIONS, "action": "block"})
    # Then it comes back with a GUID
    assert response.status_code == 201
    body = response.json()
    assert str(uuid.UUID(body["policy_id"])) == body["policy_id"]
    assert body == {
        "policy_id": body["policy_id"],
        "name": None,
        "conditions": BRIEF_CONDITIONS,
        "action": "block",
    }


def test_example_list_and_get_in_insertion_order(client: TestClient) -> None:
    """FR-2, NFR-5: policies are listed in insertion order and readable one by one."""
    # Given policies A then B
    first = create_policy(client, "block", *BRIEF_CONDITIONS)
    second = create_policy(client, "allow", MATCH_ALL)
    # When they are listed, then both are returned, A first
    assert list_policies(client) == [first, second]
    # And each can be read by its id
    response = client.get(f"/policies/{second['policy_id']}")
    assert (response.status_code, response.json()) == (200, second)


def test_example_delete_policy(client: TestClient) -> None:
    """FR-2: delete gives 204 without a body, and only that policy is gone."""
    # Given two policies
    kept = create_policy(client, "block", *BRIEF_CONDITIONS)
    deleted = create_policy(client, "allow", MATCH_ALL)
    # When one is deleted
    response = client.delete(f"/policies/{deleted['policy_id']}")
    # Then only the other is left
    assert (response.status_code, response.content) == (204, b"")
    assert list_policies(client) == [kept]


@pytest.mark.parametrize("client_id", ["P-002"])
def test_edge_client_policy_id_is_ignored(client: TestClient, client_id: object) -> None:
    """FR-1: a policy_id of any type in the request is replaced by a new GUID."""
    body = {"policy_id": client_id, "conditions": BRIEF_CONDITIONS, "action": "block"}
    response = client.post("/policies", json=body)
    assert response.status_code == 201
    assert uuid.UUID(response.json()["policy_id"])


GOOD: Json = {"conditions": [MATCH_ALL], "action": "allow"}


def with_condition(field: str, operator: str, value: object) -> Json:
    rule = {"field": field, "operator": operator, "value": value}
    return {"conditions": [rule], "action": "allow"}


INVALID_POLICIES: dict[str, object] = {
    "array body": [GOOD],
    "text body": "policy",
    "null body": None,
    "no conditions key": {"action": "allow"},
    "no action": {"conditions": [MATCH_ALL]},
    "empty conditions": {"conditions": [], "action": "allow"},
    "action in another case": {**GOOD, "action": "Block"},
    "action drop": {**GOOD, "action": "drop"},
    "blank name": {**GOOD, "name": "  "},
    "long name": {**GOOD, "name": "x" * 101},
    "number as name": {**GOOD, "name": 1},
    "lone surrogate name": {**GOOD, "name": "\ud800"},
    "extra policy field": {**GOOD, "enabled": False},
    "extra condition field": {**GOOD, "conditions": [{**MATCH_ALL, "note": "x"}]},
    "second condition bad": {
        **GOOD,
        "conditions": [MATCH_ALL, {**MATCH_ALL, "value": "0"}],
    },
    "field timestamp": with_condition("timestamp", "==", "2025-04-30T12:34:56Z"),
    "unknown operator": with_condition("destination_port", ">", "443"),
    "list with ==": with_condition("destination_port", "==", ["443"]),
    "list with !=": with_condition("destination_port", "!=", ["443"]),
    "text with in": with_condition("destination_port", "in", "443"),
    "empty list": with_condition("destination_port", "in", []),
    "one bad value in list": with_condition("destination_port", "in", ["443", "65536"]),
    "lone surrogate value": with_condition("source_ip", "==", "\ud800"),
    **{
        f"port {value!r}": with_condition("destination_port", "==", value)
        for value in (443, "0443", " 443", "+443", "\uff14\uff14\uff13", "0", "65536", "", None)
    },
    **{
        f"ip {value!r}": with_condition("source_ip", "==", value)
        for value in (1, "010.0.0.1", " 10.0.0.1", "example.com", "fe80::1%eth0", "10.0.0.0/8")
    },
    **{
        f"protocol {value!r}": with_condition("protocol", "==", value)
        for value in ("ICMP", " TCP", "")
    },
}


def test_risk_fm7_invalid_policy_is_rejected(client: TestClient) -> None:
    """FM-7, FR-1: every invalid policy gets 422 and none is stored."""
    kept = create_policy(client, "block", MATCH_ALL)
    json_type = {"Content-Type": "application/json"}
    statuses = {
        name: client.post("/policies", content=json.dumps(body), headers=json_type).status_code
        for name, body in INVALID_POLICIES.items()
    }
    assert {name: status for name, status in statuses.items() if status != 422} == {}
    assert list_policies(client) == [kept]


def test_risk_fm13_parallel_changes_lose_nothing(client: TestClient, data_dir: Path) -> None:
    """FM-13, FR-2: 50 creates at once, then 25 deletes and 25 creates at once. Of 10 creates at
    once with one name, one is stored; the name is free again after a delete."""

    def create(_: int) -> Json:
        return create_policy(client, "block", MATCH_ALL)

    def delete(policy: Json) -> int:
        response = client.delete(f"/policies/{policy['policy_id']}")
        return int(response.status_code)

    with ThreadPoolExecutor(50) as pool:
        created = list(pool.map(create, range(50)))
        assert len(list_policies(client)) == 50
        deletes = [pool.submit(delete, policy) for policy in created[:25]]
        creates = [pool.submit(create, i) for i in range(25)]
        assert {job.result() for job in deletes} == {204}
        created += [job.result() for job in creates]

    remaining = list_policies(client)
    assert len(remaining) == 50
    assert {p["policy_id"] for p in remaining} == {p["policy_id"] for p in created[25:]}
    assert json.loads((data_dir / "policies.json").read_bytes()) == remaining

    named = {"name": "Web", "conditions": [MATCH_ALL], "action": "allow"}
    with ThreadPoolExecutor(10) as pool:
        answers = list(pool.map(lambda _: client.post("/policies", json=named), range(10)))
    assert sorted(answer.status_code for answer in answers) == [201] + [409] * 9
    assert len(list_policies(client)) == 51
    assert delete(list_policies(client)[-1]) == 204
    create_policy(client, "allow", MATCH_ALL, name="Web")


def test_risk_fm14_failed_save_changes_nothing(
    client: TestClient, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FM-14, FR-1, FR-2: when policies.json cannot be written, 500 and no change."""
    kept = create_policy(client, "block", MATCH_ALL)
    saved = (data_dir / "policies.json").read_bytes()

    def broken_replace(*_: object, **__: object) -> None:
        raise OSError("disk full")

    with monkeypatch.context() as fault:
        fault.setattr(os, "replace", broken_replace)
        responses = [
            client.post("/policies", json=GOOD),
            client.delete(f"/policies/{kept['policy_id']}"),
        ]
    for response in responses:
        assert response.status_code == 500
        assert response.json() == {"detail": "Policy change could not be saved"}
    assert list_policies(client) == [kept]
    assert (data_dir / "policies.json").read_bytes() == saved
    added = create_policy(client, "allow", MATCH_ALL)
    assert list_policies(client) == [kept, added]


def test_risk_fm15_unknown_policy_id_is_404(client: TestClient) -> None:
    """FM-15, FR-2: unknown, malformed, upper-case and already deleted ids get 404."""
    kept = create_policy(client, "block", MATCH_ALL)
    gone = create_policy(client, "allow", MATCH_ALL)["policy_id"]
    assert client.delete(f"/policies/{gone}").status_code == 204
    unknown = "3f0c7a52-9d1e-4c5b-8a77-0123456789ab"
    for policy_id in (unknown, "abc", "P-002", gone, kept["policy_id"].upper()):
        for method in ("GET", "DELETE"):
            response = client.request(method, f"/policies/{policy_id}")
            assert response.status_code == 404, (method, policy_id)
            assert response.json() == {"detail": "Policy not found"}
    assert list_policies(client) == [kept]
