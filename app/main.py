"""Creates the FastAPI app: startup and shutdown, body limit, error answers."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import logs
from app.api import Stores, router
from app.audit import AuditLog, RejectedRequest
from app.claude_model import claude_model, connect
from app.config import ConfigError, Settings, data_dir, load_settings
from app.connections import ConnectionStore
from app.policies import PolicyFileError, PolicyStore
from app.request_log import RequestLogMiddleware, log_full_request
from app.scorer import Model, Scorer, simulated_model

MAX_BODY_BYTES = 65_536
BODY_TIMEOUT_SECONDS = 10


def _audit_rejection(scope: Scope, status: int, errors: object, body: bytes) -> None:
    logs.warning(
        "request_rejected",
        request_id=scope["state"]["request_id"],
        status=status,
        errors=errors,
    )
    stores: Stores = scope["app"].state.stores
    stores.audit.add(
        RejectedRequest(scope["method"], scope["path"], status, errors, body, datetime.now(UTC))
    )


class BodyLimitMiddleware:
    """Receives the whole body, within a size and a time limit, before the app sees the request."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        body = bytearray()
        try:
            async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
                more = True
                while more:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        logs.warning("client_disconnected", request_id=scope["state"]["request_id"])
                        return
                    # Count the received bytes: Content-Length can be missing or wrong (FM-4).
                    body += message.get("body", b"")
                    if len(body) > MAX_BODY_BYTES:
                        too_large = f"Request body is larger than {MAX_BODY_BYTES} bytes"
                        _audit_rejection(scope, 413, too_large, bytes(body))
                        await JSONResponse({"detail": too_large}, 413)(scope, receive, send)
                        return
                    more = message.get("more_body", False)
        except TimeoutError:
            too_slow = "Request body was not received in time"
            _audit_rejection(scope, 408, too_slow, bytes(body))
            late = JSONResponse(
                {"detail": too_slow},
                408,
                headers={"Connection": "close"},
            )
            await late(scope, receive, send)
            return

        scope["state"]["body"] = bytes(body)  # for the audit of a 422
        log_full_request(scope, bytes(body))
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self._app(scope, replay, send)


async def _invalid_request(request: Request, error: Exception) -> Response:
    """422 without the rejected input. ASCII-escaped, so a lone surrogate is not a 500 (FM-6)."""
    assert isinstance(error, RequestValidationError)
    detail = [{key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()]
    _audit_rejection(request.scope, 422, detail, request.state.body)
    return Response(json.dumps({"detail": detail}), 422, media_type="application/json")


async def _http_error(request: Request, error: Exception) -> Response:
    assert isinstance(error, HTTPException)
    if error.status_code == 400:
        # FastAPI's answer to a body it cannot parse for a reason other than plain bad JSON:
        # invalid UTF-8, very deep nesting, a huge integer (FM-6).
        not_json = "Request body is not valid JSON"
        _audit_rejection(request.scope, 422, not_json, request.state.body)
        return JSONResponse({"detail": not_json}, 422)
    if error.status_code == 409:
        _audit_rejection(request.scope, 409, error.detail, request.state.body)
    return await http_exception_handler(request, error)


def create_app(settings: Settings | None = None, model: Model | None = None) -> FastAPI:
    """Without a model, the setting `use_ai_score` chooses it."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logs.setup_logging()
        try:
            active = settings if settings is not None else load_settings(Path("config.yaml"))
            logs.set_level(active.log_level)
            data_dir().mkdir(parents=True, exist_ok=True)
            policies = PolicyStore(active.policies_path)
            scoring = model or (
                claude_model(connect(), active.ai_model) if active.use_ai_score else simulated_model
            )
        except (ConfigError, PolicyFileError, OSError) as error:
            logs.error("startup_failed", error=str(error))
            raise
        audit = AuditLog(active.audit_path)
        alerts = AuditLog(active.alerts_path)
        await audit.start()
        await alerts.start()
        app.state.stores = Stores(
            active, Scorer(active, scoring), policies, ConnectionStore(), audit, alerts
        )
        try:
            yield
        finally:
            await audit.stop()
            await alerts.stop()

    app = FastAPI(title="AI-Firewall", lifespan=lifespan)
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(RequestLogMiddleware)  # added last, so it is the outer one
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(HTTPException, _http_error)
    app.include_router(router)
    return app


app = create_app()
