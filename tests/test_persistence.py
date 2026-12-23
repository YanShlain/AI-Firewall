"""What survives a restart, and what stops a start."""

from pathlib import Path

import pytest
from conftest import (
    BRIEF_CONDITIONS,
    MATCH_ALL,
    audit_lines,
    create_policy,
    list_policies,
    post_connection,
    running_app,
)

pytestmark = pytest.mark.persistence


def test_risk_fm3_policies_survive_a_restart_in_order(data_dir: Path) -> None:
    """FM-3, FR-1, FR-2, NFR-4: create A, B, C, delete B, restart: A then C."""
    with running_app(data_dir) as client:
        first = create_policy(client, "block", *BRIEF_CONDITIONS)
        second = create_policy(client, "alert", MATCH_ALL)
        third = create_policy(client, "allow", MATCH_ALL)
        assert client.delete(f"/policies/{second['policy_id']}").status_code == 204
    with running_app(data_dir) as client:
        assert list_policies(client) == [first, third]


def test_risk_fm16_clean_stop_loses_no_decision(data_dir: Path) -> None:
    """FM-16, NFR-4, FR-12: 20 connections and an immediate stop: all are in the file, which is
    kept after a restart. In v1 the old ids then get 404."""
    with running_app(data_dir) as client:
        posted = [post_connection(client)["connection_id"] for _ in range(20)]
    assert [line["connection_id"] for line in audit_lines(data_dir)] == posted
    with running_app(data_dir) as client:
        assert client.get(f"/connections/{posted[0]}").status_code == 404
        posted.append(post_connection(client)["connection_id"])
    assert [line["connection_id"] for line in audit_lines(data_dir)] == posted
