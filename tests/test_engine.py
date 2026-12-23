"""Which policy matches and what is decided, seen through the API."""

from pathlib import Path

import pytest
from conftest import BRIEF_CONDITIONS, MATCH_ALL, Json, create_policy, post_connection
from fastapi.testclient import TestClient

pytestmark = pytest.mark.engine


def condition(field: str, operator: str, value: str | list[str]) -> Json:
    return {"field": field, "operator": operator, "value": value}


@pytest.mark.parametrize(
    ("actions", "winner"),
    [
        (("allow", "alert"), 1),
        (("alert", "allow", "block"), 2),
        (("block", "alert"), 0),
        (("allow", "alert", "alert"), 1),
    ],
)
def test_example_strictest_matching_policy_decides(
    client: TestClient, actions: tuple[str, ...], winner: int
) -> None:
    """FR-5: block over alert over allow, in any order; the older of two equal policies."""
    policies = [create_policy(client, action, MATCH_ALL) for action in actions]
    result = post_connection(client)
    assert result["decision"] == actions[winner]
    assert result["matched_policy"] == policies[winner]["policy_id"]
    assert result["anomaly_score"] == 0.1


@pytest.mark.parametrize("with_policy", [False, True], ids=["no policies", "no policy matches"])
def test_edge_no_match_is_blocked(client: TestClient, with_policy: bool) -> None:
    """FR-6, FR-3: no match gives block (never drop) and matched_policy null."""
    if with_policy:
        create_policy(client, "allow", condition("destination_port", "==", "80"))
    result = post_connection(client)
    assert result["decision"] == "block"
    assert result["matched_policy"] is None


@pytest.mark.parametrize(
    "changes", [{"destination_port": 80}, {"source_ip": "192.168.1.11"}], ids=["port", "source"]
)
def test_edge_policy_needs_all_conditions(client: TestClient, changes: Json) -> None:
    """FR-5: a policy with only one of its two conditions true does not apply."""
    skipped = create_policy(client, "alert", *BRIEF_CONDITIONS)
    fallback = create_policy(client, "allow", MATCH_ALL)
    assert post_connection(client, **changes)["matched_policy"] == fallback["policy_id"]
    assert post_connection(client)["matched_policy"] == skipped["policy_id"]


OPERATORS: list[tuple[Json, Json, bool]] = [
    (condition("destination_port", "==", "443"), {}, True),
    (condition("destination_port", "==", "443"), {"destination_port": 80}, False),
    (condition("destination_port", "!=", "443"), {"destination_port": 80}, True),
    (condition("destination_port", "!=", "443"), {}, False),
    (condition("destination_port", "in", ["80", "443"]), {}, True),
    (condition("destination_port", "in", ["80", "443"]), {"destination_port": 22}, False),
    (condition("protocol", "==", "TCP"), {"protocol": "tcp"}, True),
    (condition("destination_ip", "==", "10.0.0.5"), {}, True),
]


def test_edge_operators_and_spellings(client: TestClient) -> None:
    """FR-1, FR-5: each operator, comparing values in their standard form."""
    for rule, changes, applies in OPERATORS:
        policy = create_policy(client, "allow", rule)
        result = post_connection(client, **changes)
        assert result["decision"] == ("allow" if applies else "block"), (rule, changes)
        assert result["matched_policy"] == (policy["policy_id"] if applies else None)
        client.delete(f"/policies/{policy['policy_id']}")


@pytest.mark.parametrize(
    ("rules", "changes"),
    [
        (
            [condition("source_ip", "==", "192.168.1.10"), condition("protocol", "==", "TCP")],
            {"source_ip": "::ffff:192.168.1.10", "protocol": "tcp"},
        ),
        ([condition("source_ip", "==", "2001:DB8:0::1")], {"source_ip": "2001:db8::1"}),
    ],
    ids=["mapped IPv4 and lower case", "long IPv6"],
)
def test_risk_fm8_other_spelling_does_not_bypass_block(
    client: TestClient, rules: list[Json], changes: Json
) -> None:
    """FM-8, FR-5: another spelling of a blocked address must not reach the later allow policy."""
    blocking = create_policy(client, "block", *rules)
    create_policy(client, "allow", MATCH_ALL)
    result = post_connection(client, **changes)
    assert (result["decision"], result["matched_policy"]) == ("block", blocking["policy_id"])


def test_perf_evaluation_reads_no_file(client: TestClient, data_dir: Path) -> None:
    """NFR-9: policies are evaluated from memory, so a changed policies.json has no effect.
    No time is measured: design.md leaves the numbers of NFR-1 and NFR-3 to the v2 load script."""
    policy = create_policy(client, "allow", MATCH_ALL)
    (data_dir / "policies.json").write_text("not json", encoding="utf-8")
    result = post_connection(client)
    assert (result["decision"], result["matched_policy"]) == ("allow", policy["policy_id"])
