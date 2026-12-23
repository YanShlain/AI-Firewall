"""Anomaly scores from Claude, an external AI service: use_ai_score: true in config.yaml."""

from anthropic import AnthropicError, AsyncAnthropic
from pydantic import BaseModel

from app.config import ConfigError
from app.models import ConnectionIn
from app.scorer import Model

INSTRUCTIONS = """You score network connections for a firewall.
Return anomaly_score, a number from 0 (normal) to 1 (almost certainly malicious).
Judge only what you see: the addresses (private or public), the direction, the port and
the protocol.
Common services such as HTTPS, DNS or NTP score below 0.3.
Unusual but plausible connections score 0.3 to 0.8.
Score above 0.8 only for a strong sign of an attack, such as remote administration, file sharing or
database ports reached from a public address, or ports known from malware."""


class AnomalyScore(BaseModel):
    anomaly_score: float


def connect() -> AsyncAnthropic:
    """The SDK finds the key itself (ANTHROPIC_API_KEY), so the key is never in our settings."""
    # No retries: each one would be a call that the limit of calls per second does not count.
    try:
        client = AsyncAnthropic(max_retries=0)
    except AnthropicError as error:
        raise ConfigError(
            f"use_ai_score is true, but the Claude sign-in cannot be used: {error}"
        ) from error
    if client.api_key is None and client.auth_token is None and client.credentials is None:
        raise ConfigError(
            "use_ai_score is true, but the variable ANTHROPIC_API_KEY is not set. "
            "Set it, or set use_ai_score to false for random scores"
        )
    return client


def claude_model(client: AsyncAnthropic, name: str) -> Model:
    async def model(connection: ConnectionIn) -> float:
        # Without the timestamp: a score is reused for equal connections at other times.
        response = await client.messages.parse(
            model=name,
            max_tokens=1024,
            system=INSTRUCTIONS,
            messages=[
                {"role": "user", "content": connection.model_dump_json(exclude={"timestamp"})}
            ],
            output_config={"effort": "low"},
            output_format=AnomalyScore,
        )
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise ValueError(f"no score in the answer: {response.stop_reason}")
        return response.parsed_output.anomaly_score

    return model
