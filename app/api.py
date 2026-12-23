"""The routes."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

from app.audit import AuditEntry, AuditLog
from app.config import Settings
from app.connections import ConnectionStore
from app.engine import apply_score, decide
from app.models import ConnectionDecision, ConnectionIn, ConnectionRecord, Policy, PolicyIn
from app.policies import DuplicateNameError, PolicyStore
from app.scorer import Scorer

router = APIRouter()


@dataclass(frozen=True)
class Stores:
    settings: Settings
    scorer: Scorer
    policies: PolicyStore
    connections: ConnectionStore
    audit: AuditLog
    alerts: AuditLog


def _stores(request: Request) -> Stores:
    stores: Stores = request.app.state.stores
    return stores


# Creating and deleting policies writes a file, so those two routes are plain functions: FastAPI
# runs them in its thread pool and the disk never stops the event loop.


@router.post("/policies", status_code=201)
def create_policy(body: PolicyIn, request: Request) -> Policy:
    try:
        return _stores(request).policies.create(body)
    except DuplicateNameError:
        raise HTTPException(409, "A policy with this name already exists") from None
    except OSError:
        raise HTTPException(500, "Policy change could not be saved") from None


@router.get("/policies")
async def list_policies(request: Request) -> list[Policy]:
    return list(_stores(request).policies.all())


@router.get("/policies/{policy_id}")
async def get_policy(policy_id: str, request: Request) -> Policy:
    policy = _stores(request).policies.get(policy_id)
    if policy is None:
        raise HTTPException(404, "Policy not found")
    return policy


@router.delete("/policies/{policy_id}", status_code=204)
def delete_policy(policy_id: str, request: Request) -> None:
    try:
        deleted = _stores(request).policies.delete(policy_id)
    except OSError:
        raise HTTPException(500, "Policy change could not be saved") from None
    if not deleted:
        raise HTTPException(404, "Policy not found")


@router.post("/connections")
async def submit_connection(body: ConnectionIn, request: Request) -> ConnectionDecision:
    stores = _stores(request)
    score = await stores.scorer.score(body)

    # Read once, after the wait for the score: the whole evaluation uses this list.
    policies = stores.policies.all()
    evaluation = apply_score(decide(body, policies), score, stores.settings)
    decision, reason = evaluation.decision, evaluation.reason

    if stores.audit.failing and decision != "block":
        # Fail closed: nothing passes while decisions cannot be recorded (FM-9).
        decision, reason = "block", "audit_unavailable"

    record = ConnectionRecord(
        connection_id=str(uuid4()),
        source_ip=body.source_ip,
        destination_ip=body.destination_ip,
        destination_port=body.destination_port,
        protocol=body.protocol,
        timestamp=body.timestamp,
        anomaly_score=score.value,
        decision=decision,
        matched_policy=evaluation.matched_policy,
        matched_policy_name=evaluation.matched_policy_name,
    )
    stores.connections.add(record)
    entry = AuditEntry(record, reason, datetime.now(UTC), policies, evaluation.matched)
    stores.audit.add(entry)
    if decision == "alert":
        stores.alerts.add(entry)
    # Logged with the response, see RequestLogMiddleware.
    request.state.decided = {
        "connection_id": record.connection_id,
        "decision": record.decision,
        "reason": reason,
        "anomaly_score": record.anomaly_score,
        "matched_policy": record.matched_policy,
        "matched_policy_name": record.matched_policy_name,
    }
    return ConnectionDecision(
        connection_id=record.connection_id,
        decision=record.decision,
        anomaly_score=record.anomaly_score,
        matched_policy=record.matched_policy,
        matched_policy_name=record.matched_policy_name,
    )


@router.get("/connections/{connection_id}")
async def get_connection(connection_id: str, request: Request) -> ConnectionRecord:
    record = _stores(request).connections.get(connection_id)
    if record is None:
        raise HTTPException(404, "Connection not found")
    return record


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
