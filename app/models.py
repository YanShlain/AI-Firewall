"""Request, response and stored shapes, and the validation of IP, port, protocol and timestamp."""

import ipaddress
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    ValidationInfo,
    field_validator,
)

Action = Literal["allow", "alert", "block"]
Reason = Literal[
    "policy",
    "no_match",
    "anomaly",
    "unscored_over_limit",
    "unscored_timeout",
    "unscored_error",
    "audit_unavailable",
]
ConditionField = Literal["source_ip", "destination_ip", "destination_port", "protocol"]


# Both sides of a comparison go through these functions, so another spelling of the same value
# cannot bypass a policy (FM-8). The messages never repeat the input.


def normalize_ip(value: str) -> str:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        raise ValueError("must be an IPv4 or IPv6 address") from None
    if isinstance(address, ipaddress.IPv6Address):
        if address.scope_id is not None:
            raise ValueError("must be an IP address without a zone")
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
    return str(address)


def check_port_text(value: str) -> str:
    if not re.fullmatch(r"[1-9][0-9]{0,4}", value) or int(value) > 65535:
        raise ValueError('must be a port from "1" to "65535"')
    return value


def normalize_protocol(value: str) -> str:
    protocol = value.upper()
    if protocol not in ("TCP", "UDP"):
        raise ValueError("must be TCP or UDP")
    return protocol


def check_timestamp(value: str) -> str:
    message = "must be a date and time with a time zone, like 2025-04-30T12:34:56Z"
    if not re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T", value):
        raise ValueError(message)
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(message) from None
    if parsed.tzinfo is None:
        raise ValueError(message)
    return value


NORMALIZERS = {
    "source_ip": normalize_ip,
    "destination_ip": normalize_ip,
    "destination_port": check_port_text,
    "protocol": normalize_protocol,
}

PolicyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
IpAddress = Annotated[str, AfterValidator(normalize_ip)]


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: ConditionField
    operator: Literal["==", "!=", "in"]
    value: str | Annotated[tuple[str, ...], Field(min_length=1)]

    @field_validator("value")
    @classmethod
    def _check_value(
        cls, value: str | tuple[str, ...], info: ValidationInfo
    ) -> str | tuple[str, ...]:
        if "field" not in info.data or "operator" not in info.data:
            return value  # already an error on those fields
        normalize = NORMALIZERS[info.data["field"]]
        if info.data["operator"] == "in":
            if isinstance(value, str):
                raise ValueError("must be a list of strings with the operator in")
            return tuple(normalize(item) for item in value)
        if not isinstance(value, str):
            raise ValueError("must be a string with the operators == and !=")
        return normalize(value)


class PolicyIn(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    policy_id: object = Field(default=None, description="Ignored: the service makes the id")
    name: PolicyName | None = None  # for people: not unique, never used in a decision
    conditions: Annotated[tuple[Condition, ...], Field(min_length=1)]
    action: Action


class Policy(PolicyIn):
    policy_id: str


class ConnectionIn(BaseModel):
    source_ip: IpAddress
    destination_ip: IpAddress
    destination_port: Annotated[int, Field(strict=True, ge=1, le=65535)]
    protocol: Annotated[str, AfterValidator(normalize_protocol)]
    timestamp: Annotated[str, AfterValidator(check_timestamp)]


class ConnectionDecision(BaseModel):
    connection_id: str
    decision: Action
    anomaly_score: float | None
    matched_policy: str | None
    matched_policy_name: str | None


@dataclass(frozen=True, slots=True)
class ConnectionRecord:
    """One decided connection: the source of the response, of GET and of the audit line."""

    connection_id: str
    source_ip: str
    destination_ip: str
    destination_port: int
    protocol: str
    timestamp: str
    anomaly_score: float | None
    decision: Action
    matched_policy: str | None
    matched_policy_name: str | None


def describe_errors(error: ValidationError) -> str:
    """One line for the operator: which key is wrong, and why."""
    return "; ".join(
        f"{'.'.join(str(part) for part in item['loc']) or 'content'}: {item['msg']}"
        for item in error.errors()
    )
