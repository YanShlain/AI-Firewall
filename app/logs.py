"""JSON log lines on stdout."""

import json
import logging
import sys
from datetime import UTC, datetime

_log = logging.getLogger("app")


def utc_text(moment: datetime) -> str:
    return moment.isoformat(timespec="microseconds").replace("+00:00", "Z")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "time": utc_text(datetime.fromtimestamp(record.created, UTC)),
            "level": record.levelname.lower(),
            "event": record.getMessage(),
        }
        line.update(getattr(record, "data", {}))
        if record.exc_info:
            line["traceback"] = self.formatException(record.exc_info)
        # The encoder escapes new lines, so a value cannot add a log line of its own.
        return json.dumps(line)


def setup_logging() -> None:
    """One JSON handler on the current stdout for the app and uvicorn; safe to call again."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    for name in ("app", "uvicorn"):
        logger = logging.getLogger(name)
        logger.handlers = [handler]
        logger.setLevel(logging.INFO)
        logger.propagate = False
    # request_received and response_ready already say what happened, so the access log is off.
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False


def set_level(level: str) -> None:
    """From config.yaml. Only for the app: uvicorn stays at INFO."""
    _log.setLevel(level.upper())


def debug_enabled() -> bool:
    return _log.isEnabledFor(logging.DEBUG)


def log(level: int, event: str, **data: object) -> None:
    _log.log(level, event, extra={"data": data})


def debug(event: str, **data: object) -> None:
    _log.debug(event, extra={"data": data})


def info(event: str, **data: object) -> None:
    _log.info(event, extra={"data": data})


def warning(event: str, **data: object) -> None:
    _log.warning(event, extra={"data": data})


def error(event: str, **data: object) -> None:
    _log.error(event, extra={"data": data})


def exception(event: str, cause: Exception, **data: object) -> None:
    """ERROR with the traceback."""
    data["error"] = f"{type(cause).__name__}: {cause}"
    _log.error(event, exc_info=cause, extra={"data": data})
