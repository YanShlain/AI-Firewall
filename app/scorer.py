"""Anomaly scores from an AI service, within its limit of calls per second."""

import asyncio
import random
import time
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Literal, NamedTuple

from app import logs
from app.config import Settings
from app.models import ConnectionIn

Model = Callable[[ConnectionIn], Awaitable[float]]
Key = tuple[str, str, int, str]
Problem = Literal["unscored_over_limit", "unscored_timeout", "unscored_error"]


class Score(NamedTuple):
    value: float | None
    problem: Problem = "unscored_error"  # only meaningful when there is no value


def random_score() -> float:
    """Mostly low, about 5% above 0.8."""
    if random.random() < 0.05:
        return random.uniform(0.8, 1.0)
    return 0.8 * random.betavariate(2, 5)


async def simulated_model(connection: ConnectionIn) -> float:
    """Stands in for the AI service: 20-50 ms per call."""
    await asyncio.sleep(random.uniform(0.02, 0.05))
    return random_score()


class Scorer:
    """Returns a score, or says why there is none. Never waits for a free slot, never raises."""

    def __init__(
        self,
        settings: Settings,
        model: Model = simulated_model,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._model = model
        self._clock = clock
        self._calls: deque[float] = deque(maxlen=settings.ai_calls_per_second)
        self._scores: dict[Key, tuple[float, float]] = {}  # key -> (time, score), oldest first
        self._pending: dict[Key, asyncio.Task[Score]] = {}
        self._last_warning = float("-inf")
        self._unscored = 0

    async def score(self, connection: ConnectionIn) -> Score:
        if self._settings.score_reuse_seconds == 0:
            return await self._call(connection)
        key = (
            connection.source_ip,
            connection.destination_ip,
            connection.destination_port,
            connection.protocol,
        )
        self._forget_old_scores()
        if key in self._scores:
            return Score(self._scores[key][1])
        # Equal connections that arrive during a call share that call.
        task = self._pending.get(key)
        if task is None:
            task = asyncio.create_task(self._call(connection))
            self._pending[key] = task
            task.add_done_callback(lambda done: self._store(key, done))
        return await asyncio.shield(task)

    def _store(self, key: Key, task: asyncio.Task[Score]) -> None:
        del self._pending[key]
        if not task.cancelled() and (value := task.result().value) is not None:
            self._scores[key] = (self._clock(), value)

    def _forget_old_scores(self) -> None:
        oldest_allowed = self._clock() - self._settings.score_reuse_seconds
        while self._scores:
            key = next(iter(self._scores))
            if self._scores[key][0] > oldest_allowed:
                return
            del self._scores[key]

    def _take_slot(self) -> bool:
        """Sliding window: the call N places back must be more than a second old."""
        now = self._clock()
        if len(self._calls) == self._calls.maxlen and now - self._calls[0] <= 1.0:
            return False
        self._calls.append(now)
        return True

    async def _call(self, connection: ConnectionIn) -> Score:
        if not self._take_slot():
            return self._no_score("unscored_over_limit")
        try:
            async with asyncio.timeout(self._settings.ai_timeout_ms / 1000):
                value = await self._model(connection)
        except TimeoutError:
            waited = f"no answer in {self._settings.ai_timeout_ms} ms"
            return self._no_score("unscored_timeout", waited)
        except Exception as error:
            return self._no_score("unscored_error", f"{type(error).__name__}: {error}"[:300])
        return Score(value) if 0 <= value <= 1 else self._no_score("unscored_error")

    def _no_score(self, problem: Problem, error: str | None = None) -> Score:
        """At most one warning per second, so an overload does not flood the log."""
        logs.debug("connection_unscored", reason=problem, error=error)  # every one
        self._unscored += 1
        now = self._clock()
        if now - self._last_warning >= 1.0:
            logs.warning(
                "no_anomaly_score",
                reason=problem,
                error=error,
                since_last_warning=self._unscored,
            )
            self._last_warning, self._unscored = now, 0
        return Score(None, problem)
