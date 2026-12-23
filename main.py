"""Loads config.yaml and starts the server: uv run main.py"""

import sys
from pathlib import Path

import uvicorn

from app import logs
from app.config import ConfigError, load_settings
from app.main import create_app


def main() -> None:
    logs.setup_logging()
    try:
        settings = load_settings(Path("config.yaml"))
    except ConfigError as error:
        logs.error("startup_failed", error=str(error))
        sys.exit(1)
    # Only this machine can connect: the service has no authentication.
    uvicorn.run(
        create_app(settings), host="127.0.0.1", port=8000, log_config=None, access_log=False
    )


if __name__ == "__main__":
    main()
