"""Submit connections, read them back, and reject bad or hostile requests."""

import json
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import httpx
import pytest
from conftest import (
    BRIEF_CONDITIONS,
    BRIEF_CONNECTION,
    MATCH_ALL,
    Json,
    LiveServer,
    assert_only_next_connection_is_audited,
    audit_lines,
    create_policy,
    decided_ids,
    list_policies,
    post_connection,
    wait_for_audit,
)
from fastapi.testclient import TestClient

BODY_LIMIT = 65_536
JSON_TYPE = {"Content-Type": "application/json"}


@pytest.mark.connections
def test_example_brief_connection_is_blocked_and_readable(client: TestClient) -> None:
    """FR-3, FR-8, FR-4: decision for the brief's example; the score is null in v1."""
    # Given the brief's policy
    policy = create_policy(client, "block", *BRIEF_CONDITIONS, name=" Block web ")
    # When the brief's connection is posted
    result = post_connection(client)
    # Then it is blocked by that policy
    assert str(uuid.UUID(result["connection_id"])) == result["connection_id"]
    assert result == {
        "connection_id": result["connection_id"],
        "decision": "block",
        "anomaly_score": 0.1,
        "matched_policy": policy["policy_id"],
        "matched_policy_name": "Block web",
    }
    # And the next request can read the same decision with the request fields
    record = client.get(f"/connections/{result['connection_id']}")
    assert (record.status_code, record.json()) == (200, {**BRIEF_CONNECTION, **result})


@pytest.mark.connections
def test_example_healthz(client: TestClient) -> None:
    """NFR-7: the health path answers."""
    # Given a running service, when /healthz is read, then it is ok
    response = client.get("/healthz")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


@pytest.mark.connections
def test_risk_fm15_unknown_connection_id_is_404(client: TestClient) -> None:
    """FM-15, FR-8: unknown and malformed ids get 404, never 422 or 500."""
    known = post_connection(client)["connection_id"]
    for connection_id in (str(uuid.UUID(int=1)), "abc", "P-002", known.upper()):
        response = client.get(f"/connections/{connection_id}")
        assert response.status_code == 404, connection_id
        assert response.json() == {"detail": "Connection not found"}


INVALID_FIELDS: list[tuple[str, object]] = [
    *(
        ("destination_port", value)
        for value in ("443", 443.5, 443.0, True, None, -1, 0, 65536, float("inf"))
    ),
    *(
        ("source_ip", value)
        for value in (
            3232235786,
            None,
            "",
            "010.0.0.1",
            " 10.0.0.1",
            "10.0.0.1 ",
            "example.com",
            "fe80::1%eth0",
            "10.0.0.0/8",
            "\ud800",
        )
    ),
    ("destination_ip", "10.0.0.256"),
    *(("protocol", value) for value in ("ICMP", " TCP", "", None, 6)),
    *(
        ("timestamp", value)
        for value in (
            "2025-04-30T12:34:56",
            "2025-04-30",
            1714480496,
            "1714",
            "2025-02-30T12:34:56Z",
            "yesterday",
            None,
        )
    ),
]


@pytest.mark.connections
def test_risk_fm7_invalid_connection_is_rejected(client: TestClient, data_dir: Path) -> None:
    """FM-7, FR-3: every invalid or missing field gets 422 and nothing is stored."""
    bodies = {f"{f}={v!r}": {**BRIEF_CONNECTION, f: v} for f, v in INVALID_FIELDS}
    for field in BRIEF_CONNECTION:
        bodies[f"no {field}"] = {k: v for k, v in BRIEF_CONNECTION.items() if k != field}
    statuses = {
        name: client.post("/connections", content=json.dumps(b), headers=JSON_TYPE).status_code
        for name, b in bodies.items()
    }
    assert {name: status for name, status in statuses.items() if status != 422} == {}
    assert_only_next_connection_is_audited(client, data_dir, before=0)


