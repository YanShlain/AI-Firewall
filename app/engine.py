"""Which policy matches a connection and what is decided. Pure functions: no I/O, no state."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from app.config import Settings
from app.models import Action, ConnectionIn, Policy, Reason
from app.scorer import Score

STRICTNESS: dict[Action, int] = {"allow": 0, "alert": 1, "block": 2}


@dataclass(frozen=True, slots=True)
class Evaluation:
    decision: Action
    matched_policy: str | None
    reason: Reason
    matched: tuple[bool, ...]  # one per policy, in order


def _values(connection: ConnectionIn) -> dict[str, str]:
    return {
        "source_ip": connection.source_ip,
        "destination_ip": connection.destination_ip,
        "destination_port": str(connection.destination_port),  # policy values are strings
        "protocol": connection.protocol,
    }


def _matches(policy: Policy, values: Mapping[str, str]) -> bool:
    for condition in policy.conditions:
        actual = values[condition.field]
        if condition.operator == "==":
            holds = actual == condition.value
        elif condition.operator == "!=":
            holds = actual != condition.value
        else:
            holds = actual in condition.value
        if not holds:
            return False
    return True


def matches(policy: Policy, connection: ConnectionIn) -> bool:
    """True when all conditions of the policy hold."""
    return _matches(policy, _values(connection))


def decide(connection: ConnectionIn, policies: Sequence[Policy]) -> Evaluation:
    """The strictest matching policy decides, the oldest one when several are equally strict.
    Without a match the connection is blocked."""
    values = _values(connection)
    matched = tuple([_matches(policy, values) for policy in policies])
    candidates = [policy for policy, hit in zip(policies, matched, strict=True) if hit]
    if not candidates:
        return Evaluation("block", None, "no_match", matched)
    strictest = max(candidates, key=lambda policy: STRICTNESS[policy.action])
    return Evaluation(strictest.action, strictest.policy_id, "policy", matched)


def apply_score(evaluation: Evaluation, score: Score, settings: Settings) -> Evaluation:
    """No score: the configured action, whatever the policies say. High score: allow -> alert."""
    if score.value is None:
        return replace(evaluation, decision=settings.unscored_action, reason=score.problem)
    if evaluation.decision == "allow" and score.value > settings.alert_threshold:
        return replace(evaluation, decision="alert", reason="anomaly")
    return evaluation
