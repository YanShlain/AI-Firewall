"""auditing.json and the log lines: content, failure and recovery."""

import json
import os
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from threading import Event

import pytest
from conftest import (
    BRIEF_CONNECTION,
    MATCH_ALL,
    Json,
    audit_lines,
    create_policy,
    post_connection,
    running_app,
    wait_for_audit,
    wait_until,
)

from app.config import Settings

pytestmark = pytest.mark.audit


def log_lines(output: StringIO) -> list[Json]:
    """Every complete stdout line; fails when one is not a JSON object."""
    lines = [json.loads(line) for line in output.getvalue().split("\n")[:-1] if line]
    assert all(isinstance(line, dict) for line in lines)
    return lines


def test_example_one_connection_one_record_one_log_line(data_dir: Path) -> None:
    """FR-12, FR-10: the record has the connection, the decision and every policy."""
    output = StringIO()
    with redirect_stdout(output), running_app(data_dir) as client:
        # Given three policies, of which the second and third match
        other = {"field": "protocol", "operator": "==", "value": "UDP"}
        policies = [
            create_policy(client, "block", other, name="No UDP"),
            create_policy(client, "alert", MATCH_ALL, name="Watch all"),
            create_policy(client, "allow", MATCH_ALL),
        ]
        # When one connection is posted
        result = post_connection(client)
        # Then its line is in the file within 2 seconds, with each policy marked
        (line,) = wait_for_audit(data_dir, 1)
    recorded_at = datetime.fromisoformat(line.pop("recorded_at"))
    assert recorded_at.utcoffset() == timedelta(0)
    assert line == {
        **BRIEF_CONNECTION,
        **result,
        "reason": "policy",
        "policies": [
            {"policy_id": p["policy_id"], "name": name, "action": p["action"], "matched": matched}
            for p, name, matched in zip(
                policies, ("No UDP", "Watch all", None), (False, True, True), strict=True
            )
        ],
    }
    assert result["decision"] == "alert"
    # A policy alert is in alerts.json too
    (alert,) = audit_lines(data_dir, "alerts.json")
    assert alert["connection_id"] == result["connection_id"]
    assert alert["matched_policy_name"] == "Watch all"
    # And stdout has one JSON line for it
    (log,) = [entry for entry in log_lines(output) if "decision" in entry]
    assert {"time", "request_id", "duration_ms"} <= set(log)
    assert (log["event"], log["level"], log["status"]) == ("response_ready", "warning", 200)
    assert log["connection_id"] == result["connection_id"]
    assert log["decision"] == "alert"
    assert log["reason"] == "policy"
    assert log["matched_policy"] == result["matched_policy"]
    assert log["matched_policy_name"] == "Watch all"


def test_example_debug_shows_the_request_and_a_failure_is_logged(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FR-10: received, full request, response with the decision; then an unhandled exception."""

    def broken(*_: object) -> None:
        raise RuntimeError("bug")

    output = StringIO()
    debug = Settings(log_level="debug")
    with redirect_stdout(output), running_app(data_dir, settings=debug) as client:
        create_policy(client, "allow", MATCH_ALL)
        client.headers["Authorization"] = "Bearer secret"
        post_connection(client)
        monkeypatch.setattr("app.api.decide", broken)
        assert client.post("/connections", json=BRIEF_CONNECTION).status_code == 500
    lines = [entry for entry in log_lines(output) if entry.get("path") == "/connections"]
    assert [(entry["event"], entry["level"]) for entry in lines] == [
        ("request_received", "info"),
        ("request_dump", "debug"),
        ("response_ready", "info"),
        ("request_received", "info"),
        ("request_dump", "debug"),
        ("unhandled_exception", "error"),
        ("response_ready", "error"),
    ]
    assert json.loads(lines[1]["body"]) == BRIEF_CONNECTION
    assert lines[2]["decision"] == "allow"
    assert len({entry["request_id"] for entry in lines[:3]}) == 1
    assert "RuntimeError: bug" in lines[5]["traceback"]
    assert "secret" not in output.getvalue()


def test_risk_fm10_audit_file_not_writable_at_startup(data_dir: Path) -> None:
    """FM-10, FR-12: with a folder in its place the service starts, but allows nothing."""
    (data_dir / "auditing.json").mkdir(parents=True)
    with running_app(data_dir) as client:
        policy = create_policy(client, "allow", MATCH_ALL)
        result = post_connection(client)
    assert (result["decision"], result["matched_policy"]) == ("block", policy["policy_id"])


def test_risk_fm10_cut_last_line_is_kept_apart(data_dir: Path) -> None:
    """FM-10, FR-12: the cut line of a crash stays, and the next record has its own line."""
    cut = b'{"connection_id": "abc'
    data_dir.mkdir()
    (data_dir / "auditing.json").write_bytes(cut)
    with running_app(data_dir) as client:
        result = post_connection(client)
    first, second, rest = (data_dir / "auditing.json").read_bytes().split(b"\n")
    assert (first, rest) == (cut, b"")
    assert json.loads(second)["connection_id"] == result["connection_id"]


def test_risk_fm11_failed_write_is_not_doubled(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FM-11, FR-12: fsync fails once after three lines were written; each is there once."""
    real_fsync = os.fsync
    first_write_started, let_it_finish, failed = Event(), Event(), Event()

    def fsync(descriptor: int) -> None:
        if not first_write_started.is_set():
            first_write_started.set()
            assert let_it_finish.wait(10)
        elif not failed.is_set():
            failed.set()
            raise OSError("disk full")
        real_fsync(descriptor)

    with running_app(data_dir) as client:
        # The first write is held in fsync, so that the next three wait for one common write.
        monkeypatch.setattr(os, "fsync", fsync)
        try:
            posted = [post_connection(client)["connection_id"]]
            wait_until(first_write_started.is_set, "the first audit write")
            posted += [post_connection(client)["connection_id"] for _ in range(3)]
        finally:
            let_it_finish.set()
        wait_until(failed.is_set, "the failed write")
        wait_until(lambda: len(audit_lines(data_dir)) >= 4, "the second try")
    assert [line["connection_id"] for line in audit_lines(data_dir)] == posted


def test_example_rejected_requests_are_audited(data_dir: Path) -> None:
    """FR-12: an invalid connection, an invalid policy, a body that is not JSON and a policy
    name that is already used each get a line with the reason and what was sent."""
    invalid = {**BRIEF_CONNECTION, "destination_port": 0}
    with running_app(data_dir) as client:
        client.post("/connections", json=invalid)
        client.post("/policies", json={"conditions": [], "action": "allow"})
        client.post("/connections", content=b"\xff" * 3_000)
        create_policy(client, "allow", MATCH_ALL, name="Web")
        client.post(
            "/policies", json={"name": " Web ", "conditions": [MATCH_ALL], "action": "block"}
        )
        client.get("/connections/unknown")  # nothing invalid was submitted: not recorded
    first, second, third, fourth = audit_lines(data_dir)
    assert (first["decision"], first["status"]) == ("rejected", 422)
    assert (first["method"], first["path"]) == ("POST", "/connections")
    assert first["errors"][0]["loc"] == ["body", "destination_port"]
    assert json.loads(first["body"]) == invalid
    assert first["body_truncated"] is False
    assert second["path"] == "/policies"
    assert (len(third["body"]), third["body_truncated"]) == (2_000, True)
    assert (fourth["decision"], fourth["status"]) == ("rejected", 409)
