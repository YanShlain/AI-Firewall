"""Logs each request on arrival, each response before it is sent, and unhandled exceptions."""

import logging
import time
from uuid import uuid4

from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import logs

SECRET_HEADERS = {"authorization", "cookie", "proxy-authorization", "x-api-key"}


def log_full_request(scope: Scope, body: bytes) -> None:
    """DEBUG only. Headers that carry secrets are hidden."""
    if not logs.debug_enabled():
        return
    headers = {name.decode("latin-1"): value.decode("latin-1") for name, value in scope["headers"]}
    logs.debug(
        "request_dump",
        request_id=scope["state"]["request_id"],
        method=scope["method"],
        path=scope["path"],
        query=scope["query_string"].decode("latin-1"),
        headers={k: "hidden" if k in SECRET_HEADERS else v for k, v in headers.items()},
        body=body.decode("utf-8", errors="replace"),
    )


def _level(status: int, decision: str | None) -> int:
    if status >= 500:
        return logging.ERROR
    if status >= 400 or decision in ("alert", "block"):
        return logging.WARNING
    return logging.INFO


class RequestLogMiddleware:
    """The outer middleware, so it also sees the answers of BodyLimitMiddleware."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        started = time.perf_counter()
        # The route adds "decided": the fields of the decision, for the response line.
        state = scope.setdefault("state", {})
        about = {
            "request_id": str(uuid4()),
            "method": scope["method"],
            "path": scope["path"],
        }
        state["request_id"] = about["request_id"]
        logs.info("request_received", **about)
        response_started = False

        async def logged_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                decided = state.get("decided", {})
                logs.log(
                    _level(message["status"], decided.get("decision")),
                    "response_ready",
                    **about,
                    status=message["status"],
                    duration_ms=round((time.perf_counter() - started) * 1000, 1),
                    **decided,
                )
            await send(message)

        try:
            await self._app(scope, receive, logged_send)
        except Exception as error:
            logs.exception("unhandled_exception", error, **about)
            if response_started:
                raise
            state.pop("decided", None)  # the client gets no decision
            failed = PlainTextResponse("Internal Server Error", 500)
            await failed(scope, receive, logged_send)
