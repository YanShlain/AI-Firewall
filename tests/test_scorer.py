"""Anomaly scores: how they change a decision, the AI call limit and score reuse. Nothing waits:
time is a fake clock and the AI service is replaced."""

import asyncio
import random
from pathlib import Path

import pytest
from conftest import (
    BRIEF_CONNECTION,
    MATCH_ALL,
    audit_lines,
    create_policy,
    fixed_score,
    post_connection,
    running_app,
)

from app.config import Settings
from app.models import ConnectionIn
from app.scorer import Score, Scorer, random_score

pytestmark = pytest.mark.scoring


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


class CountingModel:
    """Gives a new score on each call: 0.001, 0.002, ..."""

    calls = 0

    async def __call__(self, _: ConnectionIn) -> float:
        self.calls += 1
        score = self.calls / 1000
        await asyncio.sleep(0)
        return score


async def broken_model(_: ConnectionIn) -> float:
    raise ConnectionError("the AI service is down")


def connection(number: int = 0) -> ConnectionIn:
    source = f"10.0.{number // 256}.{number % 256}"
    return ConnectionIn.model_validate({**BRIEF_CONNECTION, "source_ip": source})


@pytest.mark.parametrize(("score", "decision"), [(0.8, "allow"), (0.92, "alert")])
def test_example_only_a_score_above_the_threshold_alerts(
    data_dir: Path, score: float, decision: str
) -> None:
    """FR-7: allow becomes alert above 0.8, not at exactly 0.8."""
    with running_app(data_dir, model=fixed_score(score)) as client:
        policy = create_policy(client, "allow", MATCH_ALL)
        result = post_connection(client)
    assert (result["decision"], result["anomaly_score"]) == (decision, score)
    assert result["matched_policy"] == policy["policy_id"]
    # Only the alert is in alerts.json, with the same line as in auditing.json
    expected = audit_lines(data_dir) if decision == "alert" else []
    assert audit_lines(data_dir, "alerts.json") == expected


def test_edge_high_score_never_weakens_a_block(data_dir: Path) -> None:
    """FR-6, FR-7: no match and a matched block policy stay block at a score of 0.99."""
    with running_app(data_dir, model=fixed_score(0.99)) as client:
        assert post_connection(client)["decision"] == "block"
        create_policy(client, "block", MATCH_ALL)
        assert post_connection(client)["decision"] == "block"


@pytest.mark.parametrize("settings", [Settings(), Settings(unscored_action="alert")])
def test_risk_unscored_connection_gets_the_configured_action(
    data_dir: Path, settings: Settings
) -> None:
    """FR-4, FR-13: when the AI fails, the YAML setting decides (default block), not the policy."""
    with running_app(data_dir, model=broken_model, settings=settings) as client:
        policy = create_policy(client, "allow", MATCH_ALL)
        result = post_connection(client)
    assert result["decision"] == settings.unscored_action
    assert result["anomaly_score"] is None
    assert result["matched_policy"] == policy["policy_id"]
    assert audit_lines(data_dir)[0]["reason"] == "unscored_error"


def test_risk_at_most_100_ai_calls_in_any_second() -> None:
    """FR-9, NFR-2: call 101 is not made; a slot is free again after a second."""
    clock, model = Clock(), CountingModel()

    async def run() -> None:
        scorer = Scorer(Settings(), model, clock)
        scores = [await scorer.score(connection(n)) for n in range(101)]
        assert [score.value is None for score in scores] == [False] * 100 + [True]
        assert scores[100].problem == "unscored_over_limit"
        clock.now += 1.0
        assert (await scorer.score(connection(101))).value is None
        clock.now += 0.01
        assert (await scorer.score(connection(102))).value is not None

    asyncio.run(run())
    assert model.calls == 101


def test_example_score_is_reused_for_60_seconds() -> None:
    """FR-4: equal connections share a score, also when they arrive together."""
    clock, model = Clock(), CountingModel()

    async def run() -> None:
        scorer = Scorer(Settings(), model, clock)
        together = await asyncio.gather(*(scorer.score(connection()) for _ in range(10)))
        assert set(together) == {Score(0.001)}
        clock.now += 59
        assert await scorer.score(connection()) == Score(0.001)
        clock.now += 1
        assert await scorer.score(connection()) == Score(0.002)

    asyncio.run(run())


def test_example_random_scores_are_mostly_low() -> None:
    """FR-4: from 0 to 1, about 5% above 0.8."""
    random.seed(1)
    scores = [random_score() for _ in range(10_000)]
    assert all(0 <= score <= 1 for score in scores)
    assert 0.03 < sum(score > 0.8 for score in scores) / len(scores) < 0.07