@pytest.mark.hostile
def test_risk_fm4_body_over_limit_is_413(live_server: LiveServer) -> None:
    """FM-4, NFR-6: 65,537 bytes get 413 with Content-Length and chunked; nothing is stored."""
    body = json.dumps(BRIEF_CONNECTION).encode().ljust(BODY_LIMIT + 1)

    def chunks() -> Iterator[bytes]:
        for start in range(0, len(body), 16_384):
            yield body[start : start + 16_384]

    before = len(audit_lines(live_server.data_dir))
    with httpx.Client(base_url=live_server.url, headers=JSON_TYPE) as http:
        for path in ("/connections", "/policies"):
            for content in (body, chunks()):
                response = http.post(path, content=content)
                assert response.status_code == 413, path
                assert response.json() == {"detail": "Request body is larger than 65536 bytes"}
        assert http.get("/policies").json() == []
        accepted = http.post("/connections", json=BRIEF_CONNECTION)
        assert accepted.status_code == 200
    accepted_id = accepted.json()["connection_id"]
    decided_ids(live_server.data_dir, accepted_id)
    *rejected, decided = audit_lines(live_server.data_dir)[before:]
    assert [(x["decision"], x["status"]) for x in rejected] == [("rejected", 413)] * 4
    assert decided["connection_id"] == accepted_id


@pytest.mark.hostile
def test_risk_fm6_hostile_json_is_422(client: TestClient, data_dir: Path) -> None:
    """FM-6, NFR-6: hostile JSON gets 422, never 500; nothing is stored, the service goes on."""
    connection = json.dumps(BRIEF_CONNECTION)
    policy = json.dumps({"conditions": [MATCH_ALL], "action": "allow"})
    digits = "9" * 5_000
    hostile: list[tuple[str, str, bytes]] = [
        ("NaN port", "/connections", connection.replace("443", "NaN").encode()),
        ("huge port", "/connections", connection.replace("443", digits).encode()),
        ("NaN action", "/policies", policy.replace('"allow"', "NaN").encode()),
        ("huge action", "/policies", policy.replace('"allow"', digits).encode()),
        ("surrogate key", "/policies", policy.replace("{", '{"\\ud800": 1, ', 1).encode()),
    ]
    for path in ("/connections", "/policies"):
        hostile += [("nesting", path, b"[" * 30_000), ("bytes", path, b"\xff\xfe")]
    statuses = {
        (name, path): client.post(path, content=content, headers=JSON_TYPE).status_code
        for name, path, content in hostile
    }
    assert {case: status for case, status in statuses.items() if status != 422} == {}
    assert list_policies(client) == []
    assert_only_next_connection_is_audited(client, data_dir, before=0)


@pytest.mark.connections
def test_risk_fm12_many_requests_at_once(client: TestClient, data_dir: Path) -> None:
    """FM-12, FR-9, FR-12, NFR-1, NFR-5: 100 posts from 20 clients while policies change."""
    done = Event()

    def change_policies() -> None:
        while not done.is_set():
            policy = create_policy(client, "allow", MATCH_ALL)
            assert client.delete(f"/policies/{policy['policy_id']}").status_code == 204

    def post(_: int) -> Json:
        return post_connection(client)

    with ThreadPoolExecutor(21) as pool:
        changes = pool.submit(change_policies)
        try:
            results = list(pool.map(post, range(100)))
        finally:
            done.set()
        changes.result()

    by_id = {result["connection_id"]: result for result in results}
    assert len(by_id) == 100
    lines = wait_for_audit(data_dir, 100)
    assert len(lines) == 100
    assert {line["connection_id"] for line in lines} == set(by_id)
    for line in lines:
        result = by_id[line["connection_id"]]
        assert line["decision"] == result["decision"]
        assert line["matched_policy"] == result["matched_policy"]
        matched = [p["policy_id"] for p in line["policies"] if p["matched"]]
        assert matched[:1] == ([] if line["matched_policy"] is None else [line["matched_policy"]])
