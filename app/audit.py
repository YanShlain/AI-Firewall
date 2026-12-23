"""auditing.json and alerts.json: one JSON object per line, written in batches."""

import asyncio
import json
import os
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app import logs
from app.models import ConnectionRecord, Policy, Reason

WRITE_INTERVAL_SECONDS = 0.2
MAX_REJECTED_BODY = 2_000  # so that bad requests cannot fill the disk quickly


@dataclass(frozen=True, slots=True)
class AuditEntry:
    record: ConnectionRecord
    reason: Reason
    recorded_at: datetime
    policies: tuple[Policy, ...]
    matched: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class RejectedRequest:
    """A request refused before any decision: invalid, too large or too slow."""

    method: str
    path: str
    status: int
    errors: object
    body: bytes
    recorded_at: datetime


def _rejected_line(entry: RejectedRequest) -> str:
    content = {
        "decision": "rejected",
        "recorded_at": logs.utc_text(entry.recorded_at),
        "method": entry.method,
        "path": entry.path,
        "status": entry.status,
        "errors": entry.errors,
        "body": entry.body[:MAX_REJECTED_BODY].decode("utf-8", errors="replace"),
        "body_truncated": len(entry.body) > MAX_REJECTED_BODY,
    }
    return json.dumps(content) + "\n"


def _line(entry: AuditEntry | RejectedRequest) -> str:
    if isinstance(entry, RejectedRequest):
        return _rejected_line(entry)
    record = entry.record
    content = {
        "connection_id": record.connection_id,
        "recorded_at": logs.utc_text(entry.recorded_at),
        "source_ip": record.source_ip,
        "destination_ip": record.destination_ip,
        "destination_port": record.destination_port,
        "protocol": record.protocol,
        "timestamp": record.timestamp,
        "anomaly_score": record.anomaly_score,
        "decision": record.decision,
        "matched_policy": record.matched_policy,
        "matched_policy_name": record.matched_policy_name,
        "reason": entry.reason,
        "policies": [
            {
                "policy_id": policy.policy_id,
                "name": policy.name,
                "action": policy.action,
                "matched": matched,
            }
            for policy, matched in zip(entry.policies, entry.matched, strict=True)
        ],
    }
    return json.dumps(content) + "\n"


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.failing = False
        self._path = path
        self._pending: list[AuditEntry | RejectedRequest] = []
        self._cut_to: int | None = None  # file size before a write that did not finish
        self._stopping = asyncio.Event()

    def add(self, entry: AuditEntry | RejectedRequest) -> None:
        self._pending.append(entry)

    async def start(self) -> None:
        await self._flush()  # creates the file, or starts in the failing state (FM-10)
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        # The task is never cancelled: it could be in the middle of a write.
        self._stopping.set()
        await self._task
        if self._pending:
            await self._flush()  # a clean stop loses no decision (FM-16)

    async def _run(self) -> None:
        while not self._stopping.is_set():
            with suppress(TimeoutError):
                await asyncio.wait_for(self._stopping.wait(), WRITE_INTERVAL_SECONDS)
            if self._pending or self.failing:
                await self._flush()

    async def _flush(self) -> None:
        batch, self._pending = self._pending, []
        try:
            await asyncio.to_thread(self._write, batch)
        except Exception as error:
            self._pending[:0] = batch  # back to the front, in order
            if not self.failing:  # logged once, not once per try (FM-17)
                self.failing = True
                logs.error("audit_failing", file=str(self._path), error=str(error))
        else:
            if self.failing:
                self.failing = False
                logs.info("audit_working", file=str(self._path))

    def _write(self, batch: Sequence[AuditEntry | RejectedRequest]) -> None:
        with open(self._path, "ab+") as file:
            size = file.seek(0, os.SEEK_END)
            if self._cut_to is not None and size > self._cut_to:
                # Remove what the failed write left, so no line is doubled or cut (FM-11).
                size = file.truncate(self._cut_to)
            self._cut_to = size
            if size > 0:
                file.seek(size - 1)
                if file.read(1) != b"\n":  # a crash cut the last line (FM-10)
                    file.write(b"\n")
            file.write("".join([_line(entry) for entry in batch]).encode())
            file.flush()
            os.fsync(file.fileno())
        self._cut_to = None
