WORKPLAN: AI-driven firewall backend (v1: policy decisions, no AI scoring yet)

> **Cycle v1 only.** FR-4, FR-7, FR-9, NFR-2, `app/scorer.py`, `tests/test_scorer.py` and `scripts/load.py` arrive in v2. Reload of connections
> from `auditing.json` arrives in v3. Do not build, test or report them as missing in this version.
> The full list is at the top of [design.md](design.md).

## Tasks

### Task: tests

Write from design.md only. Use the API, the files in `DATA_DIR`, and the Python names listed in "Contract". Name each
failure mode test `test_fm<N>_...`. Give each test its own `DATA_DIR` with `tmp_path`. Wait for audit lines by checking again
until a time limit, not with a fixed sleep.

1. `tests/conftest.py`: an app with its own data folder, the brief's policy and connection, a helper that waits for audit lines, and a helper
   that starts the real server on a free port.
2. `tests/test_engine.py`: operators, AND, first match, no match (scenarios 4, 5, 12, 17-21; FM-8).
3. `tests/test_policies_api.py`: create, list, get, delete, errors (scenarios 1, 3, 13, 16, 24; FM-7, FM-13, FM-14, FM-15).
4. `tests/test_connections_api.py`: decide, read, errors, body limit, hostile JSON (scenarios 2, 6, 9-11, 22, 23, 27, 28; FM-4, FM-5, FM-6, FM-7, FM-12, FM-15).
5. `tests/test_config.py`: defaults, paths, bad files, no reload while running (scenarios 14, 25; FM-1).
6. `tests/test_audit.py`: record content, failure and recovery, log lines (scenarios 7, 30; FM-9, FM-10, FM-11, FM-17).
7. `tests/test_persistence.py`: restart and clean stop (scenarios 8, 15, 26, 29; FM-2, FM-3, FM-16).

No performance test in v1 (design.md, "Performance SLA").

### Task: firewall

1. Project setup: `pyproject.toml`, `uv.lock`, `.gitignore` (`data/`, `.venv/`, tool caches), `app/__init__.py`. Design: Deployment.
2. `app/models.py`: shapes and validation of IP, port, protocol, timestamp. Design: API Contract, Input variants. FM-7, FM-8.
3. `app/config.py` and `config.yaml`. Design: Data Model. FM-1.
4. `app/engine.py`: `matches`, `decide`. FR-5, FR-6. FM-8.
5. `app/logs.py`. FR-10. FM-17.
6. `app/policies.py`: load, lock, temp file and replace. Design: Data Model, Invariants. FM-2, FM-3, FM-13, FM-14.
7. `app/audit.py`: batches, failing state, cut back after a failed write, last write at shutdown. FM-9, FM-10, FM-11, FM-16, FM-17.
8. `app/connections.py` and `app/api.py`: routes, one frozen record for the response, `GET` and audit. FM-12, FM-15.
9. `app/main.py`: `create_app`, lifespan, body limit and time limit, error handlers, `GET /healthz`. FM-4, FM-5, FM-6.
   Check in the installed FastAPI version: body parsing errors other than plain bad JSON may come out as 400 and must become 422, and a
   missing `Content-Type` must give 422.
10. Root `main.py`: load the config, start uvicorn on `127.0.0.1:8000`. FM-1.
11. `README.md` with curl examples for bash and PowerShell. Run each example once. FR-11.

No Dockerfile: containers are out of scope.

## File ownership

| Path | Owning task |
|---|---|
| `tests/` | tests |
| `main.py`, `config.yaml` | firewall |
| `app/` | firewall |
| `pyproject.toml`, `uv.lock`, `.gitignore` | firewall |
| `README.md` | firewall |
| `AGENTS.md`, `CLAUDE.md`, `docs/`, `factory/`, `.claude/` | none of these tasks: do not edit |

## Interfaces

| Used by | Provided by | What | Defined in design.md |
|---|---|---|---|
| tests | firewall | HTTP endpoints, bodies, status codes | API Contract |
| tests | firewall | `create_app`, `app`, `Settings`, `load_settings`, `ConfigError`, `matches`, `decide`, models | Contract |
| tests | firewall | format of `policies.json` and `auditing.json`; `DATA_DIR` | Data Model |
| tests | firewall | `os.fsync` and `os.replace` called through the `os` module | Failure Modes |
| tests | firewall | pytest settings and dev packages in `pyproject.toml` | Deployment |
| tests | firewall | log fields | Deployment |

## Order

1. `tests`: written first from design.md. They fail until the code exists, and become the baseline.
2. `firewall`: one builder, steps 1 to 11 in order.

There is only one service, so nothing runs in parallel after the tests.

## Done criteria

- **tests**: the files above exist; every `FM-1` to `FM-17` has at least one `test_fm<N>_...`; every acceptance scenario 1-30 is covered;
  ruff passes on `tests/`; nothing tests a v2 or v3 feature.
- **firewall**:
  - `uv sync` works from a clean checkout.
  - `uv run pytest` passes in full, including `test_fm1_` to `test_fm17_`, with no test changed or skipped.
  - `uv run ruff check .` and `uv run mypy .` pass.
  - `uv run main.py` starts, and `GET http://127.0.0.1:8000/healthz` returns 200. `uvicorn app.main:app` also starts.
  - The README examples work against the running service.
  - No scorer, limiter, load script or connection reload in the code.
