"""Shared helpers: an app with its own data folder, sample data, audit reading, a real server."""

import json
import socket
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import ConnectionIn
from app.scorer import Model

ROOT = Path(__file__).resolve().parent.parent
Json = dict[str, Any]

BRIEF_CONNECTION: Json = {
    "source_ip": "192.168.1.10",
    "destination_ip": "10.0.0.5",
    "destination_port": 443,
    "protocol": "TCP",
    "timestamp": "2025-04-30T12:34:56Z",
}
BRIEF_CONDITIONS: list[Json] = [
    {"field": "destination_port", "operator": "==", "value": "443"},
    {"field": "source_ip", "operator": "==", "value": "192.168.1.10"},
]
MATCH_ALL: Json = {"field": "destination_port", "operator": "!=", "value": "1"}


def pytest_configure(config: pytest.Config) -> None:
    for line in (
        "policies: create, list, read and delete policies",
        "connections: submit a connection and read its record",
        "engine: which policy matches and what is decided",
        "hostile: body limits, slow clients and hostile JSON",
        "config: settings from config.yaml",
        "audit: auditing.json and log lines",
        "persistence: restart, clean stop and policies.json at startup",
        "scoring: anomaly scores, the call limit and score reuse",
        "delivery: README and examples",
    ):
        config.addinivalue_line("markers", line)


def fixed_score(value: float) -> Model:
    async def model(_: ConnectionIn) -> float:
        return value

    return model


LOW_SCORE = fixed_score(0.1)


@contextmanager
def running_app(
    data_dir: Path,
    config_dir: Path | None = None,
    model: Model = LOW_SCORE,
    settings: Settings | None = None,
) -> Iterator[TestClient]:
    """The app from startup to clean shutdown. With config_dir, it reads config.yaml from there."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATA_DIR", str(data_dir))
        if config_dir is not None:
            patch.chdir(config_dir)
        app = create_app(None if config_dir is not None else settings or Settings(), model)
        with TestClient(app, raise_server_exceptions=False) as client:
            yield client


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def client(data_dir: Path) -> Iterator[TestClient]:
    with running_app(data_dir) as running:
        yield running


def create_policy(
    client: TestClient, action: str, *conditions: Json, name: str | None = None
) -> Json:
    policy = {"name": name, "conditions": list(conditions), "action": action}
    response = client.post("/policies", json=policy)
    assert response.status_code == 201, response.text
    body: Json = response.json()
    return body


def list_policies(client: TestClient) -> list[Json]:
    response = client.get("/policies")
    assert response.status_code == 200
    body: list[Json] = response.json()
    return body


def post_connection(client: TestClient, **changes: Any) -> Json:
    response = client.post("/connections", json={**BRIEF_CONNECTION, **changes})
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def wait_until(condition: Callable[[], bool], what: str, seconds: float = 2.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"not within {seconds} s: {what}"
        time.sleep(0.02)


def audit_lines(data_dir: Path, name: str = "auditing.json") -> list[Json]:
    """Every complete line of the audit file; fails when one is not a JSON object."""
    path = data_dir / name
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    lines = [json.loads(line) for line in text.split("\n")[:-1]]
    assert all(isinstance(line, dict) for line in lines)
    return lines


def wait_for_audit(data_dir: Path, count: int, name: str = "auditing.json") -> list[Json]:
    wait_until(lambda: len(audit_lines(data_dir, name)) >= count, f"{count} audit lines")
    return audit_lines(data_dir, name)


def decided_ids(data_dir: Path, last: str) -> list[str]:
    """Ids of the decided connections, in order, once the last one is in the audit file."""

    def ids() -> list[str]:
        return [x["connection_id"] for x in audit_lines(data_dir) if x["decision"] != "rejected"]

    wait_until(lambda: last in ids(), "the audit line of the last connection")
    return ids()


def assert_only_next_connection_is_audited(client: TestClient, data_dir: Path, before: int) -> None:
    """No rejected request got a decision. The audit file is in order, so when a new connection's
    line arrives, any decision that an earlier request had left would be there too."""
    marker = post_connection(client)
    assert decided_ids(data_dir, marker["connection_id"])[before:] == [marker["connection_id"]]


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


class LiveServer:
    def __init__(self, port: int, data_dir: Path) -> None:
        self.port = port
        self.data_dir = data_dir
        self.url = f"http://127.0.0.1:{port}"


@pytest.fixture(scope="session")
def live_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[LiveServer]:
    """One uvicorn server with real sockets, shared by the tests that need it."""
    live = LiveServer(free_port(), tmp_path_factory.mktemp("live") / "data")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATA_DIR", str(live.data_dir))
        config = uvicorn.Config(create_app(Settings(), LOW_SCORE), port=live.port, log_config=None)
        server = uvicorn.Server(config)

        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            wait_until(lambda: server.started, "the server starts", seconds=10)
            yield live
        finally:
            server.should_exit = True
            thread.join(timeout=10)
