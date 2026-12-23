"""The Claude scorer, with a fake HTTP answer: no key, no network, no cost."""

import asyncio
import json
import os
from pathlib import Path

import httpx2
import pytest
from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient
from conftest import BRIEF_CONNECTION, Json

from app.claude_model import claude_model
from app.config import ConfigError, Settings
from app.main import create_app
from app.models import ConnectionIn

pytestmark = pytest.mark.scoring


def ask(text: str, stop_reason: str) -> tuple[float, Json]:
    """The score for the brief's connection when Claude answers with this text, and the request."""
    requests: list[Json] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        message = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": text}] if text else [],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        return httpx2.Response(200, json=message)

    async def run() -> float:
        http = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer))
        async with AsyncAnthropic(api_key="fake", http_client=http, max_retries=0) as client:
            model = claude_model(client, "claude-haiku-5-5")
            return await model(ConnectionIn.model_validate(BRIEF_CONNECTION))

    return asyncio.run(run()), requests[0]


def test_example_claude_scores_the_connection() -> None:
    """FR-4: the connection is sent to Claude, and the number in the answer is the score."""
    score, request = ask('{"anomaly_score": 0.92}', "end_turn")
    assert score == 0.92
    assert request["model"] == "claude-haiku-5-5"
    expected = {key: value for key, value in BRIEF_CONNECTION.items() if key != "timestamp"}
    assert json.loads(request["messages"][0]["content"]) == expected


def test_risk_answer_without_a_score_is_an_error() -> None:
    """FR-4: a refusal is not a score. The scorer turns the error into unscored_action."""
    with pytest.raises(ValueError, match="refusal"):
        ask("", "refusal")


def test_risk_claude_without_a_key_does_not_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FR-13: a missing key stops the start, instead of blocking every connection later."""
    for name in [name for name in os.environ if name.startswith("ANTHROPIC_")]:
        monkeypatch.delenv(name)
    for name in ("APPDATA", "HOME", "USERPROFILE"):  # no saved sign-in either
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    app = create_app(Settings(use_ai_score=True))

    async def start() -> None:
        async with app.router.lifespan_context(app):
            pass

    with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
        asyncio.run(start())
